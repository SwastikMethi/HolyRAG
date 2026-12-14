# Run 2 · Retrieval and hosted generation

## Change from Run 1

First compare Snowflake locally with Qwen3 Embedding 0.6B and BGE-M3 on Workers AI. Each uses the same 4,667 passage IDs, text and citations in isolated local Qdrant directories. Keep chunk boundaries, BM25, RRF, MiniLM and exact lookups fixed.

Use the 50 development cases with [frozen queries and scopes](embeddings/queries.json). The original local model resolved follow-ups once. Rank on mean per-question context F1 across both methods with lower median retrieval time as the tiebreaker. Exclude direct lookups and behavior checks from F1. Record before and after reranking metrics separately. Report the precision and recall of the exact set sent to the model.

## Generation

Freeze the selected index for Gemma 4 26B, GPT-OSS 20B and GLM-4.7 Flash on Workers AI and GPT-OSS 120B on Groq. Use each model for both follow-up rewriting and answers. Preserve fixed session history, prompt wording and alternating branch order. Use temperature 0 and up to 512 output tokens. Request low reasoning effort for GPT-OSS and disable thinking for the other two models. Record truncation and provider-specific token usage.

Grade both answers against expected facts and supporting passages. Compare quality on common paired questions. Prefer models below 10 seconds median for both answers, rank by average correctness and citation support, then by fewer unsupported negative answers and lower median latency. When no model meets the target, review the tradeoff before proceeding. Use only the selected configuration on the 200 held-out cases.

## Interpretation

Scores reflect model and provider together. Run 2 also includes the embedding change if Snowflake loses. Query rewrites can affect the retrieved passages. Exact lookups have no generation in the benchmark. Reference interpretations and negative cases are separate. The CLI saves results after each case. An interrupted or ungraded run has no winner.

## Progress

Selected embedding model: snowflake. Selected answer model: glm_4_7_flash. Held-out results recorded with 0 reviews pending.

[Retrieval](embeddings/comparison.md) · [Answer comparison](comparison.md) · [Configuration](config.json)
