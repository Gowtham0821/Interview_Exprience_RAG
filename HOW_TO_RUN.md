# Run Interview Archive on Windows 11

## A. Prerequisites

- Python 3.13 with the Windows `py` launcher. The project was tested with Python 3.13.7. [Python for Windows](https://www.python.org/downloads/windows/)
- Git for opening or updating the repository. [Git for Windows](https://git-scm.com/install/windows)
- Ollama for Windows. It serves embeddings and the two local agents. [Ollama for Windows](https://ollama.com/download/windows)
- A current NVIDIA driver for the RTX 4050. `nvidia-smi` reports the GPU, driver, and VRAM. [NVIDIA driver downloads](https://www.nvidia.com/Download/index.aspx)
- A NVIDIA API key with access to the configured Nemotron model, the private Chroma database, and space for both Ollama models. [NVIDIA model and API access](https://build.nvidia.com/nvidia/nemotron-3.5-super-vl-120b-a12b)
- The packages in [requirements.txt](requirements.txt). Microsoft Edge and a matching WebDriver are needed only for the optional browser smoke test and scraper.

## B. One-time setup

Open PowerShell and change to the checkout. Substitute your own checkout path if it differs.

```powershell
Set-Location -LiteralPath 'D:\sem-6\simple_rag'
py -3.13 --version
git --version
```

Keep the existing virtual environment if it works. A new checkout needs its own environment.

```powershell
if (-not (Test-Path -LiteralPath '.\venv\Scripts\python.exe')) {
    py -3.13 -m venv venv
}
. .\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
```

If PowerShell blocks activation, use `.\venv\Scripts\python.exe` in place of `python` for all project commands. For example, run `.\venv\Scripts\python.exe -m pip install -r requirements.txt`.

Create the environment file only if it is missing. Keep the API key in that local file.

```powershell
if (-not (Test-Path -LiteralPath '.env')) {
    Copy-Item -LiteralPath '.env.example' -Destination '.env'
}
notepad.exe .env
```

Set `NVIDIA_API_KEY` to the key issued by NVIDIA. The other values already have defaults. Restart Flask after changing them. Keep the file private and outside Git commits.

| Variable | Default | Purpose |
| --- | --- | --- |
| `NVIDIA_API_KEY` | Empty | NVIDIA credentials for query understanding and planning |
| `NVIDIA_MODEL` | `nvidia/nemotron-3.5-super-vl-120b-a12b` | NVIDIA model for Agents 1 and 2 |
| `NVIDIA_TIMEOUT` | `60` | NVIDIA read timeout in seconds |
| `OLLAMA_PORT` | `11434` | Port on loopback for the Ollama server |
| `OLLAMA_MODEL` | `deepseek-r1:7b` | Local model for Agents 3 and 4 |
| `OLLAMA_CONTEXT` | `4096` | Local chat context length in tokens |
| `OLLAMA_TIMEOUT` | `150` | Ollama request timeout in seconds |

Start the Ollama desktop application and verify its API. If it is unavailable, launch `ollama serve` in a separate PowerShell window and leave it running. Use the configured port in the verification URL if you changed it, and make sure Ollama is listening on that port.

```powershell
ollama --version
Invoke-RestMethod 'http://127.0.0.1:11434/api/version'
ollama list
```

Pull either model if it is missing. This downloads model files from Ollama. The embedding model is fixed at `qwen3-embedding:0.6b` to match the existing index.

```powershell
ollama pull qwen3-embedding:0.6b
ollama pull deepseek-r1:7b
ollama list
```

## C. Existing Chroma database

Place the complete existing private `chroma_db` directory in the project root at `D:\sem-6\simple_rag\chroma_db`. On a fresh clone, obtain it from your authorized backup or project owner. Copy the whole directory, including `chroma.sqlite3` and the associated index directories. Stop writers before copying a live database. The source PDFs are optional for answering questions with an existing index.

The application connects automatically to the root database and opens the existing `interview_experiences` collection. Normal startup requires the existing collection. Verify it before launching the app.

```powershell
Test-Path -LiteralPath '.\chroma_db\chroma.sqlite3'
python -m backend.agents.testing_api
```

The existing project has approximately 2,315 chunks. The tested vectors have 1,024 dimensions. A missing collection or unexpectedly empty result is a reason to check the path and restore the correct backup.

Run ingestion only when you have new authorized text PDFs to add. Convert DOCX files to PDF and add a text layer to scans before importing. Place the files under `year\company\role\file.pdf` or `year\company\file.pdf`, with filenames and paths stable across runs. Preview the additions before applying, then restart Flask to refresh its metadata catalog. The preview performs no writes. `--apply` skips existing chunk IDs and identical source/page/text triples.

```powershell
$NewPdfRoot = Read-Host 'Folder of approved new interview PDFs'
python -m backend.injection.injection --root $NewPdfRoot
# Apply only after reviewing the preview.
python -m backend.injection.injection --root $NewPdfRoot --apply
```

## D. Start the application

In the project PowerShell window, activate the environment and check Ollama before starting Flask.

```powershell
Set-Location -LiteralPath 'D:\sem-6\simple_rag'
. .\venv\Scripts\Activate.ps1
Invoke-RestMethod 'http://127.0.0.1:11434/api/version'
ollama list
python -m backend.app
```

Leave that terminal running. Flask binds to `127.0.0.1:5000` and serves `frontend/index.html`, `style.css`, and `script.js`. Open it from a second PowerShell window or your browser. No separate frontend startup process is needed.

```powershell
Invoke-RestMethod 'http://127.0.0.1:5000/api/health'
Start-Process 'http://127.0.0.1:5000/'
```

Select the NVIDIA checkbox for a question you consent to send. Keep private excerpts and identifying details out of the prompt. Try a general question such as “What coding topics have candidates reported?” Open a citation to inspect its source. Health checks confirm Flask is serving requests. A chat request also exercises NVIDIA, retrieval, and local inference when matching evidence exists.

## E. Test the application

Run these from the root with the project Python. The automated suites mock inference and use fixtures. The dimension check uses the existing collection in read-only mode when it is available.

| Scope | PowerShell command |
| --- | --- |
| PDF parsing, chunking, and ingestion | `python -m unittest tests.test_project.IngestionTests -v` |
| Chroma retrieval and filtering | `python -m unittest tests.test_project.RetrievalTests -v` |
| Agent input and output contracts | `python -m unittest tests.test_project.AgentTests -v` |
| Orchestration, regeneration, and privacy boundaries | `python -m unittest tests.test_orchestration -v` |
| Backend API and test-client integration | `python -m unittest tests.test_project.PipelineTests -v` |
| Full automated suite | `python -m unittest discover -s tests -v` |
| Edge and Flask browser smoke test with a fixture answer | `python -m tests.browser_smoke` |
| Real Ollama and Chroma benchmark with NVIDIA mocked | `python -m tools.benchmark` |

The browser test starts a temporary local Flask server and handles its own shutdown. The benchmark uses the existing index and may take a minute or more, depending on device load and regeneration.

## F. Troubleshooting

| Symptom | What to check |
| --- | --- |
| `ModuleNotFoundError` for an installed dependency | Check `python --version` and `python -m pip check`. Install `requirements.txt` with the same virtual-environment Python you use to run the app. |
| Cannot import `backend` or `tests` | Run from the directory containing `backend` and use the documented `python -m ...` command. |
| Ollama connection refused | Check `Invoke-RestMethod 'http://127.0.0.1:11434/api/version'`. Start the desktop app or run `ollama serve`. Confirm `OLLAMA_PORT` matches after any port change. |
| Ollama reports a model was not found | Run `ollama list` and pull the missing model with its exact tag from section B. If you set `OLLAMA_MODEL`, make sure that tag is installed. |
| NVIDIA authentication or model error | Check `NVIDIA_API_KEY` in the root `.env`, check access to `NVIDIA_MODEL`, then restart Flask. A 502 response can also mean the provider returned invalid output. |
| 504 inference timeout | Check Ollama locally and the NVIDIA connection. Retry once the provider responds. Check Flask's stage timings and consider a longer timeout for the slow stage. |
| The app could not verify an answer | Try a narrower question with a company, role, year, or topic. The app reports an evidence gap when retrieval or validation cannot support an answer. |
| Chroma file, collection, or dimension error | Check the root directory, copy completeness, collection name, and the exact embedding tag. Restore from an authorized backup if required. |
| GPU memory warnings or slow local inference | Run `nvidia-smi` and `ollama ps`. Close other GPU-heavy apps you control. Some CPU offloading is expected on the 6 GB RTX 4050. If necessary, lower `OLLAMA_CONTEXT` in `.env` and restart Flask. A smaller context holds less evidence. |
| Port 5000 already in use | Inspect the listener with the command below. Stop it from its own terminal if it is your previous Flask session, or use the alternate Flask port below. |
| Frontend loads but cannot chat | Open it over the same Flask HTTP address. Verify `/api/health` on that port, check the NVIDIA consent box, and use Flask's logs and the browser Network panel to inspect `POST /api/chat`. A 429 means another request is still running. |

```powershell
Get-NetTCPConnection -LocalPort 5000 -State Listen |
    Select-Object LocalAddress, LocalPort, OwningProcess
python -m flask --app backend.app run --host 127.0.0.1 --port 5001
```

With the alternate port, open [http://127.0.0.1:5001/](http://127.0.0.1:5001/) and use that port for health checks too. If the Ollama port is already in use and its API responds, use the running instance.

If another application occupies 11434, set `OLLAMA_PORT=11435` in the project's `.env` and run these commands in a separate Ollama PowerShell window. Restart Flask and use the new port in the Ollama health check.

```powershell
$env:OLLAMA_HOST = '127.0.0.1:11435'
ollama serve
```

## G. Daily usage

For each session, change to the project root, activate the environment or use the venv interpreter, verify Ollama, and start Flask as in section D. Open the chat from the Flask address. Creating the environment, installing dependencies, setting credentials, downloading models, and restoring Chroma are setup or maintenance steps.

History is stored in the browser tab session. **Clear chat** removes it. Include relevant company, role, or year details in follow-up questions so the current question can be planned independently.

## H. Shutdown

1. Let an in-flight answer finish and press **Ctrl+C** in the Flask terminal.
2. Close the browser tab. Use **Clear chat** first if you want to remove that tab's stored conversation. The frontend shuts down with Flask.
3. If you started `ollama serve` in a terminal, press **Ctrl+C** in that terminal. For the Windows desktop app, quit it from the tray when other tasks are finished. Use `ollama ps` to inspect loaded models or `ollama stop deepseek-r1:7b` to unload that model while leaving the server running.
4. Run `deactivate` if you activated the virtual environment and want to keep using that PowerShell window.
