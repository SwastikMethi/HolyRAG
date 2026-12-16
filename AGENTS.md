# Repository Guidelines

## Project structure

HolyRAG compares Semantic and Hybrid retrieval across the Bhagavad Gita, Quran and Bible. Keep exact references on the metadata lookup path.

- `backend/api.py` exposes FastAPI routes. `backend/main.py` runs terminal chat. `backend/config.py` defines active defaults.
- `backend/services/chat_service.py` connects ingestion-independent retrieval and generation. Put corpus processing in `ingestion/`, search in `retrieval/`, prompts and citations in `generation/`, and database and model clients in `shared/`. Keep retrieval independent of evals.
- `frontend/src/` contains React views and the API client.
- `evals/` contains fixtures, evaluation tools and numbered reports. Preserve historical artifacts. Keep datasets, indexes, model weights, backups and local results under ignored `data/`.

## Development commands

Follow the [setup guide](README.md#run-locally) for Python 3.12, Node.js, Ollama and MiniLM. Run commands from the root with the virtual environment active.

| Command | Purpose |
|---|---|
| `python -m pip install -r backend/requirements.txt` | Install dependencies. |
| `python -m backend.services.ingestion.data_ingestion_service` | Build the local index. |
| `python -m uvicorn backend.api:app --port 8000` | Start the API. |
| `npm --prefix frontend ci` | Install locked frontend dependencies. |
| `npm --prefix frontend run dev` | Start Vite. |

Stop the API before ingestion or CLI evaluations. Embedded Qdrant needs a single owner.

## Style and tests

Use four spaces, snake_case and a 4-7 word purpose comment above each Python service function. In JSX use two spaces, single quotes, PascalCase components and camelCase handlers. Match nearby formatting.

Mirror the service packages in `tests/`. Use unittest, `test_*.py` files, isolated indexes and mocked providers. Run `python -m unittest discover -s tests`. For UI changes run `npm --prefix frontend run build` and check chat and Benchmark in the browser.

Validate fixture changes with `python -m evals.validate`. Read the [roadmap](evals/OPTIMIZATION_PLAN.md), master checkpoint and current progress before experiments. Resume compatible checkpoints. Compare paired development cases, then pause for a decision before promotion or holdout.

## Commits and pull requests

Use short subjects like `Document local setup and evaluation workflows`. Describe the change, link issues and list checks. Include screenshots or paired retrieval metrics when applicable. Keep secrets in `backend/.env` and check staged files for credentials.
