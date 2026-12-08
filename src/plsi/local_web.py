"""Calerie PLSI — 100% local, Grok-free web interface for Personal Longevity Super Intelligence.

Runs strictly on the user's own device (default 127.0.0.1:8099). Uses the MIT-licensed
PLSI engine for biological age calculation, meal logging, and public research lookup,
plus local Ollama for private AI chat. No xAI / Grok Bot account required.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from datetime import date, datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from plsi import paths

UI_HTML = Path(__file__).with_name("calerie_web.html")
DEFAULT_INSTANCE = "me"
OLLAMA_URL = os.environ.get("PLSI_OLLAMA_URL", "http://127.0.0.1:11434")


def _run_plsi(*args: str, timeout: int = 30) -> dict[str, Any]:
    """Run the local plsi CLI in-process environment and parse its JSON envelope."""
    cmd = [sys.executable, "-m", "plsi", *args]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    raw = (proc.stdout or "").strip()
    if raw:
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            pass
    return {
        "ok": proc.returncode == 0,
        "error": {"message": (proc.stderr or raw or "Command failed").strip()},
    }


def _ensure_instance(name: str = DEFAULT_INSTANCE) -> str:
    safe = "".join(ch for ch in (name or DEFAULT_INSTANCE) if ch.isalnum() or ch in "-_") or DEFAULT_INSTANCE
    _run_plsi("init", "--instance", safe, "--relation", "self")
    return safe


def _steps_file(instance: str) -> Path:
    root = paths.plsi_home() / "instances" / instance
    root.mkdir(parents=True, exist_ok=True)
    return root / "daily_steps.jsonl"


def _read_steps(instance: str, limit: int = 30) -> list[dict[str, Any]]:
    fp = _steps_file(instance)
    if not fp.exists():
        return []
    by_day: dict[str, dict[str, Any]] = {}
    for line in fp.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
            if rec.get("date"):
                by_day[rec["date"]] = rec
        except json.JSONDecodeError:
            continue
    return [by_day[k] for k in sorted(by_day.keys(), reverse=True)][:limit]


def _append_steps(instance: str, day: str, steps: int, sleep_h: float | None = None, sunlight_min: int | None = None) -> dict[str, Any]:
    rec: dict[str, Any] = {
        "date": day or date.today().isoformat(),
        "steps": int(steps),
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    }
    if sleep_h is not None and sleep_h != "":
        rec["sleep_h"] = float(sleep_h)
    if sunlight_min is not None and sunlight_min != "":
        rec["sunlight_min"] = int(sunlight_min)
    fp = _steps_file(instance)
    with fp.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")
    return rec


def _ollama_models() -> list[str]:
    try:
        req = urllib.request.Request(f"{OLLAMA_URL}/api/tags")
        with urllib.request.urlopen(req, timeout=2.5) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        return [m.get("name", "") for m in data.get("models") or [] if m.get("name")]
    except Exception:
        return []


def _ollama_chat(model: str, messages: list[dict[str, str]]) -> dict[str, Any]:
    payload = json.dumps({"model": model, "messages": messages, "stream": False}).encode("utf-8")
    req = urllib.request.Request(
        f"{OLLAMA_URL}/api/chat",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="ignore"))
    msg = (data.get("message") or {}).get("content") or ""
    return {"ok": True, "model": model, "reply": msg.strip()}


def _compute_phenoage(body: dict[str, Any]) -> dict[str, Any]:
    """Accept US or SI lab units, convert to blood_phenoage canonical units, and call plsi calc derive."""
    unit_mode = (body.get("units") or "us").lower()
    alb = float(body["albumin"])
    creat = float(body["creatinine"])
    gluc = float(body["glucose"])
    crp = float(body["crp"])
    lymph = float(body["lymphocyte_pct"])
    mcv = float(body["mcv"])
    rdw = float(body["rdw"])
    alp = float(body["alp"])
    wbc = float(body["wbc"])
    age = float(body["age"])

    if unit_mode == "us":
        # US standard lab report units -> blood_phenoage canonical units
        alb = alb * 10.0                # g/dL -> g/L
        creat = creat * 88.42           # mg/dL -> umol/L
        gluc = gluc * 0.0555062167      # mg/dL -> mmol/L
        crp = crp / 10.0                # mg/L (hs-CRP) -> mg/dL

    birth_year = int(round(date.today().year - age))
    inputs = {
        "albumin": round(alb, 4),
        "creatinine": round(creat, 4),
        "glucose": round(gluc, 4),
        "crp": round(crp, 5),
        "lymphocyte_pct": round(lymph, 4),
        "mcv": round(mcv, 4),
        "rdw": round(rdw, 4),
        "alp": round(alp, 4),
        "wbc": round(wbc, 4),
    }
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tf:
        json.dump(inputs, tf)
        tf_path = tf.name
    try:
        res = _run_plsi(
            "calc", "derive",
            "--map", "blood_phenoage",
            "--coordinate", "phenoage",
            "--inputs", tf_path,
            "--birth-year", str(birth_year),
            "--at", date.today().isoformat(),
        )
    finally:
        try:
            os.unlink(tf_path)
        except OSError:
            pass
    if not res.get("ok"):
        return res
    val = res.get("data", {}).get("value")
    delta = round(val - age, 2) if isinstance(val, (int, float)) else None
    return {
        "ok": True,
        "data": {
            "phenoage": round(val, 2) if isinstance(val, (int, float)) else val,
            "chronological_age": round(age, 1),
            "delta": delta,
            "canonical_inputs": inputs,
        },
    }


def _add_meal(instance: str, body: dict[str, Any]) -> dict[str, Any]:
    _ensure_instance(instance)
    nutrients: dict[str, float] = {}
    mapping = {
        "energy_kcal": "energy_intake",
        "protein_g": "protein_intake",
        "fiber_g": "fiber_intake",
        "sodium_mg": "sodium_intake",
    }
    for src_k, dst_k in mapping.items():
        if body.get(src_k) not in (None, ""):
            nutrients[dst_k] = float(body[src_k])
    extra_parts: list[str] = []
    if body.get("carbohydrate_g") not in (None, ""):
        extra_parts.append(f"Carbs {body['carbohydrate_g']}g")
    if body.get("fat_g") not in (None, ""):
        extra_parts.append(f"Fat {body['fat_g']}g")
    if body.get("notes"):
        extra_parts.append(str(body["notes"]).strip())
    what = (body.get("what") or "").strip() or "Meal"
    if extra_parts:
        what = f"{what} ({' · '.join(extra_parts)})"
    meal_obj: dict[str, Any] = {
        "eaten_on": body.get("eaten_on") or date.today().isoformat(),
        "what": what,
        "basis": "reported",
    }
    if nutrients:
        meal_obj["nutrients"] = nutrients

    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tf:
        json.dump(meal_obj, tf)
        tf_path = tf.name
    try:
        return _run_plsi("meals", "add", "--instance", instance, "--file", tf_path)
    finally:
        try:
            os.unlink(tf_path)
        except OSError:
            pass


def _list_meals(instance: str, month: str | None = None) -> dict[str, Any]:
    _ensure_instance(instance)
    ym = month or date.today().strftime("%Y-%m")
    res = _run_plsi("meals", "list", "--instance", instance, "--month", ym)
    if not res.get("ok"):
        return {"ok": True, "data": {"month": ym, "meals": []}}
    return res


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args: Any) -> None:  # quiet local server logs
        pass

    def _send(self, code: int, body: bytes, content_type: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, obj: dict[str, Any], code: int = 200) -> None:
        self._send(code, json.dumps(obj).encode("utf-8"), "application/json; charset=utf-8")

    def _read_json(self) -> dict[str, Any]:
        n = int(self.headers.get("Content-Length", "0") or 0)
        if n <= 0:
            return {}
        raw = self.rfile.read(n).decode("utf-8", errors="ignore")
        return json.loads(raw) if raw.strip() else {}

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)

        if parsed.path in ("/", "/index.html"):
            if not UI_HTML.exists():
                self._send(404, b"UI file missing", "text/plain")
                return
            self._send(200, UI_HTML.read_bytes(), "text/html; charset=utf-8")
            return

        if parsed.path == "/api/status":
            inst = _ensure_instance(qs.get("instance", [DEFAULT_INSTANCE])[0])
            models = _ollama_models()
            self._send_json({
                "ok": True,
                "instance": inst,
                "plsi_home": str(paths.plsi_home()),
                "cloud_egress": "disabled (100% local)",
                "ollama_url": OLLAMA_URL,
                "ollama_running": bool(models),
                "ollama_models": models,
                "steps_count": len(_read_steps(inst)),
            })
            return

        if parsed.path == "/api/steps":
            inst = _ensure_instance(qs.get("instance", [DEFAULT_INSTANCE])[0])
            self._send_json({"ok": True, "data": _read_steps(inst)})
            return

        if parsed.path == "/api/meals":
            inst = _ensure_instance(qs.get("instance", [DEFAULT_INSTANCE])[0])
            month = qs.get("month", [None])[0]
            self._send_json(_list_meals(inst, month))
            return

        if parsed.path == "/api/evidence":
            source = qs.get("source", ["europepmc"])[0]
            q = (qs.get("q", [""])[0] or "").strip()
            limit = qs.get("limit", ["6"])[0]
            if not q:
                self._send_json({"ok": False, "error": {"message": "Enter a search topic."}}, 400)
                return
            res = _run_plsi("evidence", "search", "--source", source, "--query", q, "--limit", str(limit), timeout=35)
            self._send_json(res)
            return

        self._send(HTTPStatus.NOT_FOUND, b"Not found", "text/plain")

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        try:
            body = self._read_json()
        except json.JSONDecodeError:
            self._send_json({"ok": False, "error": {"message": "Invalid JSON body"}}, 400)
            return

        if parsed.path == "/api/phenoage":
            try:
                self._send_json(_compute_phenoage(body))
            except Exception as exc:
                self._send_json({"ok": False, "error": {"message": str(exc)}}, 400)
            return

        if parsed.path == "/api/steps":
            inst = _ensure_instance(body.get("instance") or DEFAULT_INSTANCE)
            try:
                rec = _append_steps(
                    inst,
                    body.get("date") or date.today().isoformat(),
                    int(body.get("steps", 0)),
                    body.get("sleep_h"),
                    body.get("sunlight_min"),
                )
                self._send_json({"ok": True, "data": rec})
            except Exception as exc:
                self._send_json({"ok": False, "error": {"message": str(exc)}}, 400)
            return

        if parsed.path == "/api/meals":
            inst = _ensure_instance(body.get("instance") or DEFAULT_INSTANCE)
            try:
                self._send_json(_add_meal(inst, body))
            except Exception as exc:
                self._send_json({"ok": False, "error": {"message": str(exc)}}, 400)
            return

        if parsed.path == "/api/chat":
            inst = _ensure_instance(body.get("instance") or DEFAULT_INSTANCE)
            prompt = (body.get("message") or "").strip()
            if not prompt:
                self._send_json({"ok": False, "error": {"message": "Message is empty."}}, 400)
                return
            models = _ollama_models()
            if not models:
                self._send_json({
                    "ok": False,
                    "error": {"message": "Local Ollama is not running on 127.0.0.1:11434. Start Ollama and pull a model (e.g. ollama pull qwen2.5:7b)."},
                }, 503)
                return
            model = body.get("model") if body.get("model") in models else models[0]
            steps_recent = _read_steps(inst, limit=7)
            meals_data = _list_meals(inst)
            context = json.dumps({
                "recent_steps_and_sleep": steps_recent,
                "recent_meals": meals_data.get("data"),
                "latest_phenoage": body.get("phenoage_context"),
            }, default=str)[:3500]
            system = (
                "You are Calerie PLSI, a private local personal longevity assistant running on the user's own device. "
                "Answer in plain, concise, practical English. Use the user's local records below when relevant. "
                "Never diagnose disease or prescribe medication; remind them to review medical decisions with a clinician.\n\n"
                f"Local records:\n{context}"
            )
            try:
                out = _ollama_chat(model, [{"role": "system", "content": system}, {"role": "user", "content": prompt}])
                self._send_json(out)
            except Exception as exc:
                self._send_json({"ok": False, "error": {"message": f"Local Ollama error: {exc}"}}, 500)
            return

        self._send(HTTPStatus.NOT_FOUND, b"Not found", "text/plain")


def serve(host: str = "127.0.0.1", port: int = 8099, instance: str = DEFAULT_INSTANCE) -> dict[str, Any]:
    """Start the local, Grok-free Calerie PLSI web server."""
    _ensure_instance(instance)
    server = ThreadingHTTPServer((host, int(port)), _Handler)
    url = f"http://{host}:{port}/"
    print(f"Calerie PLSI (local, Grok-free) running at {url}", file=sys.stderr, flush=True)
    print(f"Data stored privately in: {paths.plsi_home()}", file=sys.stderr, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return {"stopped": True, "url": url}
