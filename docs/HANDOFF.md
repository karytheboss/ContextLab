# HANDOFF

Last updated: 2026-12-06 · Branch: `test/baseline-reproducibility` (from `setup/phase-0-audit` @ `3465a0c`).
**Git state:** Milestone 1 was committed and pushed as `bb85588d1c1270f8ef6a075038d4c9efaba6923f` ("test: establish reproducible CPU baseline and 42 tests") on `origin/test/baseline-reproducibility`; the remote SHA was verified via the GitHub API. A later docs-sync commit on the same branch follows it (see `git log`). No PR is open and nothing has been merged. `origin/main` is still at `d0d5d23` (code import only, no docs); `origin/setup/phase-0-audit` is at `3465a0c`.

## State at handoff
- `test/baseline-reproducibility` contains Phase 0 docs + Milestone 1. `main` is the integration branch (D-011) but does not yet contain either; it gets them via PR once the owner asks (D-010 records why Milestone 1 was based on the audit branch).
- Milestone 1 done and documented: clean Python 3.11.18 venv, unchanged `requirements.txt` installs, imports/smoke tests pass, **42 pytest tests pass** (unit tests for `normalize_answer`, `answer_scores`, `adaptive_select`, `split_queries`, `make_chunks`; artifact consistency tests). Details: `PROJECT_STATE.md` §6, `EXPERIMENT_REGISTRY.md` EXP-007.
- Files added/changed by Milestone 1 (now committed): `tests/` (3 files), `requirements-dev.txt`, `docs/environment/freeze-py311-2026-12-06.txt`, edits to `docs/{PROJECT_STATE,EXPERIMENT_REGISTRY,DECISIONS,HANDOFF}.md`. No application source, `requirements.txt`, or artifact was modified (`git diff` on tracked files is empty apart from the docs above).
- No model downloads, FAISS regeneration, phases 1–5, GPU or UI build happened.

## Reproduce Milestone 1 (any developer, ~2 min, CPU)
```bash
uv venv --python 3.11 .venv && source .venv/bin/activate   # or: python3.11 -m venv .venv
uv pip install -r requirements.txt -r requirements-dev.txt  # or pip install -r ...
HF_HUB_OFFLINE=1 python -m pytest -q                        # expect: 42 passed
```
(`.venv` is gitignored. Only `uv` was tested; `pip` is **[U]**.)

## Awaiting
Owner review of the Milestone 1 report. **No PR will be opened until the owner says so.**

## Exact next task (after review; needs approval)
Recommended **Milestone 2 — "Regenerate the baseline retrieval artifacts" (R10 → R1 → R6 audit)**:
1. Branch `fix/artifacts-path` or `exp/regenerate-baseline` from `main` once Milestone 1 is merged, or from `test/baseline-reproducibility` if the owner prefers to proceed before merging.
2. R10: make the artifacts directory independent of CWD (env var `CONTEXTLAB_ARTIFACTS`, default unchanged) — small, behaviour-preserving change; add a test.
3. Approve and run phase 1 on CPU (downloads HotpotQA and MiniLM; embeds 20,090 chunks) into a **separate output directory** (do not overwrite `artifacts/`); compare `chunks.json`, `examples.json`, `candidates.json` to the committed ones and rebuild `hotpot.faiss` (not committed). Record as EXP-003. This also resolves the open [U] on whether `datasets` 4.8.5 can load HotpotQA.
4. R6 audit script: cross-query chunk sharing and split overlap.
Not in scope: label changes (R3), feature refactor (R5), GPU.

## Blockers / decisions needed
1. Owner approval to open a PR from `test/baseline-reproducibility` into `main` (it carries both Phase 0 and Milestone 1; `setup/phase-0-audit` is then redundant). Nothing is merged yet.
2. Approval for network downloads (HotpotQA, MiniLM ≈ 90 MB) for Milestone 2.
3. Original 75-question outputs from Drive (R2). Python version policy: 3.11 works; 3.12/3.13 untested (D-008).
4. Developer roles and access (COLLABORATION §9).

## Things a newcomer would get wrong
- The README's "75-question results" still have no committed source outputs.
- `artifacts/` paths are CWD-relative (R10); run from the repo root.
- `hotpot.faiss` is missing; `/health` reports `retrieval_artifacts_ready: false` [V-run].
- 393 of 1,235 positive labels are answer-string matches, pinned by a test: if you change labels, update that test deliberately.
- `normalize_answer` drops the "a" in "U.S.A." (articles stripped before punctuation); pinned by a test.
- torch installs as a CUDA wheel (2.15.0+cu132) even on CPU-only machines (large download).

## Running jobs / external state
None. Scratch venv lives in the session scratchpad (not in the repo) and is disposable.
