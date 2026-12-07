# Affected Artifacts — CR-002 (Implement command DNLOAD_6)

| Item | Value |
| --- | --- |
| CR | CR-002, "Implement command DNLOAD_6", AC-001 … AC-007 (status FINAL) |
| Branch | `cr/CR-002` (created from `master` during this ANALYZE run) |
| Base SHA | `54f30a6a28f174a12f8774dafbc7c2fdb47c6639` (`master`, contains the merge of `cr/CR-001`) |
| Worktree | clean except the untracked `changes/CR-002/request.md` (requester-owned, preserved unchanged) |
| Date | 2026-12-07 |
| Baseline tests (read-only run, `PYTHONDONTWRITEBYTECODE=1`) | `test/ccp_ut_wb.py` 12/12 OK; `test/ccp_ut.py` inprocess 78/78 PASS; ipc 78/78 PASS |
| ANALYZE status | **COMPLETE** (classification below is evidence, not an approved edit plan) |

## 1. Search strategy and coverage

* Read `crm.agent.md`, the `find-artifacts` / `find-code-context` skills, `.github` instructions, all four files in `guidelines/`.
* Read the specification pages that matter (PDF pages 16, 23, 24, 25 = printed pp. 13, 20, 21, 22) with `pypdf`: §10 command table, §12.5 SET_MTA, §12.6 DNLOAD, **§12.7 DNLOAD_6 (printed p.22)**.
* Lexical search (`grep`) over `src/`, `test/`, `docs/`, `guidelines/`, `.github/`, `changes/` for `DNLOAD`, `DNLOAD_6`, `0x23`, `SHORT_UP`, `seven`, `CCP_MAX_BLOCK`, `SW_SDD_24`, `0x0F`.
* Opened and read in full: `src/ccp_ecu.py`, `src/cmds.json`, `docs/sdd/CCP_sdd_ecu_python.md`, `docs/unittest_spec/ccp_unittests.md`, `test/ccp_ut_wb.py`; relevant ranges of `test/ccp_unittests.json`, `src/ccp_tester.py`, `src/readme.md`, `test/readme.md`; CR-001 plan (as precedent for a "new optional command" change).
* Limits: the SDD PDF (`CCP_sdd_ecu_python.pdf`) was not text-inspected (derived artifact, regenerated from the `.md`). `docs/reports/verification_report.md` was only grepped. No exhaustive claim is made beyond the files listed.

## 2. Inventory

Classification: `EDIT_CANDIDATE`, `CONTEXT_ONLY`, `NO_CHANGE`, `UNCERTAIN`. Actions: `CREATE`, `UPDATE`, `DELETE`, `NONE`, `INVESTIGATE`.

