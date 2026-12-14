# Repository Guidelines

## Project Structure

HolyRAG compares Semantic and Hybrid retrieval across the Bhagavad Gita, Quran, and Bible. Keep exact verse and range lookups on the metadata path.

- `backend/api.py` exposes FastAPI routes. `backend/main.py` handles chat, retrieval, and citations. `backend/services/` contains ingestion, embeddings, hybrid search, model clients, and benchmark jobs.
- `frontend/src/` contains React components, CSS, and the API client. Start with `main.jsx` for chat or `benchmark.jsx` for evaluations.
- `backend/evals/` stores question fixtures and validation code. Preserve published reports under `evals/run_*/`. Keep downloaded texts, model weights, Qdrant indexes, and local results under the ignored `data/` directory.

## Development Commands

Follow the [setup guide](README.md#run-locally) for Python 3.12, Node.js, Ollama, and MiniLM. Run commands from the repository root with `.venv` active.

| Command | Purpose |
|---|---|
| `python -m pip install -r backend/requirements.txt` | Install backend dependencies. |
| `python -m backend.services.ingestion` | Download the editions and build the local index. |
| `python -m uvicorn backend.api:app --port 8000` | Start FastAPI. |
| `npm --prefix frontend ci` | Install locked frontend dependencies. |
| `npm --prefix frontend run dev` | Start Vite in another terminal on port 5173. |
| `npm --prefix frontend run build` | Build the production frontend. |

Stop the API before ingestion or CLI evaluations. Only one process can open the same embedded Qdrant directory.

## Coding Style

Use four spaces and `snake_case` functions in Python. Add a 4–7 word purpose comment above each service function. In JSX, use two spaces, single quotes, and omit semicolons. Name components in `PascalCase` and handlers in `camelCase`. Match nearby code since the repository has no configured linter or formatter.

## Testing and Evaluation

Run `python -m unittest discover -s backend`. Add `test_*` methods in `backend/test_*.py` for changed behavior. Mock provider calls and use isolated indexes. The suite has no coverage threshold. For UI changes, build the frontend and check chat and Benchmark in the browser.

After editing the 250-case fixture, run `python -m backend.evals.validate`. Compare retrieval changes on matching development cases before running the holdout. See the [benchmark guide](backend/evals/README.md).

## Commits and Pull Requests

Use short, descriptive subjects like `Document local setup and evaluation workflows`. Describe the change, link relevant issues, and list checks run. Include screenshots for UI changes or paired metrics for retrieval changes. Keep provider credentials in `backend/.env` and check staged files for secrets.
