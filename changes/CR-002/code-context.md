# Code Context — CR-002 (Implement command DNLOAD_6)

| Item | Value |
| --- | --- |
| Base revision | `54f30a6a28f174a12f8774dafbc7c2fdb47c6639`, branch `cr/CR-002`; worktree clean except untracked `changes/CR-002/` |
| Mode | Read-only (only `code-context.md` / `code-context.yaml` written) |
| Methods | `grep` for `DNLOAD`, `0x23`, `CCP_COMMAND_TABLE`, `CCP_MAX_BLOCK`, `ccp_check_memory_access`, `cmds.json` usage; opening every function listed below; reading `ccp_tester.py` encode path and `ccp_ut.py` runner; baseline run of all tests (12 + 78 + 78 PASS) |
| Line numbers | Valid for the inspected working tree only. Re-locate symbols before editing. |

## 1. File / symbol table

| File | Symbol and lines | Role | Related AC | Evidence | Confidence | Read priority |
| --- | --- | --- | --- | --- | --- | --- |
| `src/ccp_ecu.py` | constants block `CCP_CMD_*` l.20-26 | Command codes. **Add `CCP_CMD_DNLOAD_6 = 0x23`** (and optionally a `CCP_DNLOAD6_SIZE = 6` constant) | AC-001 | Only 7 codes defined; no 0x23 | High | 1 |
| `src/ccp_ecu.py` | `CCP_MAX_BLOCK` l.36 | Max block for DNLOAD/UPLOAD/SHORT_UP (5). DNLOAD_6 is fixed 6, so it must **not** be checked against it | AC-004 | l.36, used in l.193, 222, 250 | High | 1 |
| `src/ccp_ecu.py` | `ccp_cmd_dnload` l.178-205 | **Behavioral template**: MTA0 undefined → 0x32; `ccp_check_memory_access(ext, addr, size, True)` → error code; copy; post-increment mod 2**32; CRM with ext + new addr BE. Stays unchanged | AC-002, 003, 004 | Read in full | High | 1 |
| `src/ccp_ecu.py` | **new** `ccp_cmd_dnload_6` (name proposed) after `ccp_cmd_dnload` | DIRECT_EDIT: `ccp_mta[0] is None` → `CRM(0x32)`; `err = ccp_check_memory_access(ext, addr, 6, True)` → `CRM(err)`; `ccp_memory[addr:addr+6] = bytes(cro[2:8])`; MTA0 = `[ext, (addr+6) & 0xFFFFFFFF]`; `CRM(0x00, CTR, [ext] + ccp_pack_u32(new_addr))` | AC-001…004 | Derived from spec §12.7 + template | High | 1 |
| `src/ccp_ecu.py` | `ccp_check_memory_access` l.100-121 | Per-byte lookup in `CCP_MEM_MAP`; unmapped (incl. extension ≠ 0, past 0xFFFF) → 0x32 before 0x33; no wrap. Reused as is for 6 bytes | AC-004 | Read in full | High | 2 |
| `src/ccp_ecu.py` | `ccp_pack_u32` l.74, `ccp_build_crm` l.85-97 | CRM helpers; payload of 5 bytes (ext + 4) fits | AC-003 | Read | High | 3 |
| `src/ccp_ecu.py` | `CCP_COMMAND_TABLE` l.283-291 (+ comment l.282 "exactly the seven supported commands") | DIRECT_EDIT: register `CCP_CMD_DNLOAD_6: ccp_cmd_dnload_6`; update comment | AC-001 | Read | High | 1 |
| `src/ccp_ecu.py` | `ccp_dispatch` l.294-320 | DEPENDENCY_CONTEXT: len ≠ 8 → `None`; CONNECT special; not connected → `None`; table lookup; unknown → 0x30. No change required; DNLOAD_6 inherits all rules. This is how "invalid request size" (frame length ≠ 8) is handled | AC-001, 004 | Read | High | 2 |
| `src/ccp_ecu.py` | `ccp_receive` l.323-344 | DEPENDENCY_CONTEXT: only CAN ID 0x210 with DLC 8 queued (AS-4) | AC-004 | Read | High | 3 |
| `src/ccp_ecu.py` | module docstring l.1-6 | DIRECT_EDIT (docstring): lists the command set and SDD range ("SW_SDD_1 .. SW_SDD_29, SW_SDD_36") | AC-006 | Read | High | 3 |
| `src/ccp_ecu.py` | `ccp_cmd_upload` l.208-232, `ccp_cmd_short_up` l.235-254, `ccp_cmd_set_mta` l.158-175, `ccp_cmd_disconnect` l.257-279 | NO_CHANGE / context for test design (MTA0 semantics: set by SET_MTA, advanced by UPLOAD/DNLOAD, retained by temporary DISCONNECT, cleared by end-of-session DISCONNECT) | AC-005, 007 | Read | High | 3 |
| `src/cmds.json` | `"commands"` (SHORT_UP l.36-43, DISCONNECT l.44) and `"sequences"` l.59-88 | DIRECT_EDIT: add `DNLOAD_6` with `d0…d5` (offsets 2…7, size 1; no default → 0); optional sequence `block_download_6` | AC-001, 005, 006 | Read; `load_commands` (`ccp_tester.py` l.35-66) accepts offsets ≥ 2 and ≤ 7 | High | 2 |
| `src/ccp_tester.py` | `load_commands` l.35, `CcpTester.find_command` l.78-90, `encode_command` l.92-111, module docstring l.1-6 | Data driven; the name `DNLOAD_6` is looked up case-insensitively, also via code `0x23`. Only the docstring command list is a candidate edit | AC-006 | Read | High | 3 |
| `test/ccp_ut.py` | `StepRunner.build/send/check` l.141-204, `resolve` l.110, `match_dto` l.123 | TEST_CONTEXT: generic JSON-driven runner; `expect_cro`, `"ctr"` placeholders, `burst`, `raw` steps. No change | AC-005 | Read | High | 3 |
| `test/ccp_unittests.json` | `CCP_UT_055` l.524-537 | DIRECT_EDIT: step `{"raw": [35, 2, …]}` = code 0x23 expects `0x30`; becomes wrong → replace by another unsupported code (proposal 0x22 PROGRAM_6 = 34) | AC-007 | Read | High | 1 |
| `test/ccp_unittests.json` | `CCP_UT_061` l.605 ff. | NO_CHANGE: `ctr=23` is the CTR (0x23) in spec examples, not a command code | AC-007 | Read via spec table | High | 3 |
| `test/ccp_unittests.json` | end of `tests` array (after `CCP_UT_078` l.786-796; array closes l.798) | DIRECT_EDIT: append new cases | AC-005 | Read | High | 1 |
| `test/ccp_ut_wb.py` | `class TestShortUp` / `test_w12…` l.152-168, helper `WhiteBoxBase` l.27-43 | DIRECT_EDIT (append `TestDnload6` after it): W13, W14. Module docstring l.1 mentions `W01..W12` | AC-004, 005 | Read | High | 2 |
| `test/readme.md` | l.7, l.9 | DIRECT_EDIT (ID ranges) | AC-006 | grep | High | 3 |
| `src/readme.md` | l.3, l.30-31, l.56 | DIRECT_EDIT (command list, example) | AC-006 | grep | High | 3 |
| `docs/sdd/CCP_sdd_ecu_python.md` | see `affected-artifacts.md` §2; `SW_SDD_19` l.285 (template), `SW_SDD_36` l.445 (latest addition) | DIRECT_EDIT (design first) | AC-001…006 | Read in full | High | 1 |
| `docs/unittest_spec/ccp_unittests.md` | macro table l.18-27, `CCP_UT_055` l.122, §2.9 l.136-157 (template for new §2.10), W12 l.174, §4 l.176-210, §5 l.212- | DIRECT_EDIT (spec before executable tests) | AC-005, 006 | Read in full | High | 1 |

