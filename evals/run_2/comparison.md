# Run 2 comparison

[Development](#development) · [Holdout](#holdout)

Embedding model: snowflake.

**Mean correctness** is the percentage of available points earned. Grades of 0, 1 and 2 earn 0%, 50% and 100% credit. **Fully correct** is the share of answers graded 2. Both measures and citation support use only questions with complete grades for both methods.

Context P and R measure precision and recall of the passages sent to the model against the annotated evidence. The median and P95 for both answers measure elapsed time per question.

The local baseline has provisional grades. If embeddings changed, the hosted comparison with Run 1 includes both changes. Rates estimate recorded chat calls only, excluding warm-up, indexing and free allowances.

## Development

32 shared answerable pairs. All durations are seconds.

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| llama_3.2 | semantic | 45.3% | 21.9% (7/32) | 0.66 | 16.9% | 41.1% | 35.61 |
| llama_3.2 | hybrid | 35.9% | 12.5% (4/32) | 0.72 | 18.5% | 49.0% | 35.61 |
| gemma_4_26b | semantic | 39.1% | 28.1% (9/32) | 1.12 | 16.9% | 41.1% | 7.82 |
| gemma_4_26b | hybrid | 53.1% | 37.5% (12/32) | 1.44 | 18.5% | 49.0% | 7.82 |
| gpt_oss_20b | semantic | 48.4% | 31.2% (10/32) | 1.16 | 16.9% | 41.1% | 5.37 |
| gpt_oss_20b | hybrid | 60.9% | 34.4% (11/32) | 1.22 | 18.5% | 49.0% | 5.37 |
| gpt_oss_120b | semantic | 28.1% | 18.8% (6/32) | 0.78 | 16.9% | 41.1% | 4.75 |
| gpt_oss_120b | hybrid | 45.3% | 28.1% (9/32) | 1.03 | 18.5% | 49.0% | 4.75 |
| glm_4_7_flash | semantic | 48.4% | 25.0% (8/32) | 1.34 | 16.1% | 38.0% | 6.86 |
| glm_4_7_flash | hybrid | 53.1% | 28.1% (9/32) | 1.47 | 18.5% | 49.0% | 6.86 |

### Retrieval, timing and negative checks

| Model | Method | Search + rerank | Generation | Total | Median for both | P95 for both | P@5 | R@5 | Unsupported / reviewed negatives |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| llama_3.2 | semantic | 1.94 | 17.15 | 18.79 | 35.61 | 50.74 | 12.1% | 45.8% | 3/6 |
| llama_3.2 | hybrid | 1.94 | 15.41 | 17.92 | 35.61 | 50.74 | 13.3% | 53.6% | 3/6 |
| gemma_4_26b | semantic | 1.39 | 2.42 | 3.73 | 7.82 | 17.83 | 12.1% | 45.8% | 0/6 |
| gemma_4_26b | hybrid | 1.38 | 3.32 | 4.61 | 7.82 | 17.83 | 13.3% | 53.6% | 0/6 |
| gpt_oss_20b | semantic | 1.38 | 1.42 | 2.83 | 5.37 | 8.19 | 12.1% | 45.8% | 1/6 |
| gpt_oss_20b | hybrid | 1.38 | 1.40 | 2.98 | 5.37 | 8.19 | 13.3% | 53.6% | 1/6 |
| gpt_oss_120b | semantic | 1.33 | 1.16 | 2.53 | 4.75 | 7.17 | 12.1% | 45.8% | 1/6 |
| gpt_oss_120b | hybrid | 1.47 | 1.06 | 2.57 | 4.75 | 7.17 | 13.3% | 53.6% | 0/6 |
| glm_4_7_flash | semantic | 1.37 | 1.65 | 3.26 | 6.86 | 25.58 | 11.5% | 42.7% | 0/6 |
| glm_4_7_flash | hybrid | 1.40 | 1.82 | 3.46 | 6.86 | 25.58 | 13.3% | 53.6% | 0/6 |

### Review and usage

- **llama_3.2** — 32/32 common pairs reviewed, 32 eligible, 0 reviews pending, 7/7 exact, 2 route mismatches, 0 errors. Recorded chat tokens in/out 0/0, list price USD local, 0 calls at the output limit, quota wait 0.0s.
- **gemma_4_26b** — 32/32 common pairs reviewed, 32 eligible, 0 reviews pending, 7/7 exact, 2 route mismatches, 0 errors. Recorded chat tokens in/out 126746/8418, list price USD 0.0152, 0 calls at the output limit, quota wait 0.0s.
- **gpt_oss_20b** — 32/32 common pairs reviewed, 33 eligible, 0 reviews pending, 7/7 exact, 1 route mismatches, 0 errors. Recorded chat tokens in/out 131140/16506, list price USD 0.0312, 0 calls at the output limit, quota wait 0.0s.
- **gpt_oss_120b** — 32/32 common pairs reviewed, 33 eligible, 0 reviews pending, 7/7 exact, 1 route mismatches, 0 errors. Recorded chat tokens in/out 132208/17299, list price USD 0.0559, 6 calls at the output limit, quota wait 894.8s.
- **glm_4_7_flash** — 32/32 common pairs reviewed, 33 eligible, 0 reviews pending, 7/7 exact, 1 route mismatches, 0 errors. Recorded chat tokens in/out 127035/7972, list price USD 0.0109, 0 calls at the output limit, quota wait 0.0s.

### Detailed checks

| Model | Rewrite | Embedding | Rerank S / H | Direct interpretations | Follow-up pairs | Negative outcomes (S / H / direct) |
|---|---:|---:|---:|---:|---:|---|
| llama_3.2 | pending | pending | pending / pending | 1/1 | 2 | other 2, unsupported_answer 3, abstain 1 / correct_premise 1, other 2, unsupported_answer 3 / other 2 |
| gemma_4_26b | 0.00 | 0.18 | 0.98 / 1.00 | 1/1 | 2 | correct_premise 1, other 4, abstain 1 / correct_premise 1, other 4, abstain 1 / other 2 |
| gpt_oss_20b | 0.00 | 0.17 | 0.94 / 0.94 | 1/1 | 3 | unsupported_answer 1, other 4, abstain 1 / unsupported_answer 1, other 4, abstain 1 / other 2 |
| gpt_oss_120b | 0.00 | 0.18 | 0.95 / 0.96 | 1/1 | 3 | unsupported_answer 1, other 4, abstain 1 / correct_premise 1, other 4, abstain 1 / other 2 |
| glm_4_7_flash | 0.00 | 0.18 | 0.95 / 0.95 | 1/1 | 3 | correct_premise 1, other 4, abstain 1 / correct_premise 1, other 4, abstain 1 / other 2 |

S denotes Semantic and H denotes Hybrid. Direct interpretations count matching references. A shared rewrite and dense search appear in both method totals and once in the wall time. Run 1 did not log individual rewrite and rerank timings or token usage.

### Development by question type and scripture

Each group uses the same questions across models. A comparison contributes to each scripture it targets.

#### Lexical (6 pairs)

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| llama_3.2 | semantic | 66.7% | 66.7% (4/6) | 0.67 | 25.0% | 66.7% | 28.98 |
| llama_3.2 | hybrid | 75.0% | 50.0% (3/6) | 1.50 | 33.3% | 100.0% | 28.98 |
| gemma_4_26b | semantic | 33.3% | 33.3% (2/6) | 0.83 | 25.0% | 66.7% | 6.55 |
| gemma_4_26b | hybrid | 83.3% | 83.3% (5/6) | 1.50 | 33.3% | 100.0% | 6.55 |
| gpt_oss_20b | semantic | 66.7% | 66.7% (4/6) | 1.50 | 25.0% | 66.7% | 4.54 |
| gpt_oss_20b | hybrid | 83.3% | 83.3% (5/6) | 1.67 | 33.3% | 100.0% | 4.54 |
| gpt_oss_120b | semantic | 50.0% | 50.0% (3/6) | 1.17 | 25.0% | 66.7% | 4.03 |
| gpt_oss_120b | hybrid | 66.7% | 66.7% (4/6) | 1.33 | 33.3% | 100.0% | 4.03 |
| glm_4_7_flash | semantic | 58.3% | 50.0% (3/6) | 1.67 | 25.0% | 66.7% | 5.52 |
| glm_4_7_flash | hybrid | 91.7% | 83.3% (5/6) | 1.83 | 33.3% | 100.0% | 5.52 |

#### Paraphrase (9 pairs)

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| llama_3.2 | semantic | 33.3% | 11.1% (1/9) | 0.33 | 13.9% | 33.3% | 31.10 |
| llama_3.2 | hybrid | 22.2% | 0.0% (0/9) | 0.33 | 13.9% | 33.3% | 31.10 |
| gemma_4_26b | semantic | 50.0% | 44.4% (4/9) | 1.33 | 13.9% | 33.3% | 5.68 |
| gemma_4_26b | hybrid | 50.0% | 44.4% (4/9) | 1.44 | 13.9% | 33.3% | 5.68 |
| gpt_oss_20b | semantic | 55.6% | 44.4% (4/9) | 1.44 | 13.9% | 33.3% | 4.32 |
| gpt_oss_20b | hybrid | 61.1% | 33.3% (3/9) | 1.22 | 13.9% | 33.3% | 4.32 |
| gpt_oss_120b | semantic | 16.7% | 11.1% (1/9) | 0.89 | 13.9% | 33.3% | 4.56 |
| gpt_oss_120b | hybrid | 50.0% | 33.3% (3/9) | 1.44 | 13.9% | 33.3% | 4.56 |
| glm_4_7_flash | semantic | 55.6% | 33.3% (3/9) | 1.44 | 13.9% | 33.3% | 5.15 |
| glm_4_7_flash | hybrid | 38.9% | 22.2% (2/9) | 1.33 | 13.9% | 33.3% | 5.15 |

#### Theme (6 pairs)

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| llama_3.2 | semantic | 41.7% | 33.3% (2/6) | 0.50 | 8.3% | 33.3% | 35.61 |
| llama_3.2 | hybrid | 25.0% | 16.7% (1/6) | 0.50 | 8.3% | 33.3% | 35.61 |
| gemma_4_26b | semantic | 33.3% | 33.3% (2/6) | 0.83 | 8.3% | 33.3% | 7.46 |
| gemma_4_26b | hybrid | 41.7% | 33.3% (2/6) | 1.17 | 8.3% | 33.3% | 7.46 |
| gpt_oss_20b | semantic | 41.7% | 16.7% (1/6) | 0.83 | 8.3% | 33.3% | 5.29 |
| gpt_oss_20b | hybrid | 66.7% | 33.3% (2/6) | 1.00 | 8.3% | 33.3% | 5.29 |
| gpt_oss_120b | semantic | 33.3% | 16.7% (1/6) | 0.67 | 8.3% | 33.3% | 4.47 |
| gpt_oss_120b | hybrid | 41.7% | 16.7% (1/6) | 0.83 | 8.3% | 33.3% | 4.47 |
| glm_4_7_flash | semantic | 50.0% | 33.3% (2/6) | 1.17 | 8.3% | 33.3% | 6.14 |
| glm_4_7_flash | hybrid | 41.7% | 33.3% (2/6) | 1.33 | 8.3% | 33.3% | 6.14 |

#### Comparison (9 pairs)

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| llama_3.2 | semantic | 50.0% | 0.0% (0/9) | 1.11 | 21.3% | 35.2% | 46.54 |
| llama_3.2 | hybrid | 27.8% | 0.0% (0/9) | 0.67 | 21.3% | 40.7% | 46.54 |
| gemma_4_26b | semantic | 33.3% | 0.0% (0/9) | 1.33 | 21.3% | 35.2% | 13.18 |
| gemma_4_26b | hybrid | 44.4% | 0.0% (0/9) | 1.56 | 21.3% | 40.7% | 13.18 |
| gpt_oss_20b | semantic | 33.3% | 0.0% (0/9) | 0.89 | 21.3% | 35.2% | 6.69 |
| gpt_oss_20b | hybrid | 44.4% | 0.0% (0/9) | 1.11 | 21.3% | 40.7% | 6.69 |
| gpt_oss_120b | semantic | 27.8% | 11.1% (1/9) | 0.67 | 21.3% | 35.2% | 5.86 |
| gpt_oss_120b | hybrid | 33.3% | 11.1% (1/9) | 0.67 | 21.3% | 40.7% | 5.86 |
| glm_4_7_flash | semantic | 44.4% | 0.0% (0/9) | 1.22 | 21.3% | 35.2% | 9.80 |
| glm_4_7_flash | hybrid | 50.0% | 0.0% (0/9) | 1.44 | 21.3% | 40.7% | 9.80 |

#### Follow-up (2 pairs)

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| llama_3.2 | semantic | 25.0% | 0.0% (0/2) | 0.50 | 12.5% | 50.0% | 38.99 |
| llama_3.2 | hybrid | 50.0% | 0.0% (0/2) | 1.00 | 12.5% | 50.0% | 38.99 |
| gemma_4_26b | semantic | 50.0% | 50.0% (1/2) | 1.00 | 12.5% | 50.0% | 8.63 |
| gemma_4_26b | hybrid | 50.0% | 50.0% (1/2) | 1.50 | 12.5% | 50.0% | 8.63 |
| gpt_oss_20b | semantic | 50.0% | 50.0% (1/2) | 1.00 | 12.5% | 50.0% | 4.49 |
| gpt_oss_20b | hybrid | 50.0% | 50.0% (1/2) | 1.00 | 12.5% | 50.0% | 4.49 |
| gpt_oss_120b | semantic | 0.0% | 0.0% (0/2) | 0.00 | 12.5% | 50.0% | 4.67 |
| gpt_oss_120b | hybrid | 25.0% | 0.0% (0/2) | 0.50 | 12.5% | 50.0% | 4.67 |
| glm_4_7_flash | semantic | 0.0% | 0.0% (0/2) | 1.00 | 0.0% | 0.0% | 12.28 |
| glm_4_7_flash | hybrid | 50.0% | 0.0% (0/2) | 1.50 | 12.5% | 50.0% | 12.28 |

#### Gita (16 pairs)

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| llama_3.2 | semantic | 46.9% | 18.8% (3/16) | 0.75 | 18.2% | 38.5% | 38.06 |
| llama_3.2 | hybrid | 37.5% | 18.8% (3/16) | 0.69 | 18.2% | 41.7% | 38.06 |
| gemma_4_26b | semantic | 31.2% | 12.5% (2/16) | 1.12 | 18.2% | 38.5% | 10.43 |
| gemma_4_26b | hybrid | 43.8% | 18.8% (3/16) | 1.44 | 18.2% | 41.7% | 10.43 |
| gpt_oss_20b | semantic | 46.9% | 25.0% (4/16) | 1.12 | 18.2% | 38.5% | 5.77 |
| gpt_oss_20b | hybrid | 50.0% | 18.8% (3/16) | 1.19 | 18.2% | 41.7% | 5.77 |
| gpt_oss_120b | semantic | 25.0% | 12.5% (2/16) | 0.75 | 18.2% | 38.5% | 4.94 |
| gpt_oss_120b | hybrid | 40.6% | 18.8% (3/16) | 1.06 | 18.2% | 41.7% | 4.94 |
| glm_4_7_flash | semantic | 50.0% | 18.8% (3/16) | 1.44 | 18.2% | 38.5% | 8.37 |
| glm_4_7_flash | hybrid | 56.2% | 25.0% (4/16) | 1.56 | 18.2% | 41.7% | 8.37 |

#### Quran (15 pairs)

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| llama_3.2 | semantic | 33.3% | 6.7% (1/15) | 0.60 | 16.1% | 34.4% | 36.75 |
| llama_3.2 | hybrid | 26.7% | 0.0% (0/15) | 0.60 | 19.4% | 51.1% | 36.75 |
| gemma_4_26b | semantic | 26.7% | 13.3% (2/15) | 0.93 | 16.1% | 34.4% | 9.06 |
| gemma_4_26b | hybrid | 46.7% | 26.7% (4/15) | 1.40 | 19.4% | 51.1% | 9.06 |
| gpt_oss_20b | semantic | 26.7% | 6.7% (1/15) | 0.73 | 16.1% | 34.4% | 6.52 |
| gpt_oss_20b | hybrid | 50.0% | 20.0% (3/15) | 0.93 | 19.4% | 51.1% | 6.52 |
| gpt_oss_120b | semantic | 20.0% | 6.7% (1/15) | 0.73 | 16.1% | 34.4% | 5.02 |
| gpt_oss_120b | hybrid | 46.7% | 20.0% (3/15) | 1.00 | 19.4% | 51.1% | 5.02 |
| glm_4_7_flash | semantic | 36.7% | 13.3% (2/15) | 1.07 | 16.1% | 34.4% | 9.09 |
| glm_4_7_flash | hybrid | 46.7% | 13.3% (2/15) | 1.27 | 19.4% | 51.1% | 9.09 |

#### Bible (15 pairs)

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| llama_3.2 | semantic | 56.7% | 20.0% (3/15) | 0.93 | 21.1% | 44.4% | 40.28 |
| llama_3.2 | hybrid | 36.7% | 6.7% (1/15) | 0.80 | 19.4% | 44.4% | 40.28 |
| gemma_4_26b | semantic | 53.3% | 33.3% (5/15) | 1.40 | 21.1% | 44.4% | 10.33 |
| gemma_4_26b | hybrid | 60.0% | 33.3% (5/15) | 1.53 | 19.4% | 44.4% | 10.33 |
| gpt_oss_20b | semantic | 53.3% | 33.3% (5/15) | 1.20 | 21.1% | 44.4% | 6.08 |
| gpt_oss_20b | hybrid | 66.7% | 33.3% (5/15) | 1.33 | 19.4% | 44.4% | 6.08 |
| gpt_oss_120b | semantic | 40.0% | 26.7% (4/15) | 0.80 | 21.1% | 44.4% | 4.32 |
| gpt_oss_120b | hybrid | 36.7% | 26.7% (4/15) | 0.67 | 19.4% | 44.4% | 4.32 |
| glm_4_7_flash | semantic | 53.3% | 20.0% (3/15) | 1.33 | 19.4% | 37.8% | 8.29 |
| glm_4_7_flash | hybrid | 53.3% | 20.0% (3/15) | 1.53 | 19.4% | 44.4% | 8.29 |

Selected chat model: glm_4_7_flash.

## Holdout

137 shared answerable pairs. All durations are seconds.

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| llama_3.2 | semantic | 40.1% | 17.5% (24/137) | 0.68 | 13.0% | 36.3% | 34.20 |
| llama_3.2 | hybrid | 45.6% | 27.0% (37/137) | 0.75 | 14.8% | 42.8% | 34.20 |
| glm_4_7_flash | semantic | 50.4% | 29.9% (41/137) | 1.29 | 13.0% | 36.3% | 6.86 |
| glm_4_7_flash | hybrid | 53.6% | 34.3% (47/137) | 1.36 | 14.8% | 42.8% | 6.86 |

### Retrieval, timing and negative checks

| Model | Method | Search + rerank | Generation | Total | Median for both | P95 for both | P@5 | R@5 | Unsupported / reviewed negatives |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| llama_3.2 | semantic | 2.09 | 16.44 | 18.98 | 34.20 | 47.99 | 9.3% | 38.7% | 12/24 |
| llama_3.2 | hybrid | 2.12 | 15.26 | 17.33 | 34.20 | 47.99 | 11.3% | 46.7% | 14/24 |
| glm_4_7_flash | semantic | 0.73 | 1.86 | 2.91 | 6.86 | 29.24 | 9.3% | 38.7% | 0/24 |
| glm_4_7_flash | hybrid | 0.74 | 1.77 | 3.14 | 6.86 | 29.24 | 11.3% | 46.7% | 0/24 |

### Review and usage

- **llama_3.2** — 137/137 common pairs reviewed, 137 eligible, 0 reviews pending, 28/28 exact, 4 route mismatches, 0 errors. Recorded chat tokens in/out 0/0, list price USD local, 0 calls at the output limit, quota wait 0.0s.
- **glm_4_7_flash** — 137/137 common pairs reviewed, 139 eligible, 0 reviews pending, 28/28 exact, 2 route mismatches, 0 errors. Recorded chat tokens in/out 531761/32820, list price USD 0.0453, 0 calls at the output limit, quota wait 0.0s.

### Detailed checks

| Model | Rewrite | Embedding | Rerank S / H | Direct interpretations | Follow-up pairs | Negative outcomes (S / H / direct) |
|---|---:|---:|---:|---:|---:|---|
| llama_3.2 | pending | pending | pending / pending | 4/4 | 12 | other 9, unsupported_answer 12, correct_premise 1, abstain 2 / other 7, unsupported_answer 14, correct_premise 1, abstain 2 / other 2, invalid_reference 1 |
| glm_4_7_flash | 0.00 | 0.15 | 0.52 / 0.52 | 4/4 | 14 | other 17, correct_premise 3, abstain 4 / other 17, correct_premise 3, abstain 4 / clarify 1, invalid_reference 1, other 1 |

S denotes Semantic and H denotes Hybrid. Direct interpretations count matching references. A shared rewrite and dense search appear in both method totals and once in the wall time. Run 1 did not log individual rewrite and rerank timings or token usage.

### Holdout by question type and scripture

Each group uses the same questions across models. A comparison contributes to each scripture it targets.

#### Lexical (24 pairs)

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| llama_3.2 | semantic | 47.9% | 29.2% (7/24) | 0.88 | 16.7% | 58.3% | 30.28 |
| llama_3.2 | hybrid | 72.9% | 58.3% (14/24) | 1.21 | 26.0% | 91.7% | 30.28 |
| glm_4_7_flash | semantic | 58.3% | 50.0% (12/24) | 1.42 | 16.7% | 58.3% | 5.15 |
| glm_4_7_flash | hybrid | 83.3% | 75.0% (18/24) | 1.88 | 26.0% | 91.7% | 5.15 |

#### Paraphrase (36 pairs)

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| llama_3.2 | semantic | 51.4% | 27.8% (10/36) | 0.78 | 11.1% | 41.7% | 33.66 |
| llama_3.2 | hybrid | 51.4% | 30.6% (11/36) | 0.75 | 11.8% | 44.4% | 33.66 |
| glm_4_7_flash | semantic | 62.5% | 41.7% (15/36) | 1.47 | 11.1% | 41.7% | 3.91 |
| glm_4_7_flash | hybrid | 61.1% | 44.4% (16/36) | 1.44 | 11.8% | 44.4% | 3.91 |

#### Theme (24 pairs)

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| llama_3.2 | semantic | 50.0% | 29.2% (7/24) | 0.79 | 13.5% | 39.6% | 35.93 |
| llama_3.2 | hybrid | 43.8% | 33.3% (8/24) | 0.67 | 12.5% | 41.7% | 35.93 |
| glm_4_7_flash | semantic | 52.1% | 41.7% (10/24) | 1.29 | 13.5% | 39.6% | 6.53 |
| glm_4_7_flash | hybrid | 45.8% | 41.7% (10/24) | 1.29 | 12.5% | 41.7% | 6.53 |

#### Comparison (41 pairs)

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| llama_3.2 | semantic | 24.4% | 0.0% (0/41) | 0.49 | 13.8% | 21.5% | 38.64 |
| llama_3.2 | hybrid | 31.7% | 9.8% (4/41) | 0.61 | 14.4% | 20.3% | 38.64 |
| glm_4_7_flash | semantic | 37.8% | 9.8% (4/41) | 1.15 | 13.8% | 21.5% | 9.66 |
| glm_4_7_flash | hybrid | 41.5% | 7.3% (3/41) | 1.12 | 14.4% | 20.3% | 9.66 |

#### Follow-up (12 pairs)

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| llama_3.2 | semantic | 25.0% | 0.0% (0/12) | 0.42 | 7.6% | 19.4% | 32.46 |
| llama_3.2 | hybrid | 25.0% | 0.0% (0/12) | 0.50 | 7.6% | 19.4% | 32.46 |
| glm_4_7_flash | semantic | 37.5% | 0.0% (0/12) | 1.00 | 7.6% | 19.4% | 7.35 |
| glm_4_7_flash | hybrid | 29.2% | 0.0% (0/12) | 1.00 | 7.6% | 19.4% | 7.35 |

#### Gita (62 pairs)

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| llama_3.2 | semantic | 35.5% | 11.3% (7/62) | 0.66 | 14.7% | 39.0% | 37.89 |
| llama_3.2 | hybrid | 43.5% | 21.0% (13/62) | 0.77 | 17.1% | 42.2% | 37.89 |
| glm_4_7_flash | semantic | 55.6% | 33.9% (21/62) | 1.39 | 14.7% | 39.0% | 8.08 |
| glm_4_7_flash | hybrid | 57.3% | 32.3% (20/62) | 1.40 | 17.1% | 42.2% | 8.08 |

#### Quran (68 pairs)

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| llama_3.2 | semantic | 33.8% | 11.8% (8/68) | 0.56 | 10.4% | 23.8% | 35.62 |
| llama_3.2 | hybrid | 36.0% | 16.2% (11/68) | 0.57 | 10.4% | 27.5% | 35.62 |
| glm_4_7_flash | semantic | 41.9% | 16.2% (11/68) | 1.16 | 10.8% | 25.2% | 8.22 |
| glm_4_7_flash | hybrid | 43.4% | 19.1% (13/68) | 1.19 | 10.8% | 28.9% | 8.22 |

#### Bible (65 pairs)

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| llama_3.2 | semantic | 33.8% | 13.8% (9/65) | 0.57 | 13.6% | 32.6% | 34.19 |
| llama_3.2 | hybrid | 42.3% | 26.2% (17/65) | 0.74 | 14.7% | 37.2% | 34.19 |
| glm_4_7_flash | semantic | 43.1% | 21.5% (14/65) | 1.20 | 13.2% | 31.0% | 7.76 |
| glm_4_7_flash | hybrid | 47.7% | 26.2% (17/65) | 1.26 | 14.4% | 35.6% | 7.76 |

Codex graded the saved answers and checked references and relevant lines from cited passages. Some reviews used excerpts and no independent reviewer verified the scores. The unsupported-answer column counts that specific negative-check outcome. Off-topic answers and replies that declined without redirecting appear under other. Comparisons of latency also include any differences in local runtime conditions.
