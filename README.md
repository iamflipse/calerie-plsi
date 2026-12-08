# Calerie PLSI — Open Source Personal Longevity Super Intelligence (Local, Grok-Free Fork)

A clean, **100% local, Grok-free** fork of [Insilico-org/plsi](https://github.com/Insilico-org/plsi) (MIT license) by **Calerie.ai**.

Everything in Insilico’s open-source PLSI engine stays intact — 16 clinical State Maps (`blood_phenoage`, `cardiometabolic`, `diet`, `sleep_activity`, `routine_blood`, `cgm`, `hormones`, `body_composition`, `methylation_clocks`, etc.), deterministic calculators, meal & wearable logging, PubMed / ClinicalTrials.gov / Evipedia research, safety screening, scored predictions, and self-contained HTML/PDF clinical reports — **without xAI / Grok Bot or cloud lock-in**.

## How to Run It (Any Local AI Agent or CLI)

Point your local AI agent (Claude Code, Codex, OpenClaw, Ollama agent, or Antigravity) at `plsi.md`, or install the CLI directly:

```bash
git clone https://github.com/iamflipse/calerie-plsi.git
cd calerie-plsi
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
plsi --help
```

### Core Commands (100% Local)
- `plsi init --instance me --relation self --birth-year YYYY --sex M|F` — create your private local instance
- `plsi ingest --instance me --csv <file>` or `--fhir <file>` — import blood labs & health records
- `plsi apple export ...` — import Apple Health daily steps, sleep, HRV
- `plsi meals add --instance me --file <meal.json>` — log daily meals & nutrients
- `plsi project --instance me --map blood_phenoage` — calculate PhenoAge & longitudinal trends
- `plsi report --instance me --map blood_phenoage` — render the full self-contained HTML/PDF dashboard
- `plsi evidence search --source europepmc --query "..."` — search PubMed, ClinicalTrials.gov, or Evipedia

## Privacy & Sovereignty
- All personal data stays strictly on your own device (`PLSI_HOME`, default `~/.plsi`).
- No xAI / Grok Bot account required. MotherShip cloud upload is off unless you explicitly opt in.
- Not medical advice — review medical decisions with your clinician.

## License
MIT License (see `LICENSE`). Forked from [Insilico-org/plsi](https://github.com/Insilico-org/plsi).
