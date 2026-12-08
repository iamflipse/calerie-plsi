# Calerie PLSI — Open Source Personal Longevity Super Intelligence

**100% local. Grok-free. Total privacy and ownership over your health data.**

Calerie PLSI is a local-first fork of [Insilico-org/plsi](https://github.com/Insilico-org/plsi) (MIT license) rebuilt to run completely on your own device — **no xAI / Grok Bot account, no cloud lock-in**.

## What It Does
- **Calculates Biological Age** (Levine 2018 PhenoAge) from 9 routine blood markers right on your own device.
- **Tracks Daily Steps, Sleep, Sunlight & Meals (Macros & Micronutrients)** stored privately in your local instance.
- **Peer-Reviewed Research Built In:** Search **PubMed (Europe PMC)**, **ClinicalTrials.gov**, and **Evipedia** directly — no API keys required.
- **Private Local AI Chat:** Connects straight to **Ollama** on your own machine (`http://127.0.0.1:11434`).
- **Full PLSI CLI Included:** Every MIT-licensed `plsi` calculator, map, meal logger, Apple Health exporter, and HTML/PDF health report works locally.

## Quick Start (3 Minutes)

```bash
git clone https://github.com/iamflipse/calerie-plsi.git
cd calerie-plsi
python3 -m venv .venv
source .venv/bin/activate
pip install -e .

# Optional: pull a local model for private AI chat
ollama pull qwen2.5:7b

# Launch the local web app
plsi web
```

Open **http://127.0.0.1:8099** in your browser.

## Privacy & Sovereignty
- Your labs, meals, steps, and chat stay on your own device (`PLSI_HOME`, default `~/.plsi`).
- No xAI / Grok Bot account is used or required.
- Not medical advice — Calerie PLSI organizes your personal health data and does not diagnose disease or prescribe treatment.

## License & Attribution
MIT License (see `LICENSE`). Forked from [Insilico-org/plsi](https://github.com/Insilico-org/plsi) and adapted for 100% local, sovereign use by **Calerie.ai**.