| Artifact | Category | Classification | Action | Related AC | Evidence / reason | Confidence |
| --- | --- | --- | --- | --- | --- | --- |
| `spec/ccp211_une.pdf` | Normative source | CONTEXT_ONLY | NONE | all | §12.7 p.22 (command layout, "6 bytes … copied into memory, starting at MTA0 … post-incremented by 6", positive DTO b3 = MTA0 ext, b4..b7 = MTA0 address after post-increment); §10 p.13 (`DNLOAD_6 0x23`, 25 ms, *optional command*); §12.5 p.20 (MTA0 is used by DNLOAD_6). Immutable. | High |
| `docs/sdd/CCP_sdd_ecu_python.md` | SDD (design authority) | EDIT_CANDIDATE | UPDATE | AC-001…007 | Lists exactly seven commands (§1 l.17-30, SW_SDD_24 l.353, AS-10 l.548); no DNLOAD_6 anywhere. New `SW_SDD_37` needed (36 is the last ID); SW_SDD_1 (constants, l.54), SW_SDD_3 (l.81, "MTA0 is used by DNLOAD and UPLOAD"), SW_SDD_4 (l.88, "addressable by DNLOAD/UPLOAD"), SW_SDD_24, SW_SDD_25 (error policy, l.358), SW_SDD_28 (timing, l.438 "at most 5 bytes copied"), SW_SDD_32 / 33 ("seven commands", l.485/496), §2.1 table (l.40), §6 traceability (l.515), §7 AS-10 and new AS-26… | High |
| `docs/sdd/CCP_sdd_ecu_python.pdf` | Derived SDD | EDIT_CANDIDATE | UPDATE (regenerate with `utils/md2pdf.py`) | AC-006 | CR-001 precedent: PDF regenerated after every SDD edit (`docs/reports/verification_report.md` l.36). | High |
| `src/ccp_ecu.py` | Production code | EDIT_CANDIDATE | UPDATE | AC-001…004 | `CCP_COMMAND_TABLE` (l.283-291) has no 0x23 → `ccp_dispatch` answers `0x30` (l.294-320). Needs constant, new handler, table entry, docstring/comment updates ("seven"). `ccp_cmd_dnload` (l.178-205) is the behavioral template but must stay unchanged. | High |
| `src/cmds.json` | Tester command definition (host) | EDIT_CANDIDATE | UPDATE | AC-001, 005, 006 | SW_SDD_33 requires the supported commands to be defined; tests use `{"cmd": "<NAME>"}` and `expect_cro`. Needs `DNLOAD_6` (code `0x23`, params `d0…d5` at offsets 2…7). Optional sequence. | High |
| `src/ccp_tester.py` | Host tester | EDIT_CANDIDATE (docstring only) | UPDATE | AC-006 | l.3-4 enumerate the supported commands. Logic is data driven (`load_commands`, `encode_command` l.~40-111) and needs no change; offsets 2..7 are valid (`offset < 2` check only). | High (logic), Medium (whether to touch the docstring) |
| `src/readme.md` | Documentation | EDIT_CANDIDATE | UPDATE | AC-006 | l.3 and l.56 "seven commands"; usage examples l.30-31. | High |
| `docs/unittest_spec/ccp_unittests.md` | Test specification | EDIT_CANDIDATE | UPDATE | AC-005, 006, 007 | History; macro table (l.26 area); **`CCP_UT_055` (l.122) uses code `23` as an "unsupported" code and will fail → legitimately changes**; new §2.10; white-box W13/W14 (l.174 area); coverage matrix §4; open points §5 ("seven-command"). | High |
| `test/ccp_unittests.json` | Executable tests | EDIT_CANDIDATE | UPDATE | AC-005, 006, 007 | `CCP_UT_055` step `{"raw": [35, 2, …] → 0x30}` (l.524-537) must change; append new cases after `CCP_UT_078` (l.786-796). | High |
| `test/ccp_ut_wb.py` | Executable white-box tests | EDIT_CANDIDATE | UPDATE | AC-004, 005 | Pattern of `TestShortUp.test_w12…` (l.152-168). Add `W13` (table entry, no side effects on error) and `W14` (MTA0 with unsupported extension). | High |
| `test/readme.md` | Documentation | EDIT_CANDIDATE | UPDATE | AC-006 | l.7 and l.9 give ID ranges `CCP_UT_001–078`, `W01–W12`. | High |
| `docs/reports/verification_report.md` | Verification report | EDIT_CANDIDATE | UPDATE | AC-007 | Title and content are per-CR ("updated for CR-001"). `guidelines/verification_guidelines.md`: write it after verification. | Medium (CR-001 plan refreshed it by approval; needs approval again) |
| `test/ccp_ut.py` | Test runner | NO_CHANGE | NONE | — | Generic: resolves `cmd` through `cmds.json`; no command list (grep). | High |
| `src/can_hal.py`, `src/ccp_ipc.py` | HAL / IPC | NO_CHANGE | NONE | — | No command knowledge; frame filter (CAN ID 0x210, DLC 8) already applies to DNLOAD_6. | High |
| `guidelines/sdd_guidelines.md`, `codegen_guidelines.md`, `testgen_guidelines.md`, `verification_guidelines.md` | Project guidelines | CONTEXT_ONLY | NONE | AC-004 | "Initial six commands" wording is explicitly not a limit for approved updates (sdd_guidelines l.~70-80; codegen l.20; testgen l.20). Not to be edited by a CR. | High |
| `.github/agents/*.md`, `.github/skills/**` | Agent/skill definitions | CONTEXT_ONLY | NONE | — | No command lists (grep). | High |
| `changes/CR-001/*` | Previous CR record | CONTEXT_ONLY | NONE | — | Precedent for plan structure, SDD ID allocation, PDF regeneration and test-ID allocation. Must not be edited. | High |
| `changes/CR-002/request.md` | CR input | CONTEXT_ONLY | NONE | — | Requester-owned. | High |
| `utils/md2pdf.py` | Tooling | CONTEXT_ONLY | NONE | AC-006 | Used for PDF regeneration (exists; CR-001 precedent). | High |

## 3. Cross-artifact traceability and cascade

```
CCP §12.7 p.22 / §10 p.13 / §12.5 p.20
  → SDD: new SW_SDD_37 (+ edits SW_SDD_1, 3, 4, 24, 25, 28, 32, 33, §1, §2.1, §6, AS-10, AS-26…)
    → src/ccp_ecu.py (constant, ccp_cmd_dnload_6, CCP_COMMAND_TABLE) ; src/cmds.json (+ readme/docstring)
      → docs/unittest_spec/ccp_unittests.md (macro, §2.10, W13/W14, CCP_UT_055 change, matrix)
        → test/ccp_unittests.json, test/ccp_ut_wb.py, test/readme.md
          → docs/reports/verification_report.md ; changes/CR-002/verification-report.md
```

## 4. Out-of-scope confirmations (context-only / no change)

* No other optional commands (PROGRAM_6 0x22, SELECT_CAL_PAGE, MOVE, …): they stay `0x30`.
* No change to `CCP_MEM_MAP`, `ccp_check_memory_access`, `ccp_cmd_dnload`, `ccp_cmd_upload`, `ccp_cmd_short_up`, `ccp_receive`/framing, HAL, IPC, test runner.
* No change to MTA1 handling.

## 5. Unknowns and handoff

* The behavior of DNLOAD_6 on errors (undefined MTA0, ROM, unmapped, extension) is not defined by the CCP text; it follows project policies (AS-5, AS-8, AS-24 style). Decisions are listed in `impact-analysis.md` §6 for approval.
* Spec example on p.22 contains a copy/paste inconsistency ("the size of data is 0x05", DNLOAD_6 has no size field) — see `impact-analysis.md` §5.
* Not inspected: the textual content of the existing SDD PDF.
* Handoff to `find-code-context`: see `code-context.md` / `code-context.yaml`.
