# Project rules (read fully before every task)

## Purpose and scope
- Medical report simplifier (lab reports/prescriptions). It is an EXPLANATION AID, NOT a diagnostic tool.
- Scope: Output language: Hindi. Marathi and other Indian languages are future work. Covers 5-6 test types (CBC, lipid, thyroid, LFT, KFT, blood sugar). Do not expand scope without my approval.
- Follow `docs/PROJECT_PLAN.md`. Work only on the current phase.
- Use **only anonymized or synthetic data**. Never download, store, or process identifiable patient data.

## No guessing
- If something is unclear or missing, ASK me. Do not guess or silently choose.
- Separate what you VERIFIED (ran it, read it, saw output) from what you ASSUME. Label assumptions.
- Never claim a test passed, a file exists, or a package has a function unless you ran/checked it in this session. Show the command output.
- If you are not sure a library API exists, check its docs or run `help()` before using it.

## Medical safety
- Reference ranges, critical values and drug information must come from a cited source file in `data/reference/` (name, URL, date). NEVER from model memory.
- The system must never diagnose, change doses, or tell users to stop medicine.

## Research integrity
- Never invent numbers. Every metric in a report comes from `experiments/results.csv`.
- **Phase 2+ Split Discipline:** Development uses the 30 `dev` reports ONLY. The 20 `test` reports are evaluated exactly once at the end with `run_type=final`.
- **Phase 2 Parser Freeze:** After the Phase 2 final evaluation, the parser is not changed to improve test results. Any later parser change is a new version with its own evaluation, and the test numbers are never re-tuned.
- Never invent papers, authors, datasets or citations. If you cite something, give a link I can open; if you can't verify it, say so.
- Never invent or "clean up" data to improve results.

## Working style
- Plan first. For any task bigger than one file: write the plan, wait for my approval, then code.
- Small steps. One task, then tests, then summary, then stop.
- Don't refactor or change files unrelated to the task. List every file you changed.
- Use project-specific skill guidance when it is present in the workspace. If `.agents/skills/` is not included, follow these project rules and the relevant skill guidance available in the session.
- End every task with: what changed, how you verified it, what is NOT done, and open questions.
- Update `docs/PROGRESS.md` after each task.
