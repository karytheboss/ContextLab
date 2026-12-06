# PROJECT_STATE

Last updated: 2026-12-06 (R10 path fix). Phase 0 + Milestone 1 are on `main` @ `ee1772b` (squash of `test/baseline-reproducibility`; trees identical [verified: `git diff`]). R10 work is on `fix/artifact-path-resolution` (pushed, PR open).

Legend: **[V-code]** read from source; **[V-artifact]** computed from committed artifact files; **[V-run]** produced by actually running code (none so far); **[U]** unverified assumption.

## 1. Status summary
- Phase 0 audit complete; documentation set created and pushed (`3465a0c`). No application code has been modified.
- **Milestone 1 (reproducible baseline) done on CPU:** a clean Python 3.11.18 venv installs `requirements.txt` unchanged, all modules import, and 42 pytest tests pass (§6). These are the first **[V-run]** facts.
- Still not run: phases 1–5, model downloads, GPU, FAISS regeneration, the API with real artifacts, the UI build.
- Implementation of the research direction has not started.

## 2. What exists

### Python package `adaptive_rag/` (~570 lines)
| Component | Fact | Tag |
|---|---|---|
| Phase 1 | First `limit` (default 500) rows of HotpotQA **train** split (distractor config); sentence-level chunks, globally de-duplicated by case-folded text; MiniLM-L6 embeddings; `faiss.IndexFlatIP`; top-15 per query | V-code |
| Phase 2 | 6 features: similarity, bm25 (over the 15 candidates only), length, overlap, rank, redundancy (max cosine to other candidates). Label = supporting fact OR answer string is a substring of chunk | V-code |
| Phase 3 | XGBClassifier (160 trees, depth 3); query-level 70/15/15 split via sorted IDs, `random_state=42`; validation used as `eval_set`, no early stopping, no threshold tuning | V-code |
| Phase 4 | `adaptive_select`: sort by utility, cut at largest adjacent gap, add buffer 5, cap at candidate count | V-code |
| Phase 5 | Phi-3-mini-4k-instruct fp16, greedy, `max_new_tokens=48`; conditions fixed_top_3 / fixed_top_8 / adaptive; EM, F1, context tokens, latency; writes `generation_results.json`, `comparison.csv` | V-code |
| Service/API | `/query`, `/compare`, `/evaluate-five`, `/health`; serves `demo-ui/dist/client` if built | V-code |

### Artifacts (`artifacts/`)
| Fact | Tag |
|---|---|
| 500 examples, 20,090 unique chunks, 500 candidate rows × 15 = 7,500 labeled rows | V-artifact |
| Split sizes: train 350 / validation 75 / test 75 query IDs; train∩test is empty | V-artifact |
| 1,235 positive labels of 7,500 (16.5%). **393 of those positives (31.8%) are positive only through answer-string matching**, not supporting-fact membership | V-artifact |
| Yes/no questions: 27 of 500; for them 93 of 405 candidate rows are labeled positive (substring match of "yes"/"no" is very permissive) | V-artifact |
| Adaptive selection on the 75 test queries: mean 6.47 chunks, min 6, max 9 | V-artifact |
| Validation AUC 0.834; positive-class precision 0.59, recall 0.38 (support 155 positives of 1,125 rows) | V-artifact (`utility_metrics.json`) |
| Pilot: 1 query, EM 0 / F1 0 for all conditions, tokens 129 / 319 / 298, CPU latency 28.8 / 60.9 / 46.6 s | V-artifact |
| `hotpot.faiss` is **absent** | V-artifact |
| Full 75-query generation outputs (`generation_results.json`, `comparison.csv`) are **absent** | V-artifact |

### Frontend `demo-ui/`
- Vite 6 + React 19; calls `/compare` and `/evaluate-five` on same origin [V-code].
- `src/App.jsx` hardcodes the "75-question" table: F1 0.143 / 0.169 / 0.161; tokens 127 / 335 / 299; EM 0.0133 / 0.0267 / 0.0133 [V-code]. **Source outputs for these numbers are not in the repo; the numbers are reported but unreproduced.**
- Arithmetic note: with n=75, EM 0.0133 = 1 correct answer and 0.0267 = 2 correct answers. EM differences between conditions are a single question [V-code, derived].

### Colab
- Notebook uploads `adaptive_rag_demo_colab_bundle.zip`, installs requirements, runs phase 5 on all test queries, exports five examples, saves to Drive, starts uvicorn [V-code]. Cell outputs are empty.

## 3. Known issues
Details and fixes are in `docs/REPRODUCIBILITY_ROADMAP.md`. Verified = confirmed by reading code/artifacts; none confirmed by running.

