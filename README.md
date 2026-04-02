# LitSpark

LitSpark is an evidence-first research agent scaffold for reading papers, extracting structured evidence, and generating research ideas grounded in citations.

## Design

LitSpark starts narrow on purpose:

- ingest paper metadata or local text
- ingest from PDF, DOI, or arXiv
- build evidence cards from source text
- generate ideas that must cite supporting evidence
- critique each idea with a score, weaknesses, and revision note
- run a pairwise idea tournament to rank revised ideas and pick a current winner
- keep a research thread as the durable unit of work

This repository is not a full autonomous AI scientist yet. It is the foundation for one.

## Layout

```text
src/litspark/
  api/         FastAPI entrypoint
  core/        typed research objects
  services/    ingest, parse, evidence, ideation, critique, tournament
  workflows/   orchestration layer
```

## Run

```bash
cd /home/chenj/LitSpark
python -m uvicorn litspark.api.app:app --reload
```

Web workbench:

```bash
cd /home/chenj/LitSpark
python -m uvicorn litspark.api.app:app --reload
```

Then open:

```text
http://127.0.0.1:8000/lab
```

Provider settings page:

```text
http://127.0.0.1:8000/lab/settings
```

Or use the console entrypoint:

```bash
cd /home/chenj/LitSpark
PYTHONPATH=src python -m litspark.console.app from-text --topic "multimodal agents" --title "My Notes" --file ./notes.txt
```

Interactive workbench:

```bash
cd /home/chenj/LitSpark
python -m litspark.console.app workbench \
  --topic "multimodal agents" \
  --source-kind text \
  --title "My Notes" \
  --file ./notes.txt
```

The current workbench supports:

- summary view
- evidence card browser
- evidence detail view with quote/section/page
- grounded idea browser
- idea detail view with critique score and revision note
- winner surfaced in the summary and ranked ideas view
- JSON export to `.litspark/runs/`
- SQLite snapshot persistence to `.litspark/litspark.db`
- saved thread history view
- reopen a saved thread from history

The local web workbench supports:

- create thread from text, DOI, arXiv, or PDF path
- evidence browsing
- pairwise tournament ranking
- winner highlight card
- shortlist / reject / reset idea screening
- saved thread sidebar backed by SQLite

Open a saved thread directly:

```bash
cd /home/chenj/LitSpark
python -m litspark.console.app open-thread --thread-id thread-1234567890 --workbench
```

## Provider design

The provider layer is intentionally abstracted for future multi-provider support.
For now, only Anthropic is implemented, using:

```python
client = Anthropic(base_url=os.getenv("ANTHROPIC_BASE_URL"))
```

If Anthropic credentials are not configured, LitSpark falls back to heuristic evidence
extraction, idea generation, idea critique, and tournament ranking.

## Configuration

Copy values from [`.env.example`](/home/chenj/LitSpark/.env.example) into your shell environment.

Required variables for Anthropic-style inference:

- `ANTHROPIC_BASE_URL`
  Fill this with your proxy or compatible endpoint base URL. If you are using Anthropic directly, you can usually leave it empty.
- `ANTHROPIC_API_KEY`
  Fill this with your API key.
- `LITSPARK_ANTHROPIC_MODEL`
  Fill this with the model name you want LitSpark to call. Current default is `claude-sonnet-4-5`.

Example:

```bash
cd /home/chenj/LitSpark
export ANTHROPIC_BASE_URL="https://your-endpoint.example"
export ANTHROPIC_API_KEY="your-key"
export LITSPARK_ANTHROPIC_MODEL="claude-sonnet-4-5"
python -m uvicorn litspark.api.app:app --reload
```

If you do not export these variables, LitSpark still runs, but it uses heuristic fallback logic instead of live model calls.

If you prefer not to export them every time, open `/lab/settings` in the web UI and save:

- `Anthropic Base URL`
- `Anthropic API Key`
- `LitSpark Anthropic Model`

Saved settings are stored locally in:

[`settings.json`](/home/chenj/LitSpark/.litspark/settings.json)

Priority order is:

1. Environment variables
2. Saved web settings
3. Heuristic fallback

## First endpoint

`POST /threads/from-text`

Accepts raw text and a topic, then returns:

- parsed paper object
- evidence cards
- grounded ideas
- `tournament` ranking data
- `winner_idea` and `ranked_ideas` helper fields for frontend consumption
- research thread summary

Additional endpoints:

- `POST /threads/from-doi`
- `POST /threads/from-arxiv`
- `POST /threads/from-pdf`

DOI and arXiv ingestion now preserve richer metadata in `paper.metadata`, including
fields like DOI, journal, categories, publisher, citation counts, update timestamps,
and PDF links when the upstream source exposes them.
