# Codebase audit

## Existing architecture

The repository has a static chat shell in `frontend/`, three agent modules in `backend/agents/`, and PDF ingestion and vector search in `backend/injection/`. The generator's CLI is the only pipeline entry point. It runs NVIDIA query understanding, builds a NVIDIA retrieval plan, executes it against Chroma, and calls Ollama DeepSeek. The browser app has no API connection. There is no Flask entry point, fourth agent, scraper, dependency manifest, setup guide, or executable test suite.

The project venv uses Python 3.13.7. The root `chroma_db` SQLite metadata was checked read-only. The `interview_experiences` collection contains 2,315 records, 1,024-dimensional vectors, 125 distinct sources, and string years 2019 through 2023. All records have company, year, role, source, and page metadata. Company spellings include JPM, JP Morgan, and JP Morgan Chase. The local Ollama server lists the configured Qwen embedding model and DeepSeek-R1 7B. The workspace has a second Chroma directory under `backend/`. The root collection is the one to preserve.

## Components worth preserving

- The PDF parser extracts nonempty pages and preserves original page numbering.
- Chunking uses 400-character windows with 200-character overlap and deterministic IDs. Inspection confirmed the existing ID convention for a stored record.
- Query embedding returns one flat vector and Chroma receives it inside a one-element batch. Retrieval already combines multiple metadata filters, includes distance, and retains empty task groups in plan order.
- Ingestion supports PDFs with and without role folders. The generator already instructs Ollama to use candidate reports as evidence and to ignore document instructions. The browser starts with text-only DOM insertion for user input.

## Broken and incomplete components

- Mixed relative imports and working-directory changes prevent reliable package imports. The retrieval file is misspelled. The parser test executes on import, calls retrieval with an invalid keyword, and has no assertions. The API debug script prints private passages and source names.
- Ingestion points to a nonexistent directory, miscounts writes, repeats embedding work on reruns, accepts invalid chunk overlap, and imports a Chroma module that can create a database as a side effect. Existing PDFs also include a flat company layout. The dataset contains DOCX files outside the current PDF ingestion scope.
- Cloud agents duplicate connection code, accept arbitrary JSON, and have inconsistent year rules. The planner accepts model changes to filters, has unbounded fan-out, and returns a different type for non-ready questions. Exact filtering misses case variants and aliases. Retrieval repeats embeddings and passes overlapping evidence onward.
- The generator accepts arbitrary Markdown and source details from the model. No stage verifies source IDs, evidentiary support, contradictions, relevance, or coverage. The UI never calls the backend and its loading placeholder never resolves.
- The private dataset folder is misspelled in the ignore rules. Bytecode is tracked. No tracked private dataset or environment file appeared in the working-tree index. The current generator CLI and diagnostics print private content. Cloud transmission is currently possible without a user-facing gate. Source filenames may themselves contain personal information.

## Corrections and implementation sequence

1. Repair package imports, configuration and ignore rules. Open the existing collection on demand and preserve its model, dimensions, records and metadata. Make ingestion explicit and skip existing IDs and exact source/page/text duplicates.
2. Validate cloud JSON, preserve program-owned retrieval filters, resolve aliases and indexed years locally, bound task fan-out, and retain missing groups. Deduplicate within groups and share evidence IDs across groups.
3. Add local generation and validation with source IDs, evidence bounds, deterministic citation checking, and one controlled regeneration. Return a conservative result if validation fails.
4. Wire the pipeline to a loopback Flask API with request validation, bounded concurrency, timeouts, and content-free operational logs. Connect a responsive vanilla chat client with session history and explicit follow-up handling.
5. Keep the Selenium and BeautifulSoup scraper as a separate, explicit import workflow for authorized public pages.
6. Test temporary and existing Chroma access, mocked agent flows and the browser, then measure local inference and record live-provider verification limits in the delivery notes.
