# Scripture evaluation history

Each numbered directory describes one project change. The tables below compare the same 137 held-out questions across both runs.

| Run | Change | Embeddings | Answer model | Median time for both answers |
|---|---|---|---|---:|
| [1](run_1/README.md) | Local baseline | Snowflake | Llama 3.2 | 34.20 s |
| [2](run_2/README.md) | Compare retrieval, then generation | Snowflake | GLM-4.7 Flash (Workers AI) | 6.86 s |

## Held-out answer quality

**Mean correctness** gives 0%, 50% or 100% credit for grades of 0, 1 or 2. **Fully correct** counts only answers graded 2. Both measures and citation support use questions with complete grades for both methods. Context precision and recall measure agreement with the annotated passages.

| Run | Answer model | Method | Mean correctness  | Fully correct | Citation support (0–2) | Context precision / recall |
|---|---|---|---:|---:|---:|---:|
| 1 | Llama 3.2 | Semantic | 40.1% | 17.5% (24/137) | 0.68 | 13.0% / 36.3% |
| 1 | Llama 3.2 | Hybrid | 45.6% | 27.0% (37/137) | 0.75 | 14.8% / 42.8% |
| 2 | GLM-4.7 Flash | Semantic | 50.4% | 29.9% (41/137) | 1.29 | 13.0% / 36.3% |
| 2 | GLM-4.7 Flash | Hybrid | 53.6% | 34.3% (47/137) | 1.36 | 14.8% / 42.8% |

Run 1 grades are provisional. Codex graded Run 2 using saved answers, references and relevant evidence. Both runs used excerpts for some reviews and lacked independent verification. See the [Run 2 comparison](run_2/comparison.md#holdout) for the breakdowns and negative checks.

The original [31-case benchmark fixture](../backend/evals/scripture_v1.jsonl) remains available.

See the [operating instructions](../backend/evals/README.md) for resuming a run.
