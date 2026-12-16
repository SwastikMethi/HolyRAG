# HolyRAG project history

HolyRAG began as a local scripture chatbot. It ingests the Purohit Gita, Pickthall Quran and World English Bible. Two missing Gita translations (1:7 and 16:6) received independent source links. Explicit references moved to coordinate lookup after semantic retrieval returned unrelated passages. Session history, BM25, reciprocal rank fusion (RRF), MiniLM and a React comparison view followed. A 31-question smoke test grew into 250 questions with fixed histories, negative cases and separate development and holdout splits.

## Decisions from the numbered runs

| Run | Question | Finding |
|---|---|---|
| [1](../evals/run_1/README.md) | How well does the local stack work? | Llama 3.2 with Snowflake established the baseline. Hybrid mean correctness was 45.6% on 137 shared holdout questions. |
| [2](../evals/run_2/comparison.md) | Which embedding and generation models should we use? | Snowflake retained its place. GLM-4.7 Flash raised Hybrid mean correctness to 53.6% and the fully correct share to 34.3%. This remains the approved stack. |
| [3](../evals/run_3/comparison.md) | Does structured query planning help? | On 33 shared development questions, Hybrid correctness fell from 51.5% to 50.0%. Median time for both answers rose from 7.03 to 10.57 seconds. |
| 4 | Should we optimize quotation matching? | Skipped given the limited expected use of full quotations. All six recognizable-phrase cases later had complete baseline coverage. |
| [5](../evals/run_5/comparison.md) | How do chunk size, expansion and storage affect evidence? | All 400 executions finished. Small children raised precision. Expansion improved recall. No configuration was promoted. |

Run 1 grades were provisional. Some Run 2 reviews used excerpts without independent verification. The original holdout has already been examined.

## Run 5 Hybrid retrieval

These means use 33 routed development questions. Verse precision counts unique annotated verses. Recall measures satisfied evidence groups. F1 averages the per-question harmonic means. No answers were generated.

| Configuration | Verse precision | Recall | F1 |
|---|---:|---:|---:|
| Existing overlapping chunks | 3.9% | 47.5% | 6.4% |
| Zero overlap | 3.5% | 49.0% | 6.3% |
| Child only | 8.1% | 29.3% | 8.0% |
| Expanded children, embedded and server exact | 4.0% | 53.5% | 7.2% |
| HNSW with expansion | 3.9% | 50.5% | 7.1% |
| Neo4j child only | 8.1% | 29.3% | 8.1% |
| Neo4j graph expansion | 3.9% | 50.5% | 7.1% |

The leading F1 came with a drop in recall. Its paired interval versus the baseline included zero. The six theme questions had 33.3% baseline recall and only one of nine comparisons had complete evidence. All 48 requirements on this subset had a single accepted reference each, so valid alternatives may earn no credit.

## Exploratory development checks

Trimming the saved expanded context to two verses on each side of selected children yielded 5.8% precision, 52.0% recall and 9.8% F1. This result needs independent validation.

Separately, increasing the fused pool to 50 per scope raised candidate recall from 52.0% to 71.2%. After MiniLM and selection, context recall fell from 47.5% to 43.9%. A larger pool alone did not improve selection.

## Direction

Audit the editions and preserve their original wording. Then test semantic metadata, improved searchable representations and metadata-aware BM25 and dense retrieval before tuning reranking, context selection and generation. This is a hypothesis for the next [optimization phase](../evals/OPTIMIZATION_PLAN.md).
