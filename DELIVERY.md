# Implementation and verification record

| Phase | Changes and verification |
| --- | --- |
| 1. Audit | Created `CODEBASE_AUDIT.md` after inspecting the repository, package imports, frontend, local tools, and read-only SQLite metadata. Confirmed 2,315 indexed records and 1,024 vector dimensions. |
| 2. Repair | Updated `.gitignore`, `backend/injection/{chroma,chunk,embed,injection,reterival}.py`, and `backend/agents/testing_api.py`. Added shared configuration, loopback Ollama access, and `backend/injection/retrieval.py`. Removed five bytecode files from the Git index and removed the old import-time parser diagnostic. The ingestion preview found zero new chunks and zero failed PDFs, with zero writes. |
| 3. Local agents | Reworked `backend/agents/generator.py` and added `backend/agents/validator.py`. Used per-claim relevance, contradiction, and support checks to keep independently supported claims and withhold rejected claims. Verified invalid citation IDs, absent evidence, partial answers, and repeated validation failure with fixtures. |
| 4. Pipeline | Updated the query and planner agents, added `backend/agents/cloud.py` and `backend/pipeline.py`, and connected retrieval with the four stages. Live synthetic NVIDIA tests confirmed both structured stages. The pipeline logged only stage timing and review counts. |
| 5. API | Added `backend/app.py` with JSON validation, a cloud-consent check, timeouts, loopback access, and one active pipeline request. Ran the Flask server and verified the health route and the response to a live synthetic comparison with no matching evidence. |
| 6. Frontend | Reworked all three frontend files. Verified request and response rendering, consent, citation expansion, code/list formatting, session restoration, and chat clearing using headless Edge against Flask. |
| 7. Scraping | Added `backend/scraper.py` as a separate Selenium and BeautifulSoup command. Fixture tests cover readable extraction, failure handling, and duplicate content. No public target was specified for a live scrape. |
| 8. Testing and performance | Added `tests/test_project.py`, `tests/browser_smoke.py`, and `tools/benchmark.py`. The 16-test suite covers ingestion, vector shape, real Chroma filtering, cloud and local JSON boundaries, partial validation, API errors, and six end-to-end question types with fixtures. |
| 9. Delivery | Added `requirements.txt`, `.env.example`, and `README.md`. Verified dependency consistency, JavaScript syntax, and the existing index count. |

## Measured runs

| Measurement | Result |
| --- | --- |
| Standalone live NVIDIA query understanding | 7.77 s on an approved synthetic comparison |
| Standalone live NVIDIA retrieval planning | 2.88 s on the same synthetic comparison |
| Final local catalog | 0.20 s |
| Final Qwen embedding and Chroma retrieval | 3.61 s |
| Final DeepSeek generation | 19.55 s |
| Final DeepSeek validation | 11.04 s |
| Final local pipeline total | 34.99 s with cloud stages stubbed and validation passing on the first attempt |
| Earlier local run | 65.75 s under the original validator, with one regeneration |
| Final GPU memory | 1,305 MiB baseline, 5,481 MiB sampled peak out of 6,141 MiB |
| Final system RAM | 12,213 MiB baseline, 13,960 MiB sampled peak across the system |
| Ollama model placement | DeepSeek Q4_K_M, 4,096-token context, approximately 5.2 GB allocated with 19% CPU and 81% GPU placement |

The local benchmark did not submit its dataset-backed question or evidence to NVIDIA. Measurements are from a single machine and vary with warm starts, validation retries, and background load.

The initial all-or-nothing validator withheld both drafts in a live browser run. The implementation was then changed to grade claims individually, retain only supported relevant claims, and report partial coverage. The revised validator accepted a real local answer on the first attempt in the benchmark.

Headless Edge submitted the final KLA question to Flask using mocked NVIDIA responses and the existing Chroma collection, real Qwen embeddings, and both real DeepSeek stages. It displayed an accepted answer with four clickable citations in 36.67 seconds and opened the cited excerpt.

The live browser retry in that delivery reached the NVIDIA query-understanding stage, where the connection exhausted the 60-second read timeout. Follow-up synthetic requests also timed out, including a plain JSON request.

## Typed Python orchestration and Windows guide

The follow-up audit confirmed that the original orchestrator already ran all four agents without a framework. It identified untyped intermediate results, incomplete provider-failure coverage, and a missing standalone run guide. The follow-up retained the existing pipeline entry points and agent modules, added `backend/state.py`, and moved the common Ollama request code into `backend/local.py`. The orchestrator now tracks the original query, interpretation, plan, retrieval, current draft and review, retry count, and final response. It permits two regenerations after the initial draft. Flask maps provider failures to 502 or 504 responses based on the error supplied by the orchestrator.

The follow-up added `HOW_TO_RUN.md` and linked it from the updated `README.md`. PowerShell activation, interpreter version, dependency checks, Ollama startup verification, Chroma count, Flask route discovery, and the local health endpoint were checked on the laptop.

All 25 automated tests passed. The browser smoke test passed, and a separate Edge run with real Chroma and Ollama and mocked NVIDIA returned four clickable citations in 36.12 seconds. The local benchmark returned an accepted answer in 37.34 seconds and measured 5,340 MiB peak GPU usage. The live NVIDIA synthetic check confirmed both structured agent calls and yielded two retrieval tasks. The existing collection contained 2,315 chunks after verification.

The final all-live Edge run used Flask, both NVIDIA agents, the existing Chroma index, and both Ollama agents. The first review had invalid output and the second found no supported claim. The third passed one claim as partial coverage. Edge displayed its clickable citation and opened the source excerpt. The request took 130.18 seconds including both regenerations.
