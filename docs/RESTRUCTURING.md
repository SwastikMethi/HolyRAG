# Restructuring checklist

## Recovery

The local backup is in `data/backups/pre_restructure_20261216_074754/`. See its RESTORE.md. Verify checksums.sha256, extract source.zip into a separate empty directory and compare every file to manifest.json. All 111 files passed a temporary extraction and SHA-256 verification. The archive includes uncommitted experiments. Credentials, databases, raw data, local results, dependencies and model weights remain separate.

## Stages

- [x] 1. Verify archive and temporary extraction
- [x] 2. Document findings
- [x] 3. Map service boundaries
- [x] 4. Centralize configuration
- [x] 5. Implement shared services
- [x] 6. Split ingestion
- [x] 7. Split retrieval
- [x] 8. Separate generation
- [x] 9. Connect chat, terminal and API
- [x] 10. Consolidate evaluations
- [x] 11. Reorganize tests
- [x] 12. Retire experiments and dependencies
- [x] 13. Verify parity and application
- [x] 14. Publish migration notes

## Migration

| Previous command or location | Current equivalent |
|---|---|
| `python -m backend.services.ingestion` | `python -m backend.services.ingestion.data_ingestion_service` |
| `python -m backend.evaluate` | `python -m evals.evaluate` |
| `python -m backend.evals.validate` | `python -m evals.validate` |
| `backend/evals/` | `evals/fixtures/` and [evaluation guide](../evals/README.md) |
| `backend/test_*.py` | `python -m unittest discover -s tests` |
| Model-specific reporting scripts | `python -m evals.report` with local result files |

The [service map](ARCHITECTURE.md) describes the new backend. Runtime settings live in `backend/config.py`. Preserve private credentials in `backend/.env`. Remove any retired model or planned query overrides before restarting the API. No index migration is required.

The former comparison and iteration commands, Neo4j and server adapters, expansion and planner experiments, Compose definition and related tests are available in the pre-cleanup source archive. The active tree keeps shared scoring, paired ranking, retry, grading and reporting features. Existing completed reports remain readable. Old CLI checkpoints store absolute paths and source hashes. Resume incompatible work from the snapshot or start a fresh file.


## Verification

- All 60 tests passed. Both fixtures and the 55 historical files under numbered run directories retained their SHA-256 hashes. The validator checked all 250 cases and 596 distinct annotated verses.
- Compared 4,667 reconstructed chunk IDs and full payloads against the existing embedded Qdrant collection. The index still contains 701 Gita, 6,236 Quran and 31,098 Bible verses. Gita 1:7 and 16:6 retain their restored translations. The gaps remain at Luke 17:36 and Acts 8:37, 15:34 and 24:7.
- Replayed and resumed the 50 frozen development questions using saved Snowflake query vectors, the existing collection and MiniLM on CUDA. All seven exact lookups passed. Rankings and selected passages matched Run 5 variant A on both branches. The 33 comparable cases reproduced the following context scores.

| Method | Verse precision | Evidence recall | Mean F1 |
|---|---:|---:|---:|
| Semantic | 3.0% | 36.9% | 4.7% |
| Hybrid | 3.9% | 47.5% | 6.4% |

The replay made zero generation calls. It checks ranking parity with fixed inputs. It does not measure live embedding latency or answer quality.

The React production build passed. An isolated FastAPI browser check with test doubles for models and storage verified both chat answers, citations, timings, rank details and the saved 31-case Benchmark view. The API also loaded historical results. No live answer benchmark or held-out run was performed.

The source and archive scans found no matching private credentials. The local archive remains ignored by Git. The [next proposal](../evals/OPTIMIZATION_PLAN.md) awaits review before any data or retrieval changes.
