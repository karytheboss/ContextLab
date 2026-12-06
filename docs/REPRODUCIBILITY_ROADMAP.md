# REPRODUCIBILITY_ROADMAP

Prioritized plan. **Nothing here is implemented or authorized yet.** Each item needs approval before code changes. Evidence tags as in PROJECT_STATE. Execution order is P0 → P3; cheap CPU work first.

| Prio | Item | Why first |
|---|---|---|
| P0 | R11 environment smoke test, R10 path fix, R7 tests scaffold | everything else depends on running code |
| P0 | R1 FAISS regeneration, R6 partition verification | restores the baseline |
| P1 | R3 label leakage, R5 feature extraction, R4 token matching | correctness of comparisons |
| P1 | R9 configs | needed to record experiments |
| P2 | R2 full evaluation, R8 statistics | needs GPU + P1 done |

---
## R1 — Missing FAISS index
- **Evidence**: `artifacts/hotpot.faiss` absent; required by `service.load_retrieval_stack` and `/health`.
- **Correction**: regenerate with phase 1 (same 500 examples, same model); do not commit the file (D-007). Add a script/Make target and registry entry EXP-003. Optionally add a deterministic rebuild-from-`chunks.json` mode so no dataset download is needed.
- **Files**: `adaptive_rag/pipeline.py` (new function or flag only, no behaviour change), `docs/EXPERIMENT_REGISTRY.md`.
- **Validation**: rebuild; compare `chunks.json`, `examples.json`, `candidates.json` to committed versions; check `ntotal == 20090`.
- **Acceptance**: ntotal = 20,090; candidate top-15 IDs match committed `candidates.json` for ≥99% of queries (tolerance for float ties documented), or differences explained; `/health` reports `retrieval_artifacts_ready: true`.

## R2 — Missing complete evaluation outputs
- **Evidence**: no `generation_results.json`/`comparison.csv`; UI constants unsupported.
- **Correction**: first try to recover the original outputs from the owner's Drive and commit them as `artifacts/v0_reported/`. Otherwise rerun phase 5 on GPU (needs approval). Then replace UI hardcoded values with values loaded from the committed output, or label them "reported, unreproduced".
- **Files**: `artifacts/` (additions only), `demo-ui/src/App.jsx` (later), registry EXP-002/006.
- **Validation**: recompute the summary table from per-query records; compare to UI constants.
- **Acceptance**: per-query records for all 75 test queries × 3 conditions exist; aggregated EM/F1/tokens match UI within rounding, or the UI is corrected.

## R3 — Weak-label leakage
- **Evidence**: label = supporting fact OR answer substring (`pipeline.phase2`); 393/1,235 positives (31.8%) are answer-only; yes/no answers ("yes"/"no") match arbitrary text (93/405 rows for yes/no questions are positive).
- **Correction**: add label variants: (a) supporting-fact only; (b) supporting-fact OR answer-match only for non-yes/no answers with word-boundary matching. Keep v0 label as a reference. Features do not use labels directly [V-code], so "leakage" means label noise and answer-text bias, not train/test contamination; confirm this claim in the test.
- **Files**: `adaptive_rag/pipeline.py` (new label function; v0 path unchanged), tests.
- **Validation**: label-audit script reporting counts per variant; retrain XGB per variant; report AUC and supporting-fact recall.
- **Acceptance**: documented label definition with counts; a registry entry comparing variants on the validation split; test split untouched.

## R4 — Non-token-matched baselines
- **Evidence**: reported tokens 127 / 335 / 299 (unreproduced); adaptive ordered by utility, fixed by rank; adaptive never < 6 chunks [artifact].
- **Correction**: evaluate at matched token budgets: (i) fixed-k variants chosen so mean tokens equal adaptive's; (ii) greedy-by-rank truncation to the per-query adaptive token count; fix ordering policy across conditions (report both orderings). Report quality-vs-tokens curve.
- **Files**: new evaluation module (do not edit `phase5`), config.
- **Validation**: unit test that each condition's mean tokens are within ±2% of target.
- **Acceptance**: curve with ≥5 budgets; paired comparisons at equal tokens with CIs.

