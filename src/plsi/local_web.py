"""Calerie PLSI — 100% local, Grok-free Personal Longevity Super Intelligence.

Runs strictly on your own device. Uses the MIT-licensed PLSI engine (ingest -> project ->
report -> meals -> evidence) plus local Ollama specialist agents. Zero xAI / Grok Bot dependency.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from plsi import paths

UI_HTML = Path(__file__).with_name("calerie_web.html")
DEFAULT_INSTANCE = "me"
OLLAMA_URL = os.environ.get("PLSI_OLLAMA_URL", "http://127.0.0.1:11434")

SAMPLE_CSV = """effective_at,text,value,unit,code_system,code,kind,specimen,fasting
2023-06-15T08:00:00Z,Albumin,43,g/L,loinc,1751-7,measurement,serum,true
2023-06-15T08:00:00Z,Creatinine,84,umol/L,loinc,2160-0,measurement,serum,true
2023-06-15T08:00:00Z,Fasting glucose,5.4,mmol/L,loinc,1558-6,measurement,serum,true
2023-06-15T08:00:00Z,hs-CRP,0.18,mg/dL,loinc,30522-7,measurement,serum,true
2023-06-15T08:00:00Z,Lymphocytes,29,%,loinc,736-9,measurement,blood,true
2023-06-15T08:00:00Z,MCV,91,fL,loinc,787-2,measurement,blood,true
2023-06-15T08:00:00Z,RDW,13.1,%,loinc,788-0,measurement,blood,true
2023-06-15T08:00:00Z,ALP,74,U/L,loinc,6768-6,measurement,serum,true
2023-06-15T08:00:00Z,WBC,6.2,10*9/L,loinc,6690-2,measurement,blood,true
2024-06-15T08:00:00Z,Albumin,45,g/L,loinc,1751-7,measurement,serum,true
2024-06-15T08:00:00Z,Creatinine,81,umol/L,loinc,2160-0,measurement,serum,true
2024-06-15T08:00:00Z,Fasting glucose,5.1,mmol/L,loinc,1558-6,measurement,serum,true
2024-06-15T08:00:00Z,hs-CRP,0.11,mg/dL,loinc,30522-7,measurement,serum,true
2024-06-15T08:00:00Z,Lymphocytes,31,%,loinc,736-9,measurement,blood,true
2024-06-15T08:00:00Z,MCV,90,fL,loinc,787-2,measurement,blood,true
2024-06-15T08:00:00Z,RDW,12.7,%,loinc,788-0,measurement,blood,true
2024-06-15T08:00:00Z,ALP,68,U/L,loinc,6768-6,measurement,serum,true
2024-06-15T08:00:00Z,WBC,5.8,10*9/L,loinc,6690-2,measurement,blood,true
2025-06-15T08:00:00Z,Albumin,46,g/L,loinc,1751-7,measurement,serum,true
2025-06-15T08:00:00Z,Creatinine,79,umol/L,loinc,2160-0,measurement,serum,true
2025-06-15T08:00:00Z,Fasting glucose,4.9,mmol/L,loinc,1558-6,measurement,serum,true
2025-06-15T08:00:00Z,hs-CRP,0.07,mg/dL,loinc,30522-7,measurement,serum,true
2025-06-15T08:00:00Z,Lymphocytes,33,%,loinc,736-9,measurement,blood,true
2025-06-15T08:00:00Z,MCV,89,fL,loinc,787-2,measurement,blood,true
2025-06-15T08:00:00Z,RDW,12.4,%,loinc,788-0,measurement,blood,true
2025-06-15T08:00:00Z,ALP,64,U/L,loinc,6768-6,measurement,serum,true
2025-06-15T08:00:00Z,WBC,5.4,10*9/L,loinc,6690-2,measurement,blood,true
2026-06-15T08:00:00Z,Albumin,47,g/L,loinc,1751-7,measurement,serum,true
2026-06-15T08:00:00Z,Creatinine,78,umol/L,loinc,2160-0,measurement,serum,true
2026-06-15T08:00:00Z,Fasting glucose,4.8,mmol/L,loinc,1558-6,measurement,serum,true
2026-06-15T08:00:00Z,hs-CRP,0.05,mg/dL,loinc,30522-7,measurement,serum,true
2026-06-15T08:00:00Z,Lymphocytes,34,%,loinc,736-9,measurement,blood,true
2026-06-15T08:00:00Z,MCV,88.5,fL,loinc,787-2,measurement,blood,true
2026-06-15T08:00:00Z,RDW,12.1,%,loinc,788-0,measurement,blood,true
2026-06-15T08:00:00Z,ALP,61,U/L,loinc,6768-6,measurement,serum,true
2026-06-15T08:00:00Z,WBC,5.2,10*9/L,loinc,6690-2,measurement,blood,true
"""


def _run_plsi(*args: str, timeout: int = 35) -> dict[str, Any]:
    cmd = [sys.executable, "-m", "plsi", *args]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    raw = (proc.stdout or "").strip()
    if raw:
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            pass
    return {"ok": proc.returncode == 0, "error": {"message": (proc.stderr or raw or "Command failed").strip()}}


def _safe_name(name: str | None) -> str:
    return "".join(ch for ch in (name or DEFAULT_INSTANCE) if ch.isalnum() or ch in "-_") or DEFAULT_INSTANCE


def _ensure_instance(name: str = DEFAULT_INSTANCE, relation: str = "self", birth_year: int | None = None, sex: str | None = None) -> str:
    safe = _safe_name(name)
    args = ["init", "--instance", safe, "--relation", relation]
    if birth_year:
        args += ["--birth-year", str(birth_year)]
    if sex:
        args += ["--sex", sex]
    _run_plsi(*args)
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
    if sleep_h not in (None, ""):
        rec["sleep_h"] = float(sleep_h)
    if sunlight_min not in (None, ""):
        rec["sunlight_min"] = int(sunlight_min)
    with _steps_file(instance).open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")
    return rec


def _ollama_models() -> list[str]:
    try:
        with urllib.request.urlopen(urllib.request.Request(f"{OLLAMA_URL}/api/tags"), timeout=2.5) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        return [m.get("name", "") for m in data.get("models") or [] if m.get("name")]
    except Exception:
        return []


def _ollama_chat(model: str, messages: list[dict[str, str]]) -> dict[str, Any]:
    payload = json.dumps({"model": model, "messages": messages, "stream": False}).encode("utf-8")
    req = urllib.request.Request(f"{OLLAMA_URL}/api/chat", data=payload, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="ignore"))
    return {"ok": True, "model": model, "reply": ((data.get("message") or {}).get("content") or "").strip()}


def _project_overview(instance: str) -> dict[str, Any]:
    """Run plsi project across core maps and return longitudinal state for the dashboard."""
    inst = _ensure_instance(instance)
    st = _run_plsi("status", "--instance", inst)
    pheno_proj = _run_plsi("project", "--instance", inst, "--map", "blood_phenoage")
    pheno_state = _run_plsi("state", "show", "--instance", inst, "--map", "blood_phenoage")
    cardio_proj = _run_plsi("project", "--instance", inst, "--map", "cardiometabolic")
    cardio_state = _run_plsi("state", "show", "--instance", inst, "--map", "cardiometabolic")

    # Extract clean marker list + phenoage history from state document
    pheno_doc = ((pheno_state.get("data") or {}).get("state") or {}) if pheno_state.get("ok") else {}
    cardio_doc = ((cardio_state.get("data") or {}).get("state") or {}) if cardio_state.get("ok") else {}
    coords = pheno_doc.get("coordinates") or {}
    cardio_coords = cardio_doc.get("coordinates") or {}

    return {
        "ok": True,
        "instance": inst,
        "status": st.get("data") if st.get("ok") else {},
        "blood_phenoage": {
            "projected": bool(pheno_proj.get("ok")),
            "coordinates": coords,
            "state_hash": pheno_doc.get("state_hash"),
            "as_of": pheno_doc.get("as_of"),
        },
        "cardiometabolic": {
            "projected": bool(cardio_proj.get("ok")),
            "coordinates": cardio_coords,
        },
        "steps": _read_steps(inst, limit=14),
        "meals": _list_meals(inst).get("data") or {},
    }


def _load_sample_profile() -> dict[str, Any]:
    """Create a synthetic 'sample' longitudinal profile using real plsi ingest + project."""
    inst = _ensure_instance("sample", relation="sample", birth_year=1976, sex="M")
    with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8") as tf:
        tf.write(SAMPLE_CSV.strip() + "\n")
        csv_path = tf.name
    try:
        ing = _run_plsi("ingest", "--instance", inst, "--csv", csv_path)
    finally:
        try:
            os.unlink(csv_path)
        except OSError:
            pass
    # Seed 7 days of sample steps & 2 sample meals if empty
    if not _read_steps(inst, limit=1):
        base = date.today()
        for i, (st_cnt, slp, sun) in enumerate([(8240, 7.6, 25), (9410, 7.9, 30), (7620, 7.2, 20), (10350, 8.1, 35), (8890, 7.8, 25), (9120, 7.5, 22), (8650, 7.7, 28)]):
            _append_steps(inst, (base - timedelta(days=6 - i)).isoformat(), st_cnt, slp, sun)
        _add_meal(inst, {"eaten_on": base.isoformat(), "what": "Wild salmon, roasted broccoli, avocado", "energy_kcal": 640, "protein_g": 48, "carbohydrate_g": 22, "fat_g": 36, "fiber_g": 11, "notes": "Omega-3, potassium, folate"})
        _add_meal(inst, {"eaten_on": base.isoformat(), "what": "Greek yogurt, blueberries, walnuts, chia", "energy_kcal": 480, "protein_g": 32, "carbohydrate_g": 34, "fat_g": 24, "fiber_g": 9, "notes": "Polyphenols, magnesium, calcium"})
    overview = _project_overview(inst)
    overview["ingest"] = ing
    return overview


def _ingest_upload(instance: str, kind: str, content: str) -> dict[str, Any]:
    inst = _ensure_instance(instance)
    ext = ".csv" if kind == "csv" else ".json"
    flag = "--csv" if kind == "csv" else ("--fhir" if kind == "fhir" else "--file")
    with tempfile.NamedTemporaryFile("w", suffix=ext, delete=False, encoding="utf-8") as tf:
        tf.write(content)
        tmp_path = tf.name
    try:
        res = _run_plsi("ingest", "--instance", inst, flag, tmp_path)
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
    if res.get("ok"):
        _run_plsi("project", "--instance", inst, "--map", "blood_phenoage")
        _run_plsi("project", "--instance", inst, "--map", "cardiometabolic")
    return res


def _add_meal(instance: str, body: dict[str, Any]) -> dict[str, Any]:
    _ensure_instance(instance)
    nutrients: dict[str, float] = {}
    for src_k, dst_k in (("energy_kcal", "energy_intake"), ("protein_g", "protein_intake"), ("fiber_g", "fiber_intake"), ("sodium_mg", "sodium_intake")):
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
    meal_obj: dict[str, Any] = {"eaten_on": body.get("eaten_on") or date.today().isoformat(), "what": what, "basis": "reported"}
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
    return res if res.get("ok") else {"ok": True, "data": {"month": ym, "meals": []}}


def _render_report_html(instance: str) -> bytes | None:
    inst = _ensure_instance(instance)
    _run_plsi("project", "--instance", inst, "--map", "blood_phenoage")
    res = _run_plsi("report", "--instance", inst, "--map", "blood_phenoage", "--format", "html")
    if not res.get("ok"):
        return None
    out_path = (res.get("data") or {}).get("path")
    if out_path and Path(out_path).exists():
        return Path(out_path).read_bytes()
    return None


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args: Any) -> None:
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
        inst = _safe_name(qs.get("instance", [DEFAULT_INSTANCE])[0])

        if parsed.path in ("/", "/index.html"):
            self._send(200, UI_HTML.read_bytes(), "text/html; charset=utf-8")
            return

        if parsed.path == "/api/status":
            models = _ollama_models()
            inst_list = _run_plsi("instances", "list")
            names = [x.get("instance") for x in (inst_list.get("data") or []) if isinstance(x, dict) and x.get("instance")]
            self._send_json({
                "ok": True,
                "instance": inst,
                "instances": names or [DEFAULT_INSTANCE],
                "plsi_home": str(paths.plsi_home()),
                "ollama_running": bool(models),
                "ollama_models": models,
            })
            return

        if parsed.path == "/api/overview":
            self._send_json(_project_overview(inst))
            return

        if parsed.path == "/api/report":
            html_bytes = _render_report_html(inst)
            if not html_bytes:
                self._send(404, b"No blood draws ingested yet. Load the sample profile or import a lab file first.", "text/plain")
                return
            self._send(200, html_bytes, "text/html; charset=utf-8")
            return

        if parsed.path == "/api/steps":
            self._send_json({"ok": True, "data": _read_steps(inst)})
            return

        if parsed.path == "/api/meals":
            self._send_json(_list_meals(inst, qs.get("month", [None])[0]))
            return

        if parsed.path == "/api/evidence":
            source = qs.get("source", ["europepmc"])[0]
            q = (qs.get("q", [""])[0] or "").strip()
            limit = qs.get("limit", ["6"])[0]
            if not q:
                self._send_json({"ok": False, "error": {"message": "Enter a search topic."}}, 400)
                return
            self._send_json(_run_plsi("evidence", "search", "--source", source, "--query", q, "--limit", str(limit), timeout=35))
            return

        self._send(HTTPStatus.NOT_FOUND, b"Not found", "text/plain")

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        try:
            body = self._read_json()
        except json.JSONDecodeError:
            self._send_json({"ok": False, "error": {"message": "Invalid JSON body"}}, 400)
            return

        inst = _safe_name(body.get("instance"))

        if parsed.path == "/api/sample":
            self._send_json(_load_sample_profile())
            return

        if parsed.path == "/api/ingest":
            kind = (body.get("kind") or "csv").lower()
            content = body.get("content") or ""
            if not content.strip():
                self._send_json({"ok": False, "error": {"message": "File is empty."}}, 400)
                return
            self._send_json(_ingest_upload(inst, kind, content))
            return

        if parsed.path == "/api/steps":
            try:
                rec = _append_steps(inst, body.get("date") or date.today().isoformat(), int(body.get("steps", 0)), body.get("sleep_h"), body.get("sunlight_min"))
                self._send_json({"ok": True, "data": rec})
            except Exception as exc:
                self._send_json({"ok": False, "error": {"message": str(exc)}}, 400)
            return

        if parsed.path == "/api/meals":
            try:
                self._send_json(_add_meal(inst, body))
            except Exception as exc:
                self._send_json({"ok": False, "error": {"message": str(exc)}}, 400)
            return

        if parsed.path == "/api/chat":
            prompt = (body.get("message") or "").strip()
            role = (body.get("role") or "Health Analyst").strip()
            if not prompt:
                self._send_json({"ok": False, "error": {"message": "Message is empty."}}, 400)
                return
            models = _ollama_models()
            if not models:
                self._send_json({"ok": False, "error": {"message": "Ollama is not running on 127.0.0.1:11434."}}, 503)
                return
            model = body.get("model") if body.get("model") in models else models[0]
            ov = _project_overview(inst)
            context = json.dumps({
                "instance": inst,
                "blood_phenoage": ov.get("blood_phenoage", {}).get("coordinates"),
                "cardiometabolic": ov.get("cardiometabolic", {}).get("coordinates"),
                "recent_steps": ov.get("steps", [])[:7],
                "recent_meals": ov.get("meals"),
            }, default=str)[:4500]
            system = (
                f"You are the {role} on the user's private local Calerie PLSI longevity research team (running locally via Ollama, zero cloud). "
                "Answer in plain, direct, practical English using the user's longitudinal PLSI state below. "
                "Do not diagnose disease or prescribe medication; help them prepare clear questions for their physician.\n\n"
                f"Projected longitudinal PLSI state:\n{context}"
            )
            try:
                self._send_json(_ollama_chat(model, [{"role": "system", "content": system}, {"role": "user", "content": prompt}]))
            except Exception as exc:
                self._send_json({"ok": False, "error": {"message": f"Local Ollama error: {exc}"}}, 500)
            return

        self._send(HTTPStatus.NOT_FOUND, b"Not found", "text/plain")


def serve(host: str = "127.0.0.1", port: int = 8099, instance: str = DEFAULT_INSTANCE) -> dict[str, Any]:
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
