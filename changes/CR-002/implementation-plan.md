# Implementation Plan — CR-002 (Implement command DNLOAD_6)

| Item | Value |
| --- | --- |
| CR | CR-002 (FINAL), AC-001 … AC-007 |
| Base SHA | `54f30a6a28f174a12f8774dafbc7c2fdb47c6639` |
| Branch | `cr/CR-002` |
| Baseline | worktree clean except untracked `changes/CR-002/*`; tests: white-box 12/12, black-box 78/78 (inprocess) and 78/78 (ipc) PASS |
| **Approval status** | **APPROVED** — approver: requesting user (chat instruction 2026-12-07 15:17 "/crm APPLY. All recommendations are accepted."); scope: the edit set in §2 including optional items (Q5) and the verification-report refresh / PDF regeneration (Q6); decisions Q1–Q7 as recommended in `impact-analysis.md` §6. Branch `cr/CR-002`, HEAD `54f30a6a28f174a12f8774dafbc7c2fdb47c6639`, worktree verified unchanged (only `changes/CR-002/*` untracked) before APPLY. |

## 1. Scope (proposed, subject to approval)

Edits limited to the paths in §2. New files: none. Anything else needs a plan extension and renewed approval. Not touched: `spec/`, `changes/CR-001/`, `changes/CR-002/request.md`, `guidelines/`, `.github/`, `src/can_hal.py`, `src/ccp_ipc.py`, `test/ccp_ut.py`, `utils/`.

## 2. Edit set and order (APPLY order mandated by `crm.agent.md`: SDD → code → test spec → tests)

### Step 1 — SDD (`spec2sdd` UPDATE)

| # | File | Action | Details | AC |
| --- | --- | --- | --- | --- |
| 1.1 | `docs/sdd/CCP_sdd_ecu_python.md` | UPDATE | History row (CR-002, 2026-12-07). §1: add `DNLOAD_6 (optional command) 0x23 §12.7 p.22`, "exactly eight" wording, ID-range sentence (production IDs 1…29, 36, 37). §2.1 + DNLOAD_6 row (`b2..b7 = 6 data bytes` → `b3 = MTA0 ext, b4..b7 = new MTA0 (BE)`). SW_SDD_1 (+`CCP_CMD_DNLOAD_6 = 0x23`, +`CCP_DNLOAD6_SIZE = 6`). SW_SDD_3 / SW_SDD_4 wording (MTA0 users). **New `SW_SDD_37 — ccp_cmd_dnload_6`** with full docstring (checks: MTA0 defined; `ccp_check_memory_access(ext, addr, 6, True)`; atomic write of `cro[2:8]`; MTA0 += 6 mod 2**32; CRM(0x00, CTR, [ext] + addr_new BE); no size field; `CCP_MAX_BLOCK` not applicable). SW_SDD_24 (eight commands, `0x23`). SW_SDD_25 (+DNLOAD_6 rows). SW_SDD_28 (6 bytes). SW_SDD_32/33 ("eight", `DNLOAD_6` in `cmds.json`: params `d0…d5` at offsets 2…7). §6 traceability row. AS-10 reworded; new AS-26 … AS-30 (spec example typo / byte 2 is data; frame length ≠ 8 per AS-4; MTA0 undefined 0x32; atomic 6-byte check, 0x32 before 0x33; extension handling). Do not renumber SW_SDD_1…36. | AC-001…006 |
| 1.2 | `docs/sdd/CCP_sdd_ecu_python.pdf` | UPDATE (regenerate) | `python utils/md2pdf.py docs/sdd/CCP_sdd_ecu_python.md docs/sdd/CCP_sdd_ecu_python.pdf`; check exists, newer, contains `DNLOAD_6` and `SW_SDD_37` | AC-006 |

Gate: re-check that this plan still fits the revised SDD; otherwise stop and re-approve.

### Step 2 — Production and host code (`sdd2code` UPDATE)

| # | File | Action | Details | AC |
| --- | --- | --- | --- | --- |
| 2.1 | `src/ccp_ecu.py` | UPDATE | Add `CCP_CMD_DNLOAD_6 = 0x23` and `CCP_DNLOAD6_SIZE = 6`; add `ccp_cmd_dnload_6(cro)` after `ccp_cmd_dnload` (SDD-equivalent docstring); register in `CCP_COMMAND_TABLE`; update table comment and module docstring (eight commands, SDD range). No change to other functions. | AC-001…004 |
| 2.2 | `src/cmds.json` | UPDATE | Add command `DNLOAD_6` (code `0x23`; params `d0…d5`, offsets 2…7, size 1); add sequence `block_download_6` (Q5) | AC-001, 005, 006 |
| 2.3 | `src/ccp_tester.py` | UPDATE (docstring l.3-4 only) | Mention DNLOAD_6; no logic change | AC-006 |
| 2.4 | `src/readme.md` | UPDATE | "seven" → eight commands incl. DNLOAD_6 (l.3, l.56); usage example | AC-006 |

### Step 3 — Test specification, then executable tests (`spec2tests` UPDATE, once)

