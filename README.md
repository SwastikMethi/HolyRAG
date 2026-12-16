# HolyRAG

HolyRAG is a scripture study app for the Bhagavad Gita, Quran, and Bible. Look up a verse or range, ask about a theme, or compare how the texts address the same question. The React app shows cited answers side by side and lets you inspect the retrieved passages, their ranks, and the passages sent to the answer model. Chat history lives in the current session.

The FastAPI backend stores verse-aligned chunks and citation metadata in embedded Qdrant. For thematic questions, **Semantic** uses dense vector search and **Hybrid** combines dense search with BM25 using Reciprocal Rank Fusion. Both rerank their candidates with the same local MiniLM cross-encoder. Requests such as `Show Gita 1:7 and 16:6` retrieve verses by metadata. Chat passes those verses to the answer model, while exact benchmark cases check the verse coordinates with generation disabled.

| Text | Indexed English edition | Dataset |
|---|---|---|
| Bhagavad Gita | Shri Purohit Swami | [gita-data](https://github.com/ravisiyer/gita-data) |
| Quran | Marmaduke Pickthall | [quran-json](https://github.com/risan/quran-json) |
| Bible | World English Bible | [bible-data](https://github.com/midvash/bible-data) |

## Run locally

Install Git, Python 3.12, Node.js 20.19 or later on the 20.x line (or Node.js 22.12 or later), and Ollama. The first setup downloads the datasets and model files. Qdrant runs inside the backend process and stores its files under `data/`. [Download Ollama](https://ollama.com/download).

### 1. Install the backend

```sh
git clone https://github.com/SwastikMethi/HolyRAG.git
cd HolyRAG
```

On Windows with PowerShell, create the virtual environment and copy the settings template.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
if (-not (Test-Path -LiteralPath backend/.env)) { Copy-Item -LiteralPath backend/.env.example -Destination backend/.env }
```

On macOS or Linux, use the corresponding shell commands.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
cp -n backend/.env.example backend/.env
```

Run the remaining backend commands from the repository root with the virtual environment active.

```sh
python -m pip install -r backend/requirements.txt
```

### 2. Configure the models and build the index

For chat with local inference, set these values in `backend/.env`.

```dotenv
EMBEDDING_MODEL=snowflake
CHAT_MODEL=llama3.2:latest
```

The default uses GLM-4.7 Flash on Workers AI. Set `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` in the ignored `backend/.env` file. The hosted model receives the question, relevant history and selected passages. Select Llama explicitly for local chat. Provider errors never switch models. See [runtime settings](backend/config.py).

If Ollama is stopped, start it with `ollama serve` in a separate terminal. Pull the embedding model. Pull Llama 3.2 only for local generation.

```sh
ollama pull snowflake-arctic-embed:latest
ollama pull llama3.2:latest
```

Download the MiniLM reranker and ingest the three editions on first setup. Existing users can keep their Snowflake index unchanged.

```sh
python -c "from huggingface_hub import snapshot_download; snapshot_download('cross-encoder/ms-marco-MiniLM-L6-v2', local_dir='data/models/ms-marco-MiniLM-L6-v2', allow_patterns=['*.json', 'vocab.txt', 'model.safetensors'])"
python -m backend.services.ingestion.data_ingestion_service
```

### 3. Start the API and frontend

From the repository root, start the backend.

```sh
python -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
```

In another terminal at the repository root, install the frontend dependencies and start Vite.

```sh
npm --prefix frontend ci
npm --prefix frontend run dev
```

Open [the local app](http://127.0.0.1:5173). Vite forwards `/api` requests to port 8000. Try `Show Gita 1:7–10` for a direct lookup or `How do the Gita, Quran, and Bible describe generosity?` to compare the retrieval methods.

## Run and compare evaluations


### In the browser

Open **Benchmark** to run the 31-question smoke test, inspect passages and timings, and grade the answers. You can stop after a case and resume from the stored checkpoint. Chat pauses while a benchmark owns the worker.

### From the command line

Stop the API first. The terminal chatbot, ingestion and CLI benchmarks need exclusive access to the embedded index. Run these commands from the root with the virtual environment active.

```sh
python -m unittest discover -s tests
python -m evals.validate --qdrant-path data/qdrant
python -m evals.evaluate --suite evals/fixtures/scripture_v2.jsonl --split development --retrieval-only --queries evals/run_5/queries.json --output data/evals/development_retrieval.json
python -m evals.report data/evals/development_retrieval.json
```

The frozen retrieval check needs Snowflake and MiniLM. Use a fresh output path or pass `--resume` with matching settings. See the [evaluation guide](evals/README.md) for paired reports, scoring, generated answers and manual review.

## Project map

- [Architecture](docs/ARCHITECTURE.md) covers the four service packages and the chat workflow. Run `python -m backend.main` for the terminal chatbot.
- [Project history](docs/PROJECT_HISTORY.md) explains the experiments and the approved configuration.
- [Migration guide](docs/RESTRUCTURING.md) maps older commands and explains backup recovery.
- [Optimization plan](evals/OPTIMIZATION_PLAN.md) tracks future retrieval work.
- [Contribution guide](AGENTS.md) covers coding style and testing. Build the production frontend with `npm --prefix frontend run build`.
