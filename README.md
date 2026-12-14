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
Copy-Item -LiteralPath backend/.env.example -Destination backend/.env
```

On macOS or Linux, use the corresponding shell commands.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
cp backend/.env.example backend/.env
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

The repository's [published model selection](evals/run_2/selection.json) uses Snowflake embeddings and GLM-4.7 Flash. To use that selection, leave both overrides blank and supply `CLOUDFLARE_ACCOUNT_ID` and a Workers AI token in `CLOUDFLARE_API_TOKEN`. `GROQ_API_KEY` is used when selecting the Groq model `gpt_oss_120b`. Store credentials in the ignored `backend/.env` file. Hosted answer models receive the question, relevant session history, and retrieved passages.

If Ollama is stopped, start it with `ollama serve` in a separate terminal. Pull the embedding model. Pull Llama 3.2 for local generation or for the local eval commands below.

```sh
ollama pull snowflake-arctic-embed:latest
ollama pull llama3.2:latest
```

Download the MiniLM reranker and ingest the three editions into the local index.

```sh
python -c "from huggingface_hub import snapshot_download; snapshot_download('cross-encoder/ms-marco-MiniLM-L6-v2', local_dir='data/models/ms-marco-MiniLM-L6-v2', allow_patterns=['*.json', 'vocab.txt', 'model.safetensors'])"
python -m backend.services.ingestion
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

Open **Benchmark** and select **Run all 31 cases**. Select a question to compare the two answers, timings, citations, and retrieved chunks. Grade correctness and citation support using the displayed 0–2 rubric. The summary compares complete pairs. If you stop the run, **Resume** picks up from the saved checkpoint in `data/evals/browser/`.

### From the command line

Stop the API before running a CLI benchmark against the same embedded Qdrant directory. The following commands use local models and write separate result files for the 50 development questions and 200 held-out questions.

```sh
python -m backend.evals.validate
python -m backend.evaluate --suite backend/evals/scripture_v2.jsonl --split development --encoder snowflake --chat-model llama3.2:latest --output data/evals/v2-development-local.json
python -m backend.evaluate --suite backend/evals/scripture_v2.jsonl --split holdout --encoder snowflake --chat-model llama3.2:latest --output data/evals/v2-holdout-local.json
```

Use the development split to check the configuration before running the holdout. Add `--limit 5` with a fresh output filename for a quick check. Add `--retrieval-only` to skip answer generation. Follow-up questions can still use the configured model to resolve the query. To resume, repeat the original command with `--resume` and the same output path.

To compare a hosted model with the local baseline, rerun the same split with the same encoder and a new output path. With Workers AI credentials configured, pass `--chat-model glm_4_7_flash` in place of the local model. Each run includes both retrieval methods. For a fair comparison, use the same question IDs, hold the other settings fixed, and keep development and holdout results separate.

Open the result JSON and its companion `.rubric.json` file. Score generated answers against the expected facts and cited text. Enter scores and brief reasons in the rubric, then validate and summarize the reviews.

```sh
python -m backend.evaluate --output data/evals/v2-development-local.json --grade-rubric data/evals/v2-development-local.rubric.json
```

### Read the results

| Metric | How to compare it |
|---|---|
| Duration | Compare median retrieval and reranking time, generation time, and total time on the same paired cases. |
| Precision@5 and Recall@5 | Precision measures how many top-ranked chunks overlap annotated evidence. Recall measures how many evidence requirements those chunks cover. Check the context metrics too, since only a subset of retrieved chunks goes to the model. |
| Answer correctness | A score of 1 earns half credit in **mean correctness**. **Fully correct** is the share of reviewed answers that scored 2. |
| Citation support | Review whether the cited passages support the answer's claims. This is scored separately on a 0–2 scale. |

In CLI output, `summary.comparison` contains retrieval and timing metrics, `summary.exact_lookup` contains direct verse checks, and the rubric summary contains paired answer grades. Review explicit-reference interpretations and negative cases separately from thematic comparisons.

The [evaluation history](evals/README.md) compares the local baseline with the hosted model on the same held-out questions. The [Run 2 report](evals/run_2/comparison.md) includes per-scripture and per-question-type results. See the [benchmark guide](backend/evals/README.md) for scoring details, checkpoint recovery, and the historical model-selection workflow.
