# Implementation Plan — CR-001 (Implement command SHORT_UP)

| Item | Value |
| --- | --- |
| CR | CR-001 (FINAL), AC-001 … AC-008 |
| Base SHA | `0cad8d49a5465811a374710d0a60c11df4c46f18` |
| Branch | `cr/CR-001` |
| Baseline | worktree clean (only `changes/CR-001/*` analysis docs added by ANALYZE); tests 62 + 62 + 11 PASS |
| **Approval status** | **APPROVED** — approver: requesting user (chat instruction 2026-12-06 09:11 "APPLY CR-001, approve plan at 0cad8d49, Q1–Q6 as recommended"); scope: the edit set in §2 including the optional items (Q6) and refreshing `docs/reports/verification_report.md` (Q4); decisions Q1–Q6 as recommended in `impact-analysis.md` §6. |

## 1. Scope (proposed, subject to approval)

Edits limited to the paths below. Anything else requires a plan extension and renewed approval.

## 2. Edit set and order (APPLY order mandated by `crm.agent.md`: SDD → code → tests)

### Step 1 — SDD (`spec2sdd` UPDATE)

| # | File | Action | Details | AC |
| --- | --- | --- | --- | --- |
| 1.1 | `docs/sdd/CCP_sdd_ecu_python.md` | UPDATE | History row (CR-001, date). §1: supported-command table +`SHORT_UP 0x0F §12.9 p.24`, replace "initial baseline, exactly six" wording; ID-range sentence (production IDs 1…29 and 36). §2.1 +SHORT_UP row. SW_SDD_1 +`CCP_CMD_SHORT_UP`. SW_SDD_3 clarification. **New `SW_SDD_36 — ccp_cmd_short_up`** with full docstring (check order: size 1..`CCP_MAX_BLOCK` → `ccp_check_memory_access(ext, addr, size, False)`; 0x32 on error; success CRM(0x00, CTR, data); no state change; works while MTA0 undefined). SW_SDD_24 content (seven commands). SW_SDD_25 +rows. SW_SDD_32/33 "seven" wording and `SHORT_UP` in the `cmds.json` requirement. §6 traceability row `SHORT_UP | §12.9 p.24; §16.1 p.48 | SW_SDD_1, 22, 24, 36`. AS-10 reworded; add AS-22…AS-25 (see impact-analysis §6). Do not renumber SW_SDD_1…35. | AC-001..005, 007 |
| 1.2 | `docs/sdd/CCP_sdd_ecu_python.pdf` | UPDATE (regenerate) | `python utils/md2pdf.py docs/sdd/CCP_sdd_ecu_python.md docs/sdd/CCP_sdd_ecu_python.pdf`; verify file exists, non-empty, newer, and contains "SHORT_UP" | AC-007 |

Gate: re-check that the plan still fits the revised SDD; otherwise stop and re-approve.

### Step 2 — Production code (`sdd2code` UPDATE)

| # | File | Action | Details | AC |
| --- | --- | --- | --- | --- |
| 2.1 | `src/ccp_ecu.py` | UPDATE | Add `CCP_CMD_SHORT_UP = 0x0F` (constants block); add `ccp_cmd_short_up(cro)` after `ccp_cmd_upload` with SDD-equivalent docstring; register in `CCP_COMMAND_TABLE`; update table comment and module docstring (seven commands). No change to other functions. | AC-001..005 |
| 2.2 | `src/cmds.json` | UPDATE | Add command `SHORT_UP` (code `0x0F`; params `size` offset 2 size 1 default 1; `ext` offset 3 size 1 default 0; `address` offset 4 size 4 big-endian default `0x00001000`); add sequence `short_upload` (optional, Q6). | AC-006 |
| 2.3 | `src/ccp_tester.py` | UPDATE (docstring lines 3–4 only; optional, Q6) | Mention SHORT_UP; no logic change | AC-007 |
| 2.4 | `src/readme.md` | UPDATE | l.3 and l.56 "six" → seven commands incl. SHORT_UP | AC-007 |

### Step 3 — Test specification, then executable tests (`spec2tests` UPDATE, once)

| # | File | Action | Details | AC |
| --- | --- | --- | --- | --- |
| 3.1 | `docs/unittest_spec/ccp_unittests.md` | UPDATE | History row; macro `SHORT_UP(c, size, ext, addr)` = `0F c size ext a3 a2 a1 a0`; modify **`CCP_UT_055`** (`0F` → `11`, with rationale); new §2.9 "SHORT_UP" with cases below (IDs allocated from `CCP_UT_063`; white-box `CCP_UT_W12`); update §4 coverage matrix (SW_SDD_36, 1, 24, 25), §5 wording ("seven-command"). Review the spec **before** touching test code. | AC-006..008 |
| 3.2 | `test/ccp_unittests.json` | UPDATE | Change `CCP_UT_055` step 4 (`[15,…]` → `[17,…]`); append new cases (same schema). `CCP_UT_061` unchanged. | AC-006, 008 |
| 3.3 | `test/ccp_ut_wb.py` | UPDATE (optional, Q6) | Add `CCP_UT_W12`: `CCP_COMMAND_TABLE[0x0F] is ccp_cmd_short_up`; handler leaves `ccp_mta`/`ccp_memory` unchanged. | AC-004, 006 |
| 3.4 | `test/readme.md` | UPDATE | Update ID ranges (`CCP_UT_001`–`0xx`, `W01`–`W12`) | AC-007 |
| — | `test/ccp_ut.py` | no change | generic runner | — |

