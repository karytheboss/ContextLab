# ARCHITECTURE

Describes the repository as it is on `setup/phase-0-audit`. Source of truth is the code; claims are from reading it (not running it) unless stated.

## 1. Data flow
```
HotpotQA (train, distractor)  --load_examples(limit=500)-->  examples.json
examples -> make_chunks (sentence-level, global dedup) ----->  chunks.json
chunks -> MiniLM-L6 (normalized) -> faiss.IndexFlatIP ------>  hotpot.faiss  (NOT committed)
questions -> top-15 search; per-candidate redundancy -------->  candidates.json
phase2: 6 features + weak label ------------------------------>  labeled_features.json
phase3: XGBoost, query-level 70/15/15 ------------------------>  utility_xgb.json, splits.json, utility_metrics.json
phase4: utility -> largest-gap cutoff + buffer 5 (test only) -->  adaptive_selection.json
phase5: Phi-3 generation x 3 conditions (test only) ----------->  generation_results.json, comparison.csv (absent)
```

## 2. Modules
**`adaptive_rag/pipeline.py`** — all offline phases. Constants: `PROJECT_ROOT` (repo root, from `__file__`), `ARTIFACTS = resolve_artifacts_dir()` (`$CONTEXTLAB_ARTIFACTS`, relative values taken from `PROJECT_ROOT`; default `PROJECT_ROOT/artifacts`; resolved once at import; R10), `MODEL_NAME`, `FEATURES = [similarity, bm25, length, overlap, rank, redundancy]`. Functions: `load_examples`, `make_chunks`, `phase1..phase5`, `split_queries`, `adaptive_select`, `normalize_answer`, `answer_scores`, `read_json`.

**`adaptive_rag/service.py`** — online path. `load_retrieval_stack` (cached: encoder, FAISS index, chunks, XGB model; raises `FileNotFoundError` if `hotpot.faiss`/`chunks.json`/`utility_xgb.json` missing), `load_generator` (cached Phi-3), `answer_query` (adaptive only), `compare_query` (three strategies, one retrieval pass), `evaluate_five` (first five test queries).

**`adaptive_rag/api.py`** — FastAPI; CORS for localhost :4173/:5173; endpoints `POST /query`, `/compare`, `/evaluate-five`, `GET /health`; mounts `demo-ui/dist/client` if it exists.

**`adaptive_rag/cli.py`, `__main__.py`** — `python -m adaptive_rag {phase1..phase5, api}`.

**`demo-ui/`** — `src/App.jsx` chat-first comparison UI. `worker/index.js` is a static-asset SPA fallback; `demo-ui/scripts/prepare-sites-build.mjs` copies the worker and hosting config into `dist/`. `tests/sites-worker.test.mjs` is the only test in the repo.

**`scripts/package_colab_demo.py`** — builds `adaptive_rag_demo_colab_bundle.zip` from a pre-existing `adaptive_rag_colab_bundle.zip` plus current `adaptive_rag/`, README, requirements and built UI.

## 3. Key algorithms (as implemented)
**Features** (per query × candidate): `similarity` (cosine from FAISS), `bm25` (BM25Okapi fit on only that query's 15 candidates), `length` (whitespace words), `overlap` (|q∩c|/|q| on `\w+` tokens), `rank` (1..15), `redundancy` (max cosine to any other candidate in the 15).

**Label**: 1 if the chunk's `(title, sentence_id)` is a HotpotQA supporting fact, OR `answer.casefold()` is a substring of the chunk text.

**Selection** (`adaptive_select`): rank by predicted utility desc; compute adjacent gaps; `cutoff = argmax(gap)+1`; return top `min(n, cutoff+5)`. Observed on the committed 75 test queries: 6–9 chunks, mean 6.47 [from `adaptive_selection.json`].

**Generation**: chat-template prompt, evidence as bullet list, greedy, 48 new tokens. Note `answer_query` uses a different prompt from `compare_query`/`phase5`.

## 4. Properties relevant to the research plan
- The utility is **pointwise**: each chunk is scored independently of the other selected chunks. Redundancy is a feature but the selected set is not optimized jointly.
- The budget is **implicit and weakly query-adaptive**: always ≥ 6 chunks (cutoff ≥ 1 plus 5).
- Context order differs by condition (retrieval rank for fixed, utility rank for adaptive).
- There is **no sufficiency signal and no calibration step** in the code. `predict_proba` outputs are used raw.

## 5. External dependencies at runtime
HF Hub (HotpotQA, MiniLM, Phi-3), network on first run. GPU for practical phase 5. [U] none of these were exercised in this environment.

## 6. Diagram of environments
Local/CPU (phases 1–4, API smoke) · Colab GPU (phase 5, live demo) · static hosting (UI only, no inference). See `docs/COLLABORATION.md` §7.
