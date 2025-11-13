# Task_automation_Agentic-AI

This repository contains a small automation framework that uses a browser
agent (Playwright) and a language model driver to perform UI tasks. It was
designed as an experimental agentic automation project that demonstrates a
two-agent style workflow: an environment-facing Agent A (the BrowserAgent)
and a planner/LLM-driven Agent B (via `llm_driver.py`).

## Overview

- `agent.py` - BrowserAgent: wraps Playwright to navigate, capture screenshots,
	extract a simplified DOM, and execute actions (click/type/scroll). It now
	supports exploration helpers (auto-scroll and click-first-unseen).
- `llm_driver.py` - LLM interface: prefers OpenAI when `OPENAI_API_KEY` is set,
	falls back to Hugging Face router when `HF_TOKEN` is present. Model is
	configurable via `LLM_MODEL` env var. Returns a single action as JSON.
- `main.py` - Orchestrates tasks. Supports modes:
	- `mode: "screenshot"` — capture screenshots and DOM summaries only (no LLM).
	- default (no mode) — call LLM to decide next action and execute it.
	It also supports exploration settings (`explore`, `explore_strategy`) to
	collect more varied screenshots.
- `.env.example` / `.env` - environment variables (API keys, HEADLESS, LLM_MODEL).

## Quickstart

1. Create and activate a Python virtual environment (Windows PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m playwright install
```

2. Copy `.env.example` -> `.env` and set your API key(s):

```
OPENAI_API_KEY=sk-...
# or HF_TOKEN=hf-... if using Hugging Face
HEADLESS=False
LLM_MODEL=gpt-3.5-turbo
```

3. Edit `main.py` tasks to set the `start_url` you want to automate. For
	 quick capture-only runs, set `mode: "screenshot"` and `explore: True`.

4. Run the project:

```powershell
python .\main.py
```

## Modes and exploration

- Screenshot mode (`mode: "screenshot"`): useful for collecting training
	data or debugging without external LLM calls. The agent will capture
	`max_steps` screenshots and save them in `dataset/<task_name>/`.
- Exploration strategies:
	- `auto_scroll` (default): scrolls by the viewport height between screenshots.
	- `click_links`: clicks the first unseen interactive element between steps
		(tracked by accessible name). Use with caution — clicking can navigate
		away or trigger destructive actions.

## Agent contracts (how Agent A and Agent B interact)

Agent A (BrowserAgent) outputs:
- Screenshots: `dataset/<task>/step_N.png`
- Simplified DOM summary: a newline-separated list like `<button name='New'>`

Agent B (planner / LLM) expected input:
- Task prompt (string)
- Latest DOM summary
- Recent action history (optional)

Agent B expected output (single JSON action):
```
{"action":"click", "target":"New"}
```
or
```
{"action":"type", "target":"Email", "text":"a@b.com"}
```
or
```
{"action":"finish"}
```

## Notes & safety

- The repository now includes a `.gitignore` that excludes `.env`, virtual
	environments, and `dataset/` so secrets and large artifacts won't be
	accidentally committed.
- Do NOT commit real API keys. Use `.env` locally and keep it out of git.
- The click-based exploration strategy tries best-effort clicking by text.
	It may fail on elements with dynamic labels or duplicate names. A safer
	policy (blacklist destructive labels) should be added before automating
	production workflows.

## Next steps you can ask me to do

- Add Agent B scaffolding (mock planner) so you can test full A->B->A loops
	without an API key.
- Harden click policy (blacklist/whitelist) and add retries/timeouts.
- Add tests and CI for basic flows.

## Contact

This project was prepared during an interactive session; if you want me to
push the remaining changes to GitHub (create a branch or push to main), tell
me and I will commit and push them for you.