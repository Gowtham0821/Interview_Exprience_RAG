# Interview Archive

Interview Archive answers questions about internship and placement interviews using the existing private Chroma collection. It presents candidate-reported findings with source excerpts, company, dataset year, role, and PDF page when present. Try asking about KLA coding topics, comparing SLB across years, or finding reports that mention dynamic programming.

## Problem

Interview reports are spread across individual documents, which makes it difficult to compare rounds, find preparation topics, or trace a generalization back to its source. Interview Archive retrieves the relevant portions and attaches the supporting excerpts so readers can check each finding.

## Windows setup

Use the [Windows 11 run guide](HOW_TO_RUN.md) to set up Python 3.13, install the dependencies, configure your NVIDIA key, verify Ollama's models, and connect to the existing Chroma collection. From the project root, run `.\venv\Scripts\python.exe -m backend.app`.

[Open Interview Archive](http://127.0.0.1:5000)

## Architecture

The stack uses Python 3.13, Flask, ChromaDB, PyMuPDF, Ollama, and the NVIDIA API. The browser client uses HTML, CSS, and vanilla JavaScript. The central orchestrator in `backend/pipeline.py` calls ordinary Python functions. Shared `TypedDict` contracts in `backend/state.py` cover query interpretation, retrieval, evidence, draft claims, validation, and final responses. Flask receives only the public response from the orchestrator.

| Stage | Execution | Responsibility |
| --- | --- | --- |
| Agent 1 | NVIDIA | Classify intent and extract explicitly requested companies, years, roles, and topics |
| Agent 2 | NVIDIA plus local task assembly | Produce semantic search text for program-owned filters |
| Retrieval | Local Ollama Qwen and Chroma | Filter by metadata, resolve known aliases, group and deduplicate results, and record gaps |
| Agent 3 | Local Ollama DeepSeek | Write short claims supported by retrieved source IDs |
| Agent 4 | Local Ollama DeepSeek | Check per-claim evidence, contradictions, coverage, and relevance |

The pipeline runs query understanding, retrieval planning, local semantic search with Qwen3-Embedding-0.6B, local answer generation, and local validation. It can regenerate up to twice after the initial draft. It assembles citations from Chroma metadata and checks each cited ID. After validation, the app displays only supported and relevant claims and reports gaps. Search ranks excerpts semantically and caps the number passed into Ollama. The linked excerpts provide a way to verify model judgments. Dataset folder years can be cohort labels. Relative periods use calendar years, including the current year.

## Privacy

The NVIDIA consent checkbox allows Agents 1 and 2 to receive the current question and question-derived search inputs. Locally indexed metadata, retrieved passages, and draft claims stay on this computer. The Ollama client connects to loopback. Keep candidate names, contact details, and copied reports out of questions. The browser keeps displayed turns and excerpts in the current tab's session storage. **Clear chat** removes them. Include names or years explicitly in follow-up questions.

```text
backend/
  app.py                   Flask API and static frontend
  config.py, local.py       Configuration and local Ollama client
  pipeline.py, state.py    Python orchestration and typed contracts
  agents/                 Query understanding, planning, generation, validation
  injection/              PDF parsing, chunking, embedding, Chroma, retrieval
  scraper.py              Separate authorized-public-page collection command
frontend/                 HTML, CSS, and vanilla JavaScript
tests/                    Python suite and Edge browser smoke test
tools/benchmark.py        Local latency and memory benchmark
HOW_TO_RUN.md             Windows setup, usage, testing, and troubleshooting
chroma_db/                Existing private index, excluded from Git
Interview Expreiences/    Existing private PDFs and DOCX files, excluded from Git
```

## Existing Chroma collection

Keep the entire root `chroma_db` folder together. The application opens its `interview_experiences` collection and will fail if it is missing. The collection was verified at 2,315 records and 1,024 vector dimensions. Leave the Qwen embedding model, chunk IDs, and existing metadata in place. To make a backup, stop the app and other writers before copying the whole directory to private storage. To inspect the current count, run `.\venv\Scripts\python.exe -m backend.agents.testing_api`.

Ingestion runs as a separate command for new authorized text PDFs. The [Chroma section of the run guide](HOW_TO_RUN.md#c-existing-chroma-database) explains how to preview additions, skip existing records, and refresh the app's catalog.

## API

- `GET /` serves the chat. `GET /api/health` checks that Flask is running.
- `POST /api/chat` takes JSON containing exactly the current `question` and `cloud_consent`. A question can have up to 1,200 characters.
- Success returns `status`, `answer`, `claims`, `sources`, `limitations`, and `validation`. Each claim has `text` and `source_ids`. Sources contain `id`, `company`, `year`, `role`, `source`, `page_number`, and `excerpt`. Validation reports `passed` and `attempts` when performed and identifies partial coverage on accepted answers.
- Status values are `answered`, `clarification_required`, `unsupported`, and `insufficient_evidence`. HTTP errors contain `error.code` and `error.message`. Invalid body or input returns 400, missing consent 403, oversized requests 413, wrong content type 415, a busy pipeline 429, provider error 502, unavailable local configuration 503, or upstream timeout 504.

```powershell
Invoke-RestMethod 'http://127.0.0.1:5000/api/chat' -Method Post `
  -ContentType 'application/json' `
  -Body (@{question='What topics were asked in the KLA coding rounds?';cloud_consent=$true} | ConvertTo-Json)
```

Flask binds to loopback and accepts one inference request at a time. Health and static assets remain available while the model runs. Stage timing logs omit questions, documents, and credentials.

## Optional collection from public websites

The Selenium and BeautifulSoup command uses headless Microsoft Edge with a matching WebDriver. Use it only for specific public pages you are authorized to collect. Review the site's terms and access rules before running it. Supply each approved hostname and URL explicitly. The scraper writes readable page snapshots to the ignored `scraped/` directory, reports failures, and skips identical text. It has no connection to Flask, NVIDIA, or the Chroma import command.

```powershell
.\venv\Scripts\python.exe -m backend.scraper --allow-host example.org https://example.org/approved-report
```

## Tests and performance

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -v
.\venv\Scripts\python.exe -m unittest tests.test_orchestration -v
.\venv\Scripts\python.exe -m tests.browser_smoke
.\venv\Scripts\python.exe -m tools.benchmark
```

The unit/integration suite uses mock inference, temporary Chroma fixtures, and a read-only check of the existing collection's vector dimensions. The browser smoke test uses real headless Edge and Flask with a fixture reply. Edge and its matching WebDriver must be available. The local benchmark uses real Qwen, Chroma, and DeepSeek with mocked NVIDIA calls. It reports stage timing and sampled peak memory without printing private passages.

The installed DeepSeek model is Q4_K_M. Its 4,096-token context was observed at approximately 5.2 GB total model allocation with 81% GPU and 19% CPU placement on the 6 GB RTX 4050. Bounded evidence, short outputs, and at most two regenerations limit local inference cost. Ollama releases the embedding model after each batch and keeps DeepSeek loaded briefly for validation and regeneration. `ollama ps` shows the current placement.

See [the initial audit](CODEBASE_AUDIT.md) and [the implementation and verification record](DELIVERY.md).