## 2. Dependency / call graph

```
CAN frame (0x210, DLC 8) → can_hal.hal_can_read → ccp_receive → cro_queue
  → ccp_background → ccp_process → ccp_dispatch(cro)
      len != 8 → None | CONNECT → ccp_cmd_connect | not connected → None
      CCP_COMMAND_TABLE[cro[0]]  ──(new 0x23)──> ccp_cmd_dnload_6(cro)
          ├─ ccp_mta[0]          (state: read, then written on success)
          ├─ ccp_check_memory_access(ext, addr, 6, True) → CCP_MEM_MAP
          ├─ ccp_memory          (state: write cro[2:8])
          └─ ccp_pack_u32 / ccp_build_crm → tx_pending → hal_can_write (DTO 0x211)
```

State flows: MTA0 is consumed and, on success only, post-incremented by 6; `ccp_memory` is written on success only; MTA1 untouched; `ccp_connected` untouched.

## 3. Existing tests and coverage vs. acceptance criteria

* Coverage of DNLOAD today: `CCP_UT_024`–`035` (DNLOAD) and every case using it for set-up. No test uses code `0x23` as a command except `CCP_UT_055` (as *unsupported*).
* `CCP_UT_055` is the **only existing test whose expected result changes** (AC-007 caveat, see impact analysis).
* Needed new coverage (AC-005): valid request, 6-byte data fidelity (bytes 2..7), boundary addresses (first RAM byte, last 6 bytes of RAM `0xFFFA`, one byte too far `0xFFFB`, ROM/RAM boundary), MTA0 post-increment and chaining, MTA0 preserved on error, MTA0 undefined, ROM write denied, unsupported extension, frame length ≠ 8, CTR echo, not-connected, tester encoding of spec example, temporary/end-of-session DISCONNECT interplay.

