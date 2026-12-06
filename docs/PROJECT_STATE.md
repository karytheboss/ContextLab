# PROJECT_STATE

Last updated: 2026-12-06 (Phase 0). Branch: `setup/phase-0-audit`.

Legend: **[V-code]** read from source; **[V-artifact]** computed from committed artifact files; **[V-run]** produced by actually running code (none so far); **[U]** unverified assumption.

## 1. Status summary
- Phase 0 audit complete; documentation set created. No application code was modified.
- No code has been executed in this environment. There are **no [V-run] facts**.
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
| R6 | Dataset partition: only query-level split verified by artifact; the chunk corpus is global, so test-query retrieval can surface chunks from train-query documents; no documented policy | V-code, V-artifact |
| R7 | No Python tests | V-artifact (none in tree) |
| R8 | No confidence intervals / significance tests; n=75 | V-code |
| R9 | Experiment configs are CLI defaults and constants in code; no config files, seeds only for the split and XGBoost | V-code |
| R10 | CWD-relative `artifacts/` path | V-code |
| R11 | `requirements.txt` omits `torch`, `pydantic` (transitive; `datasets` loading of HotpotQA on `datasets>=3,<5`) | V-code / **U** for whether loading works |
| R12 | Phi-3 + `transformers<4.56`, fp16 on CPU, ~137 s/query (README claim) | **U** (README claim, not reproduced) |
| R13 | Validation set is used as XGBoost `eval_set` but never for selection; test set untouched | V-code |
| R14 | Base bundle `adaptive_rag_colab_bundle.zip` absent; packaging script fails without it; README and notebook name different bundles | V-code |
| R15 | Hosting leftovers (`.openai/`, `AGENTS.md`, `design-qa.md`, `allowedHosts: terminal.local`) | V-code |

## 4. Not verified at runtime (all of the following are [U])
- That `pip install -r requirements.txt` succeeds on Python 3.11/3.12 (README target) or this container's Python 3.13.
- That phase 1 can download/load HotpotQA with the pinned `datasets` range.
- That phase 1 reproduces the committed artifacts byte-for-byte or numerically.
- That the committed `utility_xgb.json` equals what phase 3 would retrain.
- That the API and UI build and talk to each other.
- Any latency or accuracy figure not in a committed JSON/CSV.

## 5. Blockers
See `docs/HANDOFF.md`.
