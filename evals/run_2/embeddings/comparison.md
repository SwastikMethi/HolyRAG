# Development retrieval comparison

Selected encoder: snowflake

| Encoder | Method | Before P@5 | Before R@5 | P@5 | R@5 | Context P | Context R | Mean F1 across methods | Median retrieval |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| snowflake | semantic | 8.8% | 38.5% | 12.1% | 45.8% | 16.9% | 41.1% | 23.7% | 1.23s |
| snowflake | hybrid | 11.2% | 43.2% | 13.3% | 53.6% | 18.5% | 49.0% | 23.7% | 1.23s |
| qwen3 | semantic | 10.7% | 42.2% | 10.1% | 39.1% | 13.0% | 34.9% | 21.7% | 1.49s |
| qwen3 | hybrid | 13.2% | 51.6% | 13.9% | 54.7% | 18.2% | 48.4% | 21.7% | 1.49s |
| bge_m3 | semantic | 9.2% | 37.5% | 10.4% | 40.6% | 15.1% | 40.6% | 22.6% | 1.35s |
| bge_m3 | hybrid | 10.0% | 37.0% | 12.6% | 50.0% | 17.4% | 48.4% | 22.6% | 1.35s |

### Index and timing checks

| Encoder | Chunks | Index size (MiB) | Build time | Median query embedding | Exact checks | Route mismatches |
|---|---:|---:|---:|---:|---:|---:|
| snowflake | 4667 | 57.9 | pre-existing | 0.164s | 7/7 | 2 |
| qwen3 | 4667 | 58.0 | 323.7s | 0.427s | 7/7 | 2 |
| bge_m3 | 4667 | 58.0 | 183.2s | 0.234s | 7/7 | 2 |

F1 averages both methods across 32 common pairs. Precision and recall use annotated evidence. Exact lookups, interpretations and negative checks are separate. Follow-ups use frozen local rewrites. Per-case reports retain the full ranked context.
