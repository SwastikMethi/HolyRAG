# Run 3 comparison

Both runs used GLM-4.7 Flash on Workers AI and the same Snowflake index. Run 3 adds structured planning for comparisons and follow-ups. Latency reflects observed conditions across evaluation sessions. Answer scores use the saved manually reviewed rubric.

## Development

33 shared answerable pairs. All durations are seconds.

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| Run 2 | semantic | 47.0% | 24.2% (8/33) | 1.30 | 15.7% | 36.9% | 7.03 |
| Run 2 | hybrid | 51.5% | 27.3% (9/33) | 1.42 | 17.9% | 47.5% | 7.03 |
| Run 3 | semantic | 45.5% | 21.2% (7/33) | 1.36 | 15.4% | 37.9% | 10.57 |
| Run 3 | hybrid | 50.0% | 27.3% (9/33) | 1.42 | 16.9% | 45.5% | 10.57 |

### Retrieval, timing and negative checks

| Model | Method | Search + rerank | Generation | Total | Median for both | P95 for both | P@5 | R@5 | Unsupported / reviewed negatives |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Run 2 | semantic | 1.39 | 1.63 | 3.26 | 7.03 | 25.58 | 11.1% | 41.4% | 0/6 |
| Run 2 | hybrid | 1.41 | 1.85 | 3.66 | 7.03 | 25.58 | 12.9% | 52.0% | 0/6 |
| Run 3 | semantic | 1.98 | 2.09 | 4.40 | 10.57 | 59.46 | 11.3% | 42.4% | 0/6 |
| Run 3 | hybrid | 2.03 | 1.72 | 4.68 | 10.57 | 59.46 | 12.7% | 51.0% | 0/6 |

### Review and usage

- **Run 2** — 33/33 common pairs reviewed, 33 eligible, 0 reviews pending, 7/7 exact, 1 route mismatches, 0 errors. Recorded chat tokens in/out 127035/7972, list price USD 0.0109, 0 calls at the output limit, quota wait 0.0s.
- **Run 3** — 33/33 common pairs reviewed, 34 eligible, 0 reviews pending, 7/7 exact, 0 route mismatches, 0 errors. Recorded chat tokens in/out 130433/8563, list price USD 0.0113, 0 calls at the output limit, quota wait 0.0s.

### Detailed checks

| Model | Rewrite | Embedding | Rerank S / H | Direct interpretations | Follow-up pairs | Negative outcomes (S / H / direct) |
|---|---:|---:|---:|---:|---:|---|
| Run 2 | 0.00 | 0.18 | 0.94 / 0.94 | 1/1 | 3 | correct_premise 1, other 4, abstain 1 / correct_premise 1, other 4, abstain 1 / other 2 |
| Run 3 | 0.00 | 0.15 | 1.36 / 1.22 | 1/1 | 4 | correct_premise 1, other 4, abstain 1 / correct_premise 1, other 4, abstain 1 / clarify 1, invalid_reference 1 |

S denotes Semantic and H denotes Hybrid. Direct interpretations count matching references. A shared rewrite and dense search appear in both method totals and once in the wall time. Run 1 did not log individual rewrite and rerank timings or token usage.

### Development by question type and scripture

Each group uses the same questions across models. A comparison contributes to each scripture it targets.

#### Lexical (6 pairs)

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| Run 2 | semantic | 58.3% | 50.0% (3/6) | 1.67 | 25.0% | 66.7% | 5.52 |
| Run 2 | hybrid | 91.7% | 83.3% (5/6) | 1.83 | 33.3% | 100.0% | 5.52 |
| Run 3 | semantic | 58.3% | 50.0% (3/6) | 1.67 | 25.0% | 66.7% | 5.67 |
| Run 3 | hybrid | 83.3% | 66.7% (4/6) | 1.83 | 33.3% | 100.0% | 5.67 |

#### Paraphrase (9 pairs)

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| Run 2 | semantic | 55.6% | 33.3% (3/9) | 1.44 | 13.9% | 33.3% | 5.15 |
| Run 2 | hybrid | 38.9% | 22.2% (2/9) | 1.33 | 13.9% | 33.3% | 5.15 |
| Run 3 | semantic | 38.9% | 22.2% (2/9) | 1.33 | 13.9% | 33.3% | 10.42 |
| Run 3 | hybrid | 38.9% | 22.2% (2/9) | 1.44 | 13.9% | 33.3% | 10.42 |

