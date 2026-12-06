# COLLABORATION

Goal: two developers can alternate on ContextLab without access to any earlier Claude conversation. All state lives in the repo.

## 1. Branching strategy (see DECISIONS D-011, which supersedes D-006)
- Integration branch: `main` (exists on origin; confirmed by the owner, D-011).
- Current branch state [verified via `git ls-remote`]: `main` = `d0d5d23` (code import only; no docs or tests yet); `setup/phase-0-audit` = `3465a0c` (Phase 0 docs); `test/baseline-reproducibility` contains Phase 0 **and** Milestone 1 (tests, dev requirements, updated docs). Nothing has been merged into `main` yet; the first PR is opened only when the owner asks.
- No direct commits to `main`. Work happens on short-lived branches off `main`, merged by PR.
- `setup/phase-0-audit` is preserved as the audit record. Its content is already contained in `test/baseline-reproducibility`, which will be the first branch proposed for merge into `main` (when the owner asks; D-010, D-011).

## 2. Branch naming
`<type>/<short-slug>` — types: `feat/`, `fix/`, `exp/` (experiments), `docs/`, `chore/`, `test/`. Examples: `test/pure-function-tests`, `exp/label-variants`, `fix/artifacts-path`. Keep one concern per branch. Claude sessions may be given a prescribed branch; do not push elsewhere.

## 3. Commits
Imperative subject ≤ 72 chars; body says why. Never commit: model weights, `*.faiss`, zips, `.env*`, secrets, run outputs (`runs/`). Small JSON ≤ ~1 MB with a registry entry is acceptable.

## 4. Pull request procedure
1. Branch up to date with `main`; tests pass (when they exist).
2. PR description: purpose, linked roadmap item (R#) or hypothesis (H#), changes, how verified, **what was not verified**, registry/DECISIONS/HANDOFF updates.
3. Experiment PRs must include the registry entry (template in EXPERIMENT_REGISTRY).
4. The other developer reviews; behaviour-affecting changes to `pipeline.py` require a DECISIONS entry (D-002).
5. Squash-merge; delete the branch.
PRs are opened only when the owner asks.

## 5. Developer handoff procedure
End of every working session, the outgoing developer (or Claude) must:
1. Commit or stash; push their branch (if permitted).
2. Rewrite `docs/HANDOFF.md`: branch, last commit SHA, what was done, what is half-done, the **exact next task** (command-level), blockers, running jobs/Colab sessions, any uncommitted state.
3. Update `PROJECT_STATE.md` for changed facts and `EXPERIMENT_REGISTRY.md` for runs.
Start of session: read CLAUDE.md → HANDOFF.md → PROJECT_STATE.md; `git fetch && git log --oneline -10`; confirm the branch matches HANDOFF; only then work.

## 6. Experiment tracking
Single source: `docs/EXPERIMENT_REGISTRY.md` plus per-run manifests (D-005). Every number quoted in docs, UI or papers must trace to a registry entry. Unreproduced numbers are labeled as such.

## 7. Cloud/dev environment
- **Claude Code cloud session**: container is ephemeral; unpushed work is lost on reclaim. Chromium/Playwright preinstalled; Python 3.13.18 observed [verified]; network via proxy; GPU not available [assumed—unchecked]. Installs need approval.
- **Local**: Python 3.11/3.12 venv (README), Node for `demo-ui`.
- **Colab GPU**: phase 5 and live demo via `notebooks/phase5_google_colab.ipynb`; requires a bundle zip (currently not reproducible — roadmap R2/R14). Results go to a shared Drive folder; record link + hash in the registry.
- Secrets: never in repo or docs; use environment secrets.

## 8. Project continuity checklist
- [ ] HANDOFF.md reflects the current branch and next task
- [ ] No claim without a provenance tag
- [ ] Decisions logged, not just discussed
- [ ] Large artifacts referenced by hash, not committed
- [ ] Open Colab sessions / background jobs listed in HANDOFF
- [ ] Both developers have repo write access and Drive access (owner to confirm)

## 9. Roles (to be filled by owner)
Developer A: ______ Developer B: ______ GPU budget owner: ______