Planned new black-box cases (provisional IDs; expected values derive from the spec/SDD, not from code). `SHORT_UP(c,n,e,a)`; memory initially zero, RAM from 0x100, ROM 0x00–0xFF:

| Prov. ID | Case | Expected | AC |
| --- | --- | --- | --- |
| 063 | Not connected → no response | NONE | AC-001 |
| 064 | §12.9 example CRO `0F 23 04 00 12 34 56 78` via tester, `expect_cro` check | encoded CRO equal; response `FF 32 23` (0x12345678 unmapped, AS-5) | AC-001, 005 |
| 065 | Read 4 bytes after DNLOAD (`10 11 12 13` at 0x1000) | `FF 00 c 10 11 12 13 --` | AC-001..003 |
| 066 | Sizes 1 and 5 (boundaries) | 1 byte / `A1..A5` | AC-002, 006 |
| 067 | Sizes 2 and 3 | exact data, remaining DTO bytes don't care | AC-002 |
| 068 | Size 0, 6, FF rejected | `FF 32 c` | AC-005 |
| 069 | MTA0 defined is preserved (SET_MTA 0x2000; SHORT_UP from 0x1000; DNLOAD/UPLOAD still at 0x2000 and MTA0 not incremented) | DNLOAD reports MTA0 0x2001 afterwards | AC-004 |
| 070 | MTA0 undefined stays undefined (SHORT_UP ACK, then UPLOAD → `FF 32`) | | AC-004 |
| 071 | Rejected SHORT_UP leaves MTA0 unchanged | | AC-004, 005 |
| 072 | Address 0x00010000 unmapped | `FF 32 c` | AC-005 |
| 073 | Last byte 0xFFFF size 1 ok; 0xFFFE size 3 past end → `FF 32` | | AC-005, 006 |
| 074 | Extension ≠ 0 (1, 0xFF) unsupported | `FF 32 c` | AC-005 |
| 075 | ROM readable (addr 0, size 5 → zeros); ROM/RAM boundary (0xFE, size 4) | ACK + zeros | AC-002, 006 |
| 076 | No wrap-around: addr 0xFFFFFFFF size 2 | `FF 32 c` | AC-005 |
| 077 | CTR echoed at 00 and FF | | AC-003 |
| 078 | Repeated SHORT_UP returns same data; SHORT_UP does not modify memory | | AC-004, 008 |
| 079 | Tester definition encodes `SHORT_UP ctr=35 size=4 ext=0 address=0x12345678` → `0F 23 04 00 12 34 56 78` (extension of the §12.9 example; may be merged into 064) | | AC-006 |
| W12 | Table entry and no mutation (white-box) | | AC-004 |

Regression: all existing cases unchanged except `CCP_UT_055`.

### Step 4 — Verification (`verify` skill) and reports

Write `changes/CR-001/verification-report.md` and `changes/CR-001/change-summary.md`; refresh `docs/reports/verification_report.md` only if Q4 = yes.

## 3. Test commands (from repository root; Windows PowerShell; use `$env:PYTHONDONTWRITEBYTECODE='1'` to avoid `__pycache__`, the repo has no `.gitignore`)

```
python -m compileall -q src test
python test/ccp_ut.py test/ccp_unittests.json --filter CCP_UT_06      # targeted SHORT_UP cases (adjust to final IDs)
python test/ccp_ut.py test/ccp_unittests.json                          # all, ipc backend
python test/ccp_ut.py test/ccp_unittests.json --backend inprocess
python test/ccp_ut_wb.py
```
Acceptance: all black-box and white-box cases PASS (expected total = 62 + new cases, 11 + 1). Project runner is the custom JSON runner, **not pytest**.

## 4. Rollback

Nothing is committed. Rollback = `git restore -SW` of the edited paths or deleting branch `cr/CR-001` (only with user approval): `git restore --source=0cad8d49a5465811a374710d0a60c11df4c46f18 -- <paths>`; remove new untracked files. Base commit remains on `master`.

## 5. Exclusions

No changes to: `spec/`, `changes/CR-001/request.md`, `guidelines/`, `.github/`, `crm/`, `src/can_hal.py`, `src/ccp_ipc.py`, `test/ccp_ut.py`, `utils/`, other CCP commands, the memory map, existing handlers (UPLOAD etc.). No commit/push/merge.

## 6. Preconditions at APPLY start

Branch is `cr/CR-001`; HEAD still `0cad8d49…`; worktree contains only the `changes/CR-001/` analysis files; plan marked APPROVED with approver, scope and reference (a chat instruction naming CR-001 and this plan qualifies).

## 7. Traceability CR → plan

AC-001: 1.1, 2.1, 2.2 / AC-002, 003: 1.1, 2.1 / AC-004: 1.1, 2.1, 3.x / AC-005: 1.1, 2.1, 3.x / AC-006: 2.2, 3.1–3.3 / AC-007: all docs, 1.2 / AC-008: 3.1–3.2 (`CCP_UT_055`), Step 4.

## 8. Open decisions to settle with approval

Q1 SDD ID `SW_SDD_36`; Q2 `CCP_UT_055` 0F→11; Q3 new encoding case vs. extending `CCP_UT_061`; Q4 refresh `docs/reports/verification_report.md`; Q5 0x33 not applicable; Q6 optional extras (sequence, `ccp_tester.py` docstring, W12). Unanswered questions default to the recommendation shown in `impact-analysis.md` §6 **only if the approval says so**; otherwise APPLY must stop and ask. Paths not yet decided: none (`UNKNOWN` entries: none).
