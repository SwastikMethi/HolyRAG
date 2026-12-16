# HolyRAG architecture

One FastAPI process serves React. The terminal and evaluation CLI use the same Python services directly. The API owns one worker for the embedded Qdrant directory. Active browser benchmarks reserve it until completion or a stop between questions. Shut down the API before running a CLI against that directory.

## Ingestion

1. The ingestion package reads the cached editions or downloads the pinned sources, joins translations, applies the two documented restorations and validates verse coordinates.
2. The chunker packs complete verses within each chapter using Snowflake WordPiece. Limits and overlaps are 384/88 for Gita, 448/80 for Quran and 320/56 for Bible. Source URL, book, chapter and first verse determine a stable UUID.
3. The ingestion service compares payloads before embedding changed text. The shared database service manages local cosine collections. Each point stores a 1024-dimensional vector and original text, verse numbers and texts, edition, book, chapter, reference and source links. The index manifest records counts and Bible names.

## One chat turn

The API accepts the question and up to 12 history messages from the current session. The chat service resolves scope and follow-ups. Explicit coordinates go through verse lookup, with ordering, deduplication and gap notices. This bypasses embeddings, BM25 and MiniLM. The terminal uses the Semantic branch for thematic questions.

For React, vector search embeds the query once. Semantic uses its ranked hits directly. Hybrid combines those hits with a lazy in-memory BM25 index using RRF (k = 60). Both searches use original text. Both branches independently rerank 12 candidates and keep four, or rerank six and keep two per requested scripture. Preserve Qdrant, BM25, fused and MiniLM ranks and prompt positions.

The generation package supplies prompt templates, assembles the source passages and validates citation markers. The shared model client invokes Workers AI GLM or explicitly selected local Llama. Generation failures never switch providers. React consumes newline-delimited status, evidence, result and answer or error events.

## Boundaries

- Backend config supplies model defaults and paths. Environment overrides precede defaults. Private keys stay on the backend.
- Shared database, embedding and LLM clients have no dependency on evaluation code.
- The API connects the benchmark service to the worker. Evaluation modules reuse chat and retrieval. Frozen retrieval replays resolved scopes without constructing a chat model.
- Published run directories are historical records. Writable checkpoints and local indexes live under ignored data/. See the [evaluation guide](../evals/README.md).