#### Theme (6 pairs)

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| Run 2 | semantic | 50.0% | 33.3% (2/6) | 1.17 | 8.3% | 33.3% | 6.14 |
| Run 2 | hybrid | 41.7% | 33.3% (2/6) | 1.33 | 8.3% | 33.3% | 6.14 |
| Run 3 | semantic | 41.7% | 16.7% (1/6) | 1.33 | 8.3% | 33.3% | 8.91 |
| Run 3 | hybrid | 41.7% | 33.3% (2/6) | 1.33 | 8.3% | 33.3% | 8.91 |

#### Comparison (9 pairs)

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| Run 2 | semantic | 44.4% | 0.0% (0/9) | 1.22 | 21.3% | 35.2% | 9.80 |
| Run 2 | hybrid | 50.0% | 0.0% (0/9) | 1.44 | 21.3% | 40.7% | 9.80 |
| Run 3 | semantic | 50.0% | 0.0% (0/9) | 1.22 | 17.6% | 27.8% | 14.02 |
| Run 3 | hybrid | 50.0% | 0.0% (0/9) | 1.33 | 17.6% | 33.3% | 14.02 |

#### Follow-up (3 pairs)

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| Run 2 | semantic | 0.0% | 0.0% (0/3) | 0.67 | 0.0% | 0.0% | 12.47 |
| Run 2 | hybrid | 33.3% | 0.0% (0/3) | 1.00 | 8.3% | 33.3% | 12.47 |
| Run 3 | semantic | 33.3% | 33.3% (1/3) | 1.33 | 8.3% | 33.3% | 24.51 |
| Run 3 | hybrid | 33.3% | 33.3% (1/3) | 1.00 | 8.3% | 33.3% | 24.51 |

#### Gita (16 pairs)

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| Run 2 | semantic | 50.0% | 18.8% (3/16) | 1.44 | 18.2% | 38.5% | 8.37 |
| Run 2 | hybrid | 56.2% | 25.0% (4/16) | 1.56 | 18.2% | 41.7% | 8.37 |
| Run 3 | semantic | 50.0% | 18.8% (3/16) | 1.44 | 17.7% | 37.5% | 11.52 |
| Run 3 | hybrid | 50.0% | 25.0% (4/16) | 1.44 | 17.7% | 40.6% | 11.52 |

#### Quran (15 pairs)

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| Run 2 | semantic | 36.7% | 13.3% (2/15) | 1.07 | 16.1% | 34.4% | 9.09 |
| Run 2 | hybrid | 46.7% | 13.3% (2/15) | 1.27 | 19.4% | 51.1% | 9.09 |
| Run 3 | semantic | 30.0% | 0.0% (0/15) | 1.13 | 12.2% | 26.7% | 12.40 |
| Run 3 | hybrid | 40.0% | 6.7% (1/15) | 1.27 | 15.6% | 43.3% | 12.40 |

#### Bible (16 pairs)

| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| Run 2 | semantic | 50.0% | 18.8% (3/16) | 1.25 | 18.2% | 35.4% | 8.50 |
| Run 2 | hybrid | 50.0% | 18.8% (3/16) | 1.44 | 18.2% | 41.7% | 8.50 |
| Run 3 | semantic | 56.2% | 25.0% (4/16) | 1.38 | 17.7% | 37.5% | 11.38 |
| Run 3 | hybrid | 56.2% | 25.0% (4/16) | 1.38 | 16.1% | 37.5% | 11.38 |

## Evidence coverage

| Run | Method | Candidate recall | Mean context F1 |
|---|---|---:|---:|
| Run 2 | semantic | 41.4% | 20.3% |
| Run 2 | hybrid | 52.0% | 24.6% |
| Run 3 | semantic | 42.4% | 20.1% |
| Run 3 | hybrid | 51.0% | 23.2% |

## Query planning

- Planned turns 13. Fallbacks 5.
- Median planning time 1.38s.
- Scope mismatches on shared items v2_g_first_address_in_prayer.

## Routing changes

- v2_b_walking_trees moved from direct to paired retrieval. The paired comparison excludes this case.

## Changes in Hybrid correctness

- v2_b_branch (0 → 1). Identifies fruitlessness apart from Jesus, but replaces his main vine-and-branches explanation with the warning about burning.
- v2_b_jacob_dream (1 → 2). Identifies the promises of land, descendants, blessing, presence and return, with protection implicit in continued presence.
- v2_g_kinds_devotees (1 → 0). Substitutes the three qualities of faith for Krishna's four kinds of devotees and omits his description of the wise devotee.
- v2_q_orphan (2 → 1). Finds the intended passage and the protection link but calls the orphan the speaker and omits the related beggar instruction.
- v2_q_speech_discord (1 → 0). Substitutes Arjuna's apology and an unrelated conflict passage for guidance on choosing words.
