# HANDOFF

Last updated: 2026-12-06 · Branch: `setup/phase-0-audit` · Base commit: `d0d5d23` (docs added afterwards, **uncommitted** — no commit/push was authorized).

## State at handoff
- Phase 0 audit done; documentation set written: `CLAUDE.md`, `docs/{PROJECT_STATE,ARCHITECTURE,DECISIONS,RESEARCH_PLAN,EXPERIMENT_REGISTRY,REPRODUCIBILITY_ROADMAP,COLLABORATION,HANDOFF}.md`.
- No application source, dependency, artifact, or config file was modified. No code was run except read-only JSON statistics on committed artifacts.
- Nothing installed. No experiments run. No commit, push or PR.
- The working tree contains only new, untracked doc files. Run `git status` to confirm.

## Awaiting
Owner review of the documentation. **Do not start implementation until the owner approves.**

## Exact next task (after approval)
**Milestone 1 — "Runnable, tested baseline (CPU only)"**, roadmap items R11 → R10 → R7:
1. Create branch `test/baseline-smoke` from the owner-confirmed integration branch (D-006 open).
2. R11: in a throwaway virtualenv (needs explicit approval to install), install `requirements.txt` on Python 3.11 or 3.12; record pass/fail, versions and any failure in `PROJECT_STATE.md` §4 and a registry entry. Do not edit `requirements.txt`; propose changes via DECISIONS.
3. R7: add `tests/` for pure functions only (`normalize_answer`, `answer_scores`, `adaptive_select`, `split_queries`, `make_chunks`) plus artifact-schema/consistency checks on committed `artifacts/` (counts, split disjointness). No network, no model downloads. Dev dependencies go in `requirements-dev.txt` after a DECISIONS entry.
4. Update PROJECT_STATE/HANDOFF; open a PR only if asked.
Explicitly out of scope for Milestone 1: GPU runs, phase 1 rerun, label changes, refactor of feature extraction, the new algorithm.

## Blockers / decisions needed from the owner
1. Integration branch (`main` not visible on remote) and merge policy (D-006).
2. Permission to install dependencies for the smoke test (R11) and to add a dev-requirements file.
3. Can the original 75-question outputs (Drive `AI_Memory_RAG_results`: `comparison.csv`, `generation_results.json`) be supplied? Without them the UI numbers stay "reported, unreproduced" (R2).
4. Python version policy (D-008) and GPU budget/owner for later phase 5 reruns.
5. Who are the two developers; repo/Drive access (COLLABORATION §9).

## Things a newcomer would get wrong
- The README's "75-question results" are not backed by committed outputs.
- `artifacts/` paths are CWD-relative; run from the repo root.
- `hotpot.faiss` is missing, so the API cannot answer queries until phase 1 is rerun.
- 31.8% of positive labels come from answer-string matching, not supporting facts.
- The research plan is a hypothesis; no novelty claim is allowed before the literature review.

## Running jobs / external state
None.
