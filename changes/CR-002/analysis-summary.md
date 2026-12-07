# Analysis Summary — CR-002 (Implement command DNLOAD_6)

**Status: ANALYZE COMPLETE** — approval of the plan is **PENDING**; no product file was modified.

| Item | Value |
| --- | --- |
| Branch / base | `cr/CR-002` created from `master` @ `54f30a6a28f174a12f8774dafbc7c2fdb47c6639` (includes CR-001) |
| Worktree at start | clean except untracked `changes/CR-002/request.md` (preserved) |
| Baseline tests | white-box 12/12, black-box 78/78 inprocess, 78/78 ipc — all PASS |
| Reports written | `affected-artifacts.md`, `code-context.md`, `code-context.yaml`, `impact-analysis.md`, `implementation-plan.md`, this summary |

## Findings

* DNLOAD_6 (0x23, CCP §12.7 p.22, optional per §10 p.13): CRO b2…b7 = 6 data bytes (no size field); data go to MTA0, MTA0 += 6; DTO b3 = MTA0 extension, b4..b7 = new MTA0 (BE).
* Small, well-isolated change: one constant, one handler (modelled on `ccp_cmd_dnload`), one table entry in `src/ccp_ecu.py`, plus `cmds.json`; everything else is documentation and tests. `ccp_dispatch`, framing, memory check, HAL and IPC need no change.
* Design first: new `SW_SDD_37` plus edits to SW_SDD_1, 3, 4, 24, 25, 28, 32, 33, §1, §2.1, §6, AS-10 and new AS-26…; regenerate the SDD PDF.
* Tests: new spec §2.10 (`CCP_UT_079`–`092`), white-box `W13`, `W14`.
* **One legitimate baseline change:** `CCP_UT_055` uses code `0x23` as an "unsupported command" sample; it must be changed (proposed: `0x22`). All other existing tests/behaviors remain valid (AC-007).

## Ambiguities needing your decision (recommendations in `impact-analysis.md` §6)

1. Spec example text "size of data is 0x05" contradicts the 6-byte fixed layout → treat b2…b7 as data.
2. "Invalid request sizes": no size field; only frame length ≠ 8 (silently discarded, AS-4) applies.
3. Undefined MTA0 → `0x32`; unmapped/extension → `0x32`; read-only → `0x33`; atomic 6-byte check, no partial write.
4. Standalone handler (recommended) vs. shared helper with DNLOAD.
5. Replacement code in `CCP_UT_055`; inclusion of optional items (sequence, docstrings, readmes, W13/W14); refresh of verification report and PDF.

## Completeness / uncertainty

Evidence is complete for source, tests, docs and tooling listed; not inspected: text of the existing SDD PDF and whether `utils/md2pdf.py` runs in the current environment. No claim of exhaustive search beyond the stated methods.

## Scope requiring approval

All files in `implementation-plan.md` §2 (11 existing files: SDD md/pdf, `src/ccp_ecu.py`, `src/cmds.json`, `src/ccp_tester.py` (docstring), `src/readme.md`, unit-test spec, `test/ccp_unittests.json`, `test/ccp_ut_wb.py`, `test/readme.md`, `docs/reports/verification_report.md`); no new files.

## Scope check

`git status` shows only `changes/CR-002/` as untracked (written by this run and the requester's `request.md`); no tracked file changed. **Stopped here — please review and approve the plan in a new instruction (APPLY CR-002).**
