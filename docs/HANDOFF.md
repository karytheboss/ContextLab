# HANDOFF

Last updated: 2026-12-06 · Branch: `fix/artifact-path-resolution` (from `main` @ `ee1772b`), pushed; PR into `main` open for owner review.

## Verified repository state
- `origin/main` @ `ee1772b` ("ContextLab: Phase 0 audit and reproducible baseline") is a squash of `test/baseline-reproducibility` (`c5dd18e`); `git diff origin/test/baseline-reproducibility origin/main` is empty [verified]. Phase 0 docs and Milestone 1 are therefore on `main`.
- `origin/setup/phase-0-audit` (`3465a0c`) and `origin/test/baseline-reproducibility` (`c5dd18e`) are unchanged and now redundant; not deleted.
- `fix/artifact-path-resolution` was created from a clean `main`. R10 is commit `ee78d7c` (plus this docs sync), pushed to `origin/fix/artifact-path-resolution`, with a PR into `main`. Not merged.

## What this branch does (R10, D-012)
- Root cause: `pipeline.ARTIFACTS = Path("artifacts")` and a separate `Path("artifacts")` in `api.health()` resolved against the process CWD. From any other directory, phases 1–5 and the service would read/write `<cwd>/artifacts`, and `/health` checked the wrong place.
- Fix: `pipeline.PROJECT_ROOT` (from `__file__`) and `pipeline.resolve_artifacts_dir()`; `ARTIFACTS` = `$CONTEXTLAB_ARTIFACTS` (relative values taken from `PROJECT_ROOT`) or `PROJECT_ROOT/artifacts`. `api.health()` now uses `pipeline.ARTIFACTS`. `service.py` already used `pipeline.ARTIFACTS` and is unchanged.
- Files: `adaptive_rag/pipeline.py`, `adaptive_rag/api.py`, new `tests/test_path_resolution.py` (12 tests); doc fixes in `CLAUDE.md`, `docs/{ARCHITECTURE,PROJECT_STATE,REPRODUCIBILITY_ROADMAP,DECISIONS,HANDOFF}.md`.
- No change to labels, features, model, retrieval, evaluation, dependencies, or artifacts.

## Test results [V-run, 2026-12-06, Python 3.11.18, CPU, `HF_HUB_OFFLINE=1`]
- From repo root: `python -m pytest -q` → **54 passed** (42 existing + 12 new), 1 warning (Starlette `httpx` deprecation in TestClient, harmless).
- From `/tmp`: `python -m pytest -q <repo>/tests` → **54 passed**.
- Regression check: with only `adaptive_rag/` reverted to `main`, the new tests fail (8+ failures), so they detect the bug.

## Reproduce
```bash
uv venv --python 3.11 .venv && source .venv/bin/activate
uv pip install -r requirements.txt -r requirements-dev.txt
HF_HUB_OFFLINE=1 python -m pytest -q          # expect: 54 passed
```

## Awaiting
Owner review and merge of the R10 PR into `main` (squash-merge per COLLABORATION §4).

## Exact next task (needs approval)
**Milestone 2 — Regenerate baseline retrieval artifacts (R1 + R6 audit)**, on a new branch from `main` after this one merges:
1. Approve downloads (HotpotQA, MiniLM ≈ 90 MB).
2. Run phase 1 on CPU with `CONTEXTLAB_ARTIFACTS` pointed at a **separate** directory (e.g. `runs/exp-003`); never overwrite `artifacts/`. Note: phase 1 writes every Phase-1 file there, and phases 2–4 would then read from that directory.
3. Compare `chunks.json`, `examples.json`, `candidates.json` with the committed ones; check `ntotal == 20090`; record as EXP-003.
4. R6 audit script: cross-query chunk sharing and split overlap.
Not in scope: label changes (R3), feature refactor (R5), GPU.

## Remaining risks / known gaps
- The package is not installable (no `pyproject.toml`); running from another CWD still needs `PYTHONPATH=<repo>` for `import adaptive_rag`.
- `notebooks/phase5_google_colab.ipynb` cells use their own `Path('artifacts')`; fine in Colab (CWD = bundle root) but still CWD-relative. Not changed.
- `load_examples` looks for the HF cache under `~/.cache/huggingface/...` and ignores `HF_HOME`/`HF_DATASETS_CACHE` (pre-existing, not CWD-related).
- `ARTIFACTS` is resolved at import; changing the env var later needs `pipeline.ARTIFACTS` set directly (service caches the retrieval stack).
- Not run: phases 1–5, FAISS rebuild, API with real artifacts, UI build.

## Things a newcomer would get wrong
- The README's "75-question results" still have no committed source outputs.
- `hotpot.faiss` is missing; `/health` reports `retrieval_artifacts_ready: false` [V-run].
- 393 of 1,235 positive labels are answer-string matches, pinned by a test: if you change labels, update that test deliberately.
- `normalize_answer` drops the "a" in "U.S.A." (articles stripped before punctuation); pinned by a test.
- torch installs as a CUDA wheel (2.15.0+cu132) even on CPU-only machines (large download).

## Running jobs / external state
None. Test venv was in `/tmp` (outside the repo), disposable.