| # | File | Action | Details | AC |
| --- | --- | --- | --- | --- |
| 3.1 | `docs/unittest_spec/ccp_unittests.md` | UPDATE | History row; macro `DNLOAD6(c, d0…d5)` = `23 c d0 d1 d2 d3 d4 d5`; modify **`CCP_UT_055`** (`23` → `22`, with rationale); new §2.10 DNLOAD_6; white-box `CCP_UT_W13`, `W14`; coverage matrix (SW_SDD_1, 24, 25, 37); §5 wording. Review the spec **before** touching test code. | AC-005…007 |
| 3.2 | `test/ccp_unittests.json` | UPDATE | `CCP_UT_055` step `[35, …]` → `[34, …]`; append the new cases (same schema) | AC-005, 007 |
| 3.3 | `test/ccp_ut_wb.py` | UPDATE | Add `W13`, `W14`; docstring range `W01..W14` | AC-004, 005 |
| 3.4 | `test/readme.md` | UPDATE | ID ranges (`CCP_UT_001`–`092`, `W01`–`W14`) | AC-006 |

Planned new black-box cases (provisional IDs; expected values come from CCP §12.7 / SDD, not from code). `DNLOAD6(c, d0…d5)`; memory initially zero, ROM `0x00–0xFF`, RAM `0x100–0xFFFF`:

| Prov. ID | Case | Expected | AC |
| --- | --- | --- | --- |
| 079 | `DNLOAD6` before CONNECT | NONE | AC-001 |
| 080 | Specification example CRO via tester (`DNLOAD_6 ctr=0x25 d0..d5=10..15`, `expect_cro` `23 25 10 11 12 13 14 15`) after `SET_MTA(0,0,0x2000)` (spec address `0x34002000` is outside the map, AS-5) | `FF 00 25 00 00 00 20 06` | AC-001, 003 |
| 081 | Six bytes stored in order at MTA0 and nothing else (neighbours `0x0FFF`, `0x1006` stay 0); read back via `SET_MTA` + `UPLOAD 5` + `UPLOAD 1` | exact bytes | AC-002 |
| 082 | Byte 2 is data, not a size (first byte `00`, `06`, `FF`, `05`) | all ACK, bytes stored | AC-001, 002 |
| 083 | Boundary data values (`00 00 00 00 00 00`, `FF FF FF FF FF FF`) | stored | AC-002, 005 |
| 084 | MTA0 undefined | `FF 32 c`; MTA0 still undefined (UPLOAD → `32`); after `SET_MTA` the memory is untouched | AC-004, 005 |
| 085 | Write to ROM (`0x10`) | `FF 33 c`; memory and MTA0 unchanged | AC-004, 005 |
| 086 | Block crossing ROM→RAM (`0xFD`) | `FF 33 c`; nothing written | AC-004, 005 |
| 087 | End of memory: `0xFFFA` ok → MTA0 `0x00010000` (`FF 00 c 00 00 01 00 00`); `0xFFFB` → `FF 32 c`, memory and MTA0 unchanged | as stated | AC-003, 004, 005 |
| 088 | Extension 1 rejected by `SET_MTA` and previous MTA0 kept; `DNLOAD_6` writes at previous MTA0 | `FF 32` then `FF 00 …` | AC-004 |
| 089 | MTA1 does not define MTA0 and is not changed | `FF 32` (MTA0 undefined) | AC-004, 005 |
| 090 | CTR boundary `00` / `FF` | CTR echoed | AC-001 |
| 091 | CRO with length ≠ 8 (7 bytes, 1 byte) | NONE; MTA0 unchanged | AC-004 |
| 092 | Chaining with DNLOAD and DISCONNECT: `DNLOAD6` → `0x1006`; `DNLOAD6` → `0x100C`; `DNLOAD(5)` → `0x1011`; temporary DISCONNECT retains MTA0; end-of-session DISCONNECT resets it (`32`) | as stated | AC-003, 005, 007 |
| W13 | `CCP_COMMAND_TABLE[0x23] is ccp_cmd_dnload_6`; success updates only memory[addr:addr+6] and MTA0; error (ROM / unmapped) leaves `ccp_mta`, `ccp_memory`, `ccp_connected` unchanged | | AC-001…004 |
| W14 | `ccp_mta[0] = [1, 0x1000]` (unsupported extension) → `[FF,32,c,0,0,0,0,0]`, no state change | | AC-004 |

## 3. Verification commands (APPLY)

```powershell
$env:PYTHONDONTWRITEBYTECODE=1
python test\ccp_ut_wb.py
python test\ccp_ut.py test\ccp_unittests.json --backend inprocess --cmds src\cmds.json
python test\ccp_ut.py test\ccp_unittests.json --cmds src\cmds.json          # ipc backend
python -m py_compile src\ccp_ecu.py src\ccp_tester.py
```

Expected: white-box 14/14 and black-box 92/92 on both backends (78 existing, `CCP_UT_055` modified). Additionally a mutation check (e.g., temporarily omit the post-increment) in memory only, as in CR-001, to show the new tests detect defects. Results go to `docs/reports/verification_report.md` and `changes/CR-002/verification-report.md`; PDF regenerated and text-checked.

## 4. Rollback

Nothing is committed. Roll back with `git restore` of the listed files (or `git switch master` after discarding the branch's working-tree changes) on `cr/CR-002`; `changes/CR-002/request.md` is untouched.

## 5. Exclusions

Other optional commands (PROGRAM_6, MOVE, SELECT_CAL_PAGE, …), memory-map changes, changes to `ccp_cmd_dnload`, framing/HAL/IPC changes, CAN IDs, seed & key, DAQ.

## 6. UNKNOWN items

* Exact formatting of the PDF produced by `utils/md2pdf.py` (needs run; the dependency availability was not tested in ANALYZE).
* Final SDD ID for new assumptions: tentatively AS-26…AS-30 (next free after AS-25).