| # | Issue | Tag |
|---|---|---|
| R1 | `hotpot.faiss` missing → API, `/health`, live demo cannot work until phase 1 is rerun | V-artifact |
| R2 | No full 75-query evaluation outputs; UI numbers unsupported | V-artifact |
| R3 | Weak-label leakage / noise: answer-substring labels (see 31.8% above) | V-code, V-artifact |
| R4 | Baselines are not token-matched (≈127 / 335 / 299 tokens as reported); adaptive context is ordered by utility, fixed by retrieval rank | V-code; token values from unreproduced UI constants |
| R5 | Feature extraction duplicated in `pipeline.phase2`, `service.answer_query`, `service.compare_query` | V-code |
| R6 | Dataset partition: query-level split verified by artifact **and [V-run] regenerates exactly from `split_queries`** (test `test_committed_splits_match_split_queries`); the chunk corpus is global, so test-query retrieval can surface chunks from train-query documents; no documented policy | V-code, V-artifact |
| R7 | ~~No Python tests~~ → 42 offline tests added in Milestone 1 (pure functions + artifact consistency), 54 after R10. Still missing: feature-extraction golden test (needs R5), service/API tests | V-run |
| R8 | No confidence intervals / significance tests; n=75 | V-code |
| R9 | Experiment configs are CLI defaults and constants in code; no config files, seeds only for the split and XGBoost | V-code |
| R10 | ~~CWD-relative `artifacts/` path~~ → fixed on `fix/artifact-path-resolution` (PR open): `pipeline.ARTIFACTS` resolves from the repo root or `CONTEXTLAB_ARTIFACTS`; `/health` uses it. 12 regression tests run from the repo root and from a temp dir | V-run |
| R11 | `requirements.txt` omits `torch`, `pydantic` (both arrive transitively: torch 2.15.0, pydantic 2.14.4 [V-run]). **Install and imports verified on 3.11.18 [V-run]**. Whether `datasets` 4.8.5 can still load HotpotQA is **[U]** (no download allowed in M1) | V-run / **U** |
| R12 | Phi-3 + `transformers<4.56`, fp16 on CPU, ~137 s/query (README claim) | **U** (README claim, not reproduced) |
| R13 | Validation set is used as XGBoost `eval_set` but never for selection; test set untouched | V-code |
| R14 | Base bundle `adaptive_rag_colab_bundle.zip` absent; packaging script fails without it; README and notebook name different bundles | V-code |
| R15 | Hosting leftovers (`.openai/`, `AGENTS.md`, `design-qa.md`, `allowedHosts: terminal.local`) | V-code |

## 4. Not verified at runtime (all of the following are [U])
- That the install works on Python 3.12 or 3.13 (3.11.18 verified in §6).
- That phase 1 can download/load HotpotQA with the pinned `datasets` range.
- That phase 1 reproduces the committed artifacts byte-for-byte or numerically.
- That the committed `utility_xgb.json` equals what phase 3 would retrain.
- That the API and UI build and talk to each other.
- Any latency or accuracy figure not in a committed JSON/CSV.

## 5. Blockers
See `docs/HANDOFF.md`.

## 6. Milestone 1 results (all [V-run], 2026-12-06, CPU container, no GPU)
- **Environment**: `uv venv --python 3.11` → CPython 3.11.18; `uv pip install -r requirements.txt` (unchanged file) succeeded in ~56 s with no conflicts; `uv` was used instead of `pip` (resolver differs; a pip-based check is still **[U]**). `pytest 9.2.0` added separately from `requirements-dev.txt`. Full freeze: `docs/environment/freeze-py311-2026-12-06.txt` (pytest excluded).
- **Key resolved versions**: numpy 2.4.6, pandas 3.1.2, scikit-learn 1.9.1, xgboost 3.2.0, faiss-cpu 1.16.1, rank-bm25 0.2.2, sentence-transformers 5.7.0, transformers 4.55.4, datasets 4.8.5, accelerate 1.16.0, torch 2.15.0+cu132 (CUDA wheel installed; no GPU present), fastapi 0.165.2, uvicorn 0.55.0, pydantic 2.14.4.
- **Smoke tests** (offline, `HF_HUB_OFFLINE=1`): all 13 runtime packages import; `adaptive_rag.{pipeline,cli,service,api}` import; `python -m adaptive_rag --help` works; `GET /health` via TestClient returns 200 with `retrieval_artifacts_ready: false, ui_ready: false` (as expected: no FAISS index, no UI build); committed `utility_xgb.json` loads (6 features) and `predict_proba` runs.
- **Warning seen**: Starlette deprecation notice about `httpx` in `TestClient` (harmless; test client only).
- **Tests**: `tests/` → `42 passed in ~1.5 s`, no network, no model downloads. Unit tests cover `normalize_answer`, `answer_scores`, `adaptive_select`, `split_queries`, `make_chunks`. Artifact tests confirm: 500 examples, 20,090 chunks, 500×15 candidates, 7,500 labeled rows, 1,235 positives (842 supporting-fact, 393 answer-match-only), split 350/75/75, disjoint, covering all 500 ids and identical to `split_queries` output; adaptive selection covers exactly the 75 test ids with sizes 6–9, mean 6.467; `utility_metrics.json` supports (155 / 970) match the validation split; every label matches the v0 rule.
- **New v0 quirk found**: `normalize_answer` removes articles before punctuation, so "U.S.A." normalizes to "u s" (the `a` is dropped). Not changed; pinned by a test. It affects EM/F1 for such answers.
- **Not covered by tests** (by design): feature extraction (R5 golden test needs retrieval vectors → needs FAISS/model), `phase1–5`, `service.py`, API endpoints beyond `/health`.