## R5 — Duplicated feature extraction
- **Evidence**: `pipeline.phase2`, `service.answer_query`, `service.compare_query` each compute the six features.
- **Correction**: extract one pure function `compute_features(question, candidates, similarities, vectors)`; make the three callers use it only after an equivalence test proves identical outputs on committed artifacts (this is the one allowed refactor, post-approval).
- **Files**: `adaptive_rag/pipeline.py`, `adaptive_rag/service.py`, `tests/`.
- **Validation**: golden test: recompute features for all 500 queries; match `labeled_features.json` (rtol 1e-5).
- **Acceptance**: golden test passes before and after the refactor; one implementation remains.

## R6 — Dataset partition verification
- **Evidence**: query-level split by sorted ID, seed 42; disjoint [V-artifact]. The chunk corpus and FAISS index are global across all 500 questions, so test queries can retrieve chunks that came from train queries' documents; unaudited. Phase 1 uses `train` split rows [V-code]; HotpotQA validation unused.
- **Correction**: document intended policy; measure cross-query chunk sharing; check duplicated questions/paragraph overlap between splits; decide whether to index per-split corpora (D-record). Consider a clean held-out evaluation from HotpotQA validation.
- **Files**: new audit script, `docs/DECISIONS.md`.
- **Validation**: report overlap counts; confirm split regeneration from `split_queries` equals `splits.json`.
- **Acceptance**: written policy; overlap numbers recorded; decision logged.

## R7 — Missing Python tests
- **Evidence**: no Python tests in tree.
- **Correction**: add `tests/` with pytest: `normalize_answer`/`answer_scores`, `adaptive_select` (edge cases: 0/1/2 items, ties, cap), `split_queries` determinism, `make_chunks` dedup, feature golden test (R5), artifact-schema checks. Use tiny fixtures; no network/model downloads. `pytest` is a new dev dependency → DECISIONS entry (dev-only requirements file, not `requirements.txt`).
- **Files**: `tests/`, `requirements-dev.txt` (new), CI config (optional).
- **Validation**: `pytest -q` passes locally and in CI.
- **Acceptance**: ≥ the listed cases, runtime < 60 s, no network.

## R8 — Statistical validation
- **Evidence**: n=75, no CIs; EM differences are 1 question (0.0133 vs 0.0267).
- **Correction**: paired bootstrap (query-level, ≥10k resamples) for ΔF1, ΔEM; McNemar for EM; report effect sizes; pre-register comparisons in the registry; plan for more queries (power analysis).
- **Files**: new `evaluation/stats` module, registry.
- **Validation**: test on synthetic data with known effect.
- **Acceptance**: every comparison in docs/papers carries CI and n; no "better" claims where CI includes 0.

## R9 — Reproducible experiment configurations
- **Evidence**: parameters are CLI defaults or inline constants (buffer 5, top-15, XGB params, `max_new_tokens=48`, models).
- **Correction**: YAML/JSON config per run (dataset slice, models + revisions, XGB params, selector params, seeds, paths); runner writes `runs/<id>/manifest.json` with git SHA and package versions (D-005). Pin model revisions.
- **Files**: new `configs/`, new runner module; v0 CLI preserved.
- **Validation**: run twice, diff manifests/outputs.
- **Acceptance**: a registry entry can be reproduced from its manifest alone.

## R10 — CWD-relative artifacts path (also found in audit)
- **Correction**: resolve from repo root or `CONTEXTLAB_ARTIFACTS` env var, default unchanged. **Files**: `pipeline.py`, `api.py`. **Acceptance**: commands work from any directory.
- **Status (2026-12-06)**: implemented on `fix/artifact-path-resolution` (uncommitted); `tests/test_path_resolution.py`. See D-012.

## R11 — Environment smoke test
- **Evidence**: `torch` and `pydantic` implicit; Python 3.13.18 in this container vs README 3.11/3.12; HotpotQA loading under `datasets>=3,<5` unverified [U].
- **Correction**: in a throwaway venv (needs approval to install), install requirements and run import checks plus `load_examples(5)`; record results in registry. **Acceptance**: documented working Python version and install recipe.

## Order of work (suggested PRs)
1. Docs only (this phase).
2. R11 + R10 + R7 scaffold (tests for pure functions).
3. R1 + R6 audit scripts.
4. R3 label audit; R5 golden test then refactor.
5. R9 configs; R4 harness; R8 stats.
6. R2 GPU rerun.