## 4. Proposed edit targets vs. context-only

* **Edit targets** (subject to approval): `src/ccp_ecu.py` (constant, `ccp_cmd_dnload_6`, `CCP_COMMAND_TABLE`, docstring/comment), `src/cmds.json`, `src/ccp_tester.py` (docstring), `src/readme.md`, `test/ccp_unittests.json`, `test/ccp_ut_wb.py`, `test/readme.md`, docs (SDD md/pdf, unittest spec, verification report).
* **Context only**: `ccp_dispatch`, `ccp_receive`, `ccp_check_memory_access`, `ccp_cmd_dnload`/`upload`/`short_up`/`set_mta`/`disconnect`, `ccp_ut.py`, `can_hal.py`, `ccp_ipc.py`.

## 5. Context loading order for the coding agent

1. Spec PDF p.22 (§12.7), p.21 (§12.6), p.13 (§10).
2. Approved SDD (after update): `SW_SDD_37`, `SW_SDD_19` (template), `SW_SDD_22`, `SW_SDD_24`, `SW_SDD_25`.
3. `src/ccp_ecu.py` l.20-37, l.178-205, l.282-291.
4. `src/cmds.json` l.36-58; `src/ccp_tester.py` l.35-111.
5. Test spec §2.4, §2.9, `CCP_UT_055`; `test/ccp_unittests.json` l.524-537 and l.786-799; `test/ccp_ut_wb.py` l.152-168.

## 6. Gaps, ambiguity, stale-context risks

* Error semantics for DNLOAD_6 are not specified by CCP beyond §11/§16.1 generalities; the design follows DNLOAD (see `impact-analysis.md` §5, Q1–Q3).
* Spec example on p.22 states "size of data is 0x05" although DNLOAD_6 has no size field; bytes 2..7 are data. The implementation must not interpret byte 2 as size.
* `.pyc` files exist under `src/__pycache__` (stale for `ccp_ecu`, untracked/ignored); irrelevant to edits.
* The SDD PDF content was not inspected.
