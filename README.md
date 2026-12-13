# Talent Market Scout

A human-in-the-loop agent, built with LangGraph and LangChain, that turns a hiring request such as “Data Analyst, Bangalore” into a short market brief: how many matching jobs are listed, who is hiring, what they pay, which skills they ask for and how hard the role may be to fill.

Job postings come from the [Jooble](https://jooble.org) API. **Coverage is India only.**

## What it does

1. **Intake.** Reads the role, location and optional details from one line of text.
2. **Clarify.** If the request is ambiguous, the graph pauses and asks up to 3 questions, for at most 2 rounds.
3. **Plan.** Drafts job title variants, a location and a date range, then pauses so you can approve or edit them.
4. **Gather.** The model calls a `search_jobs` tool. Results are cleaned, filtered to the chosen date range and deduplicated.
5. **Broaden.** With fewer than 30 relevant postings, it widens the search, at most twice.
6. **Analyse.** Demand and pay are computed in Python. Skills are extracted in parallel batches.
7. **Write.** Produces a brief as JSON and Markdown, then checks the model-written text before showing it.

## Graph

```mermaid
flowchart TD
    START([start]) --> intake
    intake -->|unclear| clarify
    clarify --> intake
    intake -->|not a hiring request| reject([reject])
    intake -->|outside India| unsupported([unsupported])
    intake -->|clear| ready_for_search
    ready_for_search --> plan --> approve_plan
    approve_plan -->|invalid edit| approve_plan
    approve_plan --> fetch_agent
    fetch_agent -->|tool call| execute_tools
    execute_tools --> fetch_agent
    execute_tools -->|limit reached| evaluate
    fetch_agent -->|done| evaluate
    evaluate -->|too few| broaden --> fetch_agent
    evaluate -->|nothing found| no_postings([no_postings])
    evaluate -->|enough, or retries used| analyse
    analyse -->|Send, one per batch| extract_skills
    extract_skills --> merge_skills --> write_brief --> DONE([end])
```

The graph is wired in `src/graph/builder.py` and the routing rules are in `src/graph/routing.py`.

## State

`ScoutState` in `src/graph/state.py` is a typed dictionary.

| Fields | Purpose |
|---|---|
| `raw_request`, `intake` | The request as typed, and its parsed form |
| `clarifications`, `clarify_rounds` | Questions, answers and the round limit |
| `plan`, `plan_approval_attempts`, `plan_edit_error` | The search plan and its approval |
| `variants_used` | Every job title searched, used to judge relevance |
| `messages` | The model and tool conversation |
| `postings` | Deduplicated postings, merged across rounds |
| `requests_used`, `round_requests`, `api_blocked` | Jooble quota and failure tracking |
| `skipped_old`, `skipped_ids` | Postings left out because they are older than the plan's date range |
| `broaden_retries`, `fetched_count`, `relevant_count` | Inputs to the broaden decision |
| `stats`, `salary`, `skill_mentions`, `skills`, `failed_batches` | Analysis results |
| `brief`, `status`, `message`, `run_notes` | Output and the internal run log |

## Setup

You need Python 3.10 or newer, an OpenAI API key and a Jooble API key for India ([request one here](https://in.jooble.org/api/about)).

```bash
git clone https://github.com/hiianish/talent-market-scout.git
cd talent-market-scout
python -m venv .venv
```

Activate the environment:

```bash
.venv\Scripts\Activate.ps1      # Windows PowerShell
source .venv/bin/activate       # macOS or Linux
```

Install, then create your `.env`:

```bash
pip install -r requirements.txt
cp .env.example .env
```

| Variable | Required | Default |
|---|---|---|
| `OPENAI_API_KEY` | Yes | |
| `JOOBLE_API_KEY_IN` | Yes | |
| `OPENAI_MODEL_PRIMARY` | No | `gpt-5.4-mini` |
| `OPENAI_MODEL_FALLBACK` | No | `gpt-5.4` |
| `OPENAI_MODEL_GUARD` | No | `gpt-4o-mini` |
| `JOOBLE_BASE_URL_IN` | No | `https://in.jooble.org/api` |
| `MAX_POSTING_AGE_DAYS` | No | `60` |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL` | No | Tracing is off without keys |

## Run

Web app, then open <http://127.0.0.1:8000>:

```bash
uvicorn src.api.app:app
```

Command line:

```bash
python -m scripts.run_cli
```

The CLI saves each brief to `results/`. A full run can take a minute or more.

The web app allows 10 searches a day and 5 an hour per IP address. To change this, set the `DAILY_RUN_CAP` and `IP_HOURLY_RUN_CAP` environment variables before starting the server (values in `.env` are not picked up for these two).

## How the brief is built

**Relevance.** A posting counts only if its title contains all the words of one searched title variant.

**Pay.** Salary strings are converted to yearly rupees. Non-rupee, unreadable and implausible values are excluded and reported. The band is the middle 50% of usable values and needs at least 3.

**Date range.** The plan carries a maximum posting age in days. Listings last updated more than that many days ago are dropped before analysis, and the count is reported. The date is Jooble's last-update date, not the original posting date; listings with no date are kept.

**Pay currency.** Pay is always computed and shown in Indian rupees. A request for another currency is acknowledged in the run notes, but amounts are not converted.

**Skills.** A skill counts once per posting, and only if it appears in that posting’s title or snippet. Common variants such as “ML” and “Machine Learning” are merged.

**Confidence tags.**

| Insight | High | Medium | Low |
|---|---|---|---|
| Demand and employers | 50 or more postings | 20 to 49 | Under 20 |
| Pay | 20 or more salaries | 8 to 19 | Under 8 |
| Skills | Not used | Top skill in 20 or more postings | Under 20 |

A pay tag drops one level if a pay period had to be guessed.

## Reliability and safety

- Model calls are retried, then passed to a fallback model.
- Jooble calls have timeouts, retries and a per-run request limit.
- Plan edits are limited in plain code: number of titles, text length, date-range bounds and control characters.
- The output guard (Guardrails AI) checks the summary, suggested title and outlook reason for contact details, secrets, numbers that are not in the computed facts and unsupported claims. A failed draft is rewritten once, then replaced with a summary built from the figures.
- Traces mask emails, phone numbers and API keys, and shorten long lists.

## Tests and evaluation

Unit and graph tests use a fake model and fake job results, so they need no API keys:

```bash
python -m pytest
```

The evaluations call OpenAI but replay saved Jooble responses. Those responses are not in the repository, so record them once (this uses a few Jooble requests):

```bash
python scripts/probe_jooble.py
pip install -r requirements-eval.txt
python -m src.eval.routing
python -m src.eval.traceability
python -m src.eval.agent_metrics
python -m src.eval.brief_quality
```

| Script | Checks |
|---|---|
| `routing` | Pause, reject or proceed, and the broadening limit |
| `traceability` | Figures and skills in the brief match the postings |
| `agent_metrics` | DeepEval task completion, tool correctness and argument correctness |
| `brief_quality` | A judge model scores whether conclusions follow from the figures |

My latest results are in `eval_results/`. The judged scores come from a small set of cases, so read them as a sanity check, not a benchmark.

## Project layout

```text
src/
  graph/      state, builder, routing and one file per node
  tools/      Jooble client and the search_jobs tool
  analysis/   deduplication, salary, skills and statistics
  brief/      assembly, user-facing notes and Markdown
  guards/     output guard and plan edit limits
  prompts/    system prompts
  schemas/    Pydantic and typed models
  api/        FastAPI app and run limits
  eval/       evaluation scripts
static/       the web page
scripts/      command line runner and API probe
tests/        offline tests
```

## Known limitations

- **India only.** Other countries get a clear “unsupported” message.
- **One source.** Figures describe Jooble listings, not the whole job market.
- **Short snippets.** Jooble returns listing previews, so skill counts are incomplete.
- **Thin pay data.** Few listings state pay, so salary insights are often Low confidence.
- **Dates.** Jooble gives the last update date, not the posting date, and postings with no date are kept.
- **Outlook is a judgement.** It rests on demand signals only, with no data on how many candidates are available.
- **Title matching is strict.** A relevant job with an unusual title is missed.
- **No currency conversion.** Pay is always shown in rupees; asking for another currency only adds a note.
- **Sessions are in memory.** Restarting the server or refreshing the page loses a paused search.
- **No separate input guard.** Non-hiring requests are rejected at intake, and results are constrained by structured output.
- **Speed.** Occasional slow model responses can stretch a run well past its usual time.
