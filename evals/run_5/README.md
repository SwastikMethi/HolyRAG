# Run 5 — Chunking, HNSW and Neo4j

This retrieval-only experiment replays the 50 Run 2 development queries. The report compares Semantic and Hybrid retrieval while using the same Snowflake embeddings, BM25, RRF and MiniLM settings. Run 4 was skipped. Run 3 remains available in its own directory.

| Variant | Configuration |
|---|---|
| A | Original overlapping chunks in embedded Qdrant |
| A0 | Original chunk limits with zero overlap |
| B | Small children in embedded Qdrant |
| C | Small children with local chapter expansion |
| D | Server Qdrant exact vector search with local expansion |
| E | Server Qdrant HNSW with local expansion |
| F | Neo4j vector search over the same children |
| G | Neo4j vector search with verse relationship traversal |

## Run locally

Activate the project virtual environment and install the backend requirements. Start Ollama with `snowflake-arctic-embed` available and make sure the MiniLM ranker and pinned scripture editions are cached. Stop the API so the benchmark can open the original embedded Qdrant index. Start the local containers with a dedicated Neo4j password.

```powershell
$env:RUN5_NEO4J_PASSWORD = Read-Host 'Local Run 5 Neo4j password' -MaskInput
docker compose -f compose.run5.yaml up -d
python -m backend.run_iterations --run 5
python -m backend.run_iterations --run 5 --status
python -m backend.run_iterations --run 5 --resume
python -m backend.run_iterations --run 5 --report
```

Use the same password after restarting the terminals. The local runner also accepts a password saved in the ignored `data/indexes/run_5/neo4j_password` file. Configure alternate local endpoints with `RUN5_QDRANT_URL` and `RUN5_NEO4J_URI`. The embedded configurations can run before the containers are available.

Set `RUN5_RERANK_DEVICE=cuda` before starting a fresh benchmark to run the same MiniLM weights on an NVIDIA GPU. The run records the device and reuses it on resume. Compare latency within a single device configuration.

## Compare results

Read [comparison.md](comparison.md) for the results and [selection.json](selection.json) for per-question differences. Individual ranked passages, exact lookup results and actual selected context are checkpointed under `data/evals/run_5/`. The experiment scores 33 comparable questions and records the remaining cases as separate diagnostics. Context F1 combines unique verse precision with annotated evidence requirement recall. Median retrieval time breaks ties among variants that improve on A. ANN recall measures dense result overlap with exact search. The holdout remains reserved for the final configuration.

The [HNSW verification](hnsw_verification.json) records indexed vector counts and observed exact and approximate search paths from [Qdrant telemetry](https://api.qdrant.tech/master/api-reference/service/telemetry).

Use [PROGRESS.md](PROGRESS.md) to resume the run. Review the recommendation before promoting a configuration.
