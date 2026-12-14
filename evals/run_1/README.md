# Run 1 · Local Llama baseline

This archive records the first full 250-case benchmark. The earlier 31-case benchmark had different questions and remains available in React.

Snowflake Arctic Embed encoded 4,667 existing verse chunks. Local Qdrant served dense retrieval. Hybrid added BM25 with reciprocal rank fusion. MiniLM reranked both candidate sets. Ollama ran Llama 3.2 for follow-up rewriting and answers with temperature 0 and a 512-token answer limit.

| Split | Finished | Eligible pairs | Median until both answers finished | Exact checks |
|---|---:|---:|---:|---:|
| Development | 50 | 32 | 35.61 s | 7/7 |
| Held-out | 200 | 137 | 34.20 s | 28/28 |

Hybrid improved held-out Recall@5 by 8 percentage points. Final context recall fell to 20.3% on cross-book questions. Neither system fully redirected the 16 unrelated held-out questions. Quality grades are provisional and many relied on excerpts.

[Full comparison](comparison.md) · [Original settings](config.json) · [Development results](llama_3.2/development.json) · [Development rubric](llama_3.2/development.rubric.json) · [Held-out results](llama_3.2/holdout.json) · [Held-out rubric](llama_3.2/holdout.rubric.json)

The raw reports and rubrics are byte-for-byte copies. Their embedded paths still identify the original files in `data/evals`.
