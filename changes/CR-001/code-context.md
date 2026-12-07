# Code Context — CR-001 (SHORT_UP)

| Item | Value |
| --- | --- |
| Base revision | `0cad8d49a5465811a374710d0a60c11df4c46f18` on branch `cr/CR-001` |
| Working tree | clean at analysis time; line numbers refer to this revision and are **navigation hints** — re-locate symbols before editing |
| Mode | read-only (only `changes/CR-001/*` written) |
| Methods | full read of `src/ccp_ecu.py`, `src/cmds.json`, `test/ccp_ut_wb.py`; targeted reads of `src/ccp_tester.py`, `test/ccp_unittests.json`; `grep` for symbols/literals; baseline test run (62 ipc + 62 inprocess + 11 white-box, all PASS) |

## 1. File / symbol table

| File | Symbol and lines | Role | AC | Evidence | Confidence | Read priority | Classification |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `src/ccp_ecu.py` | `CCP_CMD_*` constants l.20–25 | Command codes; `CCP_CMD_SHORT_UP = 0x0F` absent | AC-001 | opened | High | 1 | DIRECT_EDIT_CANDIDATE |
| `src/ccp_ecu.py` | `CCP_CRC_*` l.27–30, `CCP_MAX_BLOCK` l.35 | Return codes (0x00/0x30/0x32/0x33), max block 5 | AC-002/005 | opened | High | 2 | DEPENDENCY_CONTEXT |
| `src/ccp_ecu.py` | `CCP_MEM_MAP` l.39–42; `ccp_memory` | Memory map: ext 0 `0x000–0xFF` ROM, `0x100–0xFFFF` RAM; index = address | AC-002/005 | opened | High | 2 | DEPENDENCY_CONTEXT |
| `src/ccp_ecu.py` | `ccp_mta` l.46 | MTA0/MTA1 state, must stay untouched by SHORT_UP | AC-004 | opened | High | 2 | DEPENDENCY_CONTEXT |
| `src/ccp_ecu.py` | `ccp_unpack_u32` l.79–81 | Big-endian 32-bit decode of `cro[4:8]` | AC-001 | opened | High | 2 | DEPENDENCY_CONTEXT |
| `src/ccp_ecu.py` | `ccp_build_crm` l.84–96 | DTO builder (PID 0xFF, err, CTR, payload ≤5, zero pad) | AC-003 | opened | High | 2 | DEPENDENCY_CONTEXT |
| `src/ccp_ecu.py` | `ccp_check_memory_access` l.99–120 | Per-byte map check: unmapped → 0x32; write to ROM → 0x33; `write=False` ⇒ only 0x32/0x00 | AC-002/005 | opened | High | 1 | DEPENDENCY_CONTEXT (reuse, no edit) |
| `src/ccp_ecu.py` | `ccp_cmd_set_mta` l.157–174 | Shows decode of ext/addr and error style | AC-001/005 | opened | High | 3 | DEPENDENCY_CONTEXT |
| `src/ccp_ecu.py` | `ccp_cmd_upload` l.207–231 | Closest template (size check → access check → data in DTO). Differs: uses `ccp_mta[0]` and **post-increments MTA0** (SHORT_UP must not) | AC-002/003/004 | opened | High | 1 | DEPENDENCY_CONTEXT (pattern) |
| `src/ccp_ecu.py` | *(new)* `ccp_cmd_short_up` — to be inserted after `ccp_cmd_upload` (before `ccp_cmd_disconnect` l.234) | Handler: `size=cro[2]`, `ext=cro[3]`, `addr=ccp_unpack_u32(cro[4:8])`; validate; return data; no state change | AC-001..005 | design from §12.9 | High (location), n/a (new code) | 1 | DIRECT_EDIT_CANDIDATE |
| `src/ccp_ecu.py` | `CCP_COMMAND_TABLE` l.259–267 (comment l.259 "exactly the six…") | Register `0x0F → ccp_cmd_short_up`; update comment | AC-001 | opened | High | 1 | DIRECT_EDIT_CANDIDATE |
| `src/ccp_ecu.py` | `ccp_dispatch` l.270–296 | Table lookup; unknown → 0x30; not-connected → None. **No edit needed** (generic) | AC-001/008 | opened | High | 2 | DEPENDENCY_CONTEXT |
| `src/ccp_ecu.py` | module docstring l.1–6 | Names six commands | AC-007 | opened | High | 3 | DIRECT_EDIT_CANDIDATE (docs) |
| `src/ccp_ecu.py` | `ccp_process` l.350, `ccp_background` l.370 | One CRO per pass; DTO stored in `tx_pending` | — | opened | High | 4 | NO_CHANGE |
| `src/cmds.json` | `"UPLOAD"` l.30–35, `"commands"` object | Add `"SHORT_UP": {"code": "0x0F", params size@2 (default 1), ext@3 (default 0), address@4 size 4 big-endian}`; optionally a `short_upload` sequence in `"sequences"` (l.51–) | AC-006 | opened; `load_commands` requires offset ≥2, offset+size ≤8 (ccp_tester.py l.35–66) | High | 1 | DIRECT_EDIT_CANDIDATE |
| `src/ccp_tester.py` | module docstring l.1–11; `load_commands` l.35; `CcpTester.encode_command` l.92–112 | Data-driven; supports new command without code change. Only docstring wording lists six | AC-006/007 | opened | High | 3 | DEPENDENCY_CONTEXT (+ optional docstring edit) |
| `src/readme.md` | l.3, l.56 | "six commands" text | AC-007 | grep | High | 4 | DIRECT_EDIT_CANDIDATE (docs) |
| `test/ccp_unittests.json` | `CCP_UT_055` (`"id"` at l.524, raw `[15,2,…]` at l.531) | Expects 0x30 for 0x0F → **must change** | AC-008 | opened | High | 1 | DIRECT_EDIT_CANDIDATE |
| `test/ccp_unittests.json` | tests `CCP_UT_036`–`CCP_UT_044` (UPLOAD, ≈ l.350–420), `CCP_UT_061` l.605 | Templates for new SHORT_UP cases; 061 untouched | AC-006 | opened | High | 1 | TEST_CONTEXT (+ new cases appended) |
| `test/ccp_ut.py` | `StepRunner.build` l.150, `match_dto` l.123–138, `run_suite` l.207 | Handles `cmd`/`raw`/`expect_cro`/`burst`; no command list | AC-006 | grep | High | 3 | TEST_CONTEXT (NO_CHANGE) |
| `test/ccp_ut_wb.py` | `WhiteBoxBase` l.27–42 (`setUp`, `fake_read`), test classes l.45, 92, 105 | Mock HAL base; optional new W12 can import `ccp_ecu` directly | AC-004/006 | opened | High | 3 | TEST_CONTEXT (+ optional new test) |
| `docs/unittest_spec/ccp_unittests.md` | macros l.17–26; `CCP_UT_055` l.120; §2.5 UPLOAD l.87–99; §4 coverage l.150–183; §5 l.185–189 | Spec to update before executable tests | AC-006/007 | opened | High | 1 | DIRECT_EDIT_CANDIDATE |
| `docs/sdd/CCP_sdd_ecu_python.md` | sections listed in `affected-artifacts.md` | Design authority to update first | AC-001..007 | opened | High | 1 | DIRECT_EDIT_CANDIDATE |

## 2. Call/dependency graph (textual)

`ccp_background` → `ccp_receive` (only CAN ID 0x210, len 8 → `cro_queue`) → `ccp_process` → `ccp_dispatch(cro)`:
`len != 8` → None; `cro[0]==0x01` → `ccp_cmd_connect`; not connected → None; else `CCP_COMMAND_TABLE.get(cro[0])` → handler or CRM(0x30).
**Today `0x0F` is absent from the table → 0x30.** After the change `ccp_cmd_short_up(cro)`:
`ccp_unpack_u32` (addr) → size check (1..`CCP_MAX_BLOCK`) → `ccp_check_memory_access(ext, addr, size, False)` → `ccp_build_crm(0x00, cro[1], list(ccp_memory[addr:addr+size]))`. Reads `ccp_memory`, `CCP_MEM_MAP`; **writes nothing** (no `ccp_mta`, no `ccp_memory`, no `ccp_connected`).

Decode details to implement (all spec/SDD-derived, not from code): CRO `[0x0F, CTR, size, ext, a3, a2, a1, a0]`; address big-endian (SDD AS-2; spec example `0x12345678` → bytes `12 34 56 78`).

## 3. Tests and coverage vs. acceptance criteria

* Existing: black-box 62 (ids 001–062) + white-box 11 (W01–W11); no SHORT_UP coverage; `CCP_UT_055` asserts the old behavior for 0x0F.
* Runner commands (from `test/readme.md`, verified working): `python test/ccp_ut.py test/ccp_unittests.json [--backend inprocess] [--filter TEXT]`, `python test/ccp_ut_wb.py`. Not pytest.
* New coverage required for AC-006: valid sizes 1 and 5 (and 2–4), data content, sizes 0/6/255, unmapped address, run past end of memory, ext ≠ 0, ROM and ROM/RAM boundary, no-wrap at 0xFFFFFFFF, MTA0 defined/undefined preserved, error leaves MTA0 intact, CTR echo, not-connected → no response, state unchanged (repeatable read), tester encoding of the §12.9 example.

## 4. Proposed edit targets vs. context-only

* **Edit targets:** `src/ccp_ecu.py` (constant, new handler, table, docstring/comment), `src/cmds.json`, `test/ccp_unittests.json`, plus docs (`docs/sdd/*`, `docs/unittest_spec/*`, readmes).
* **Context only:** `ccp_dispatch`, `ccp_build_crm`, `ccp_check_memory_access`, `ccp_unpack_u32`, `ccp_cmd_upload`, `ccp_cmd_set_mta`, `ccp_tester.py` logic, `ccp_ut.py`, `can_hal.py`, `ccp_ipc.py`.

## 5. Suggested reading order for APPLY

1. SDD `SW_SDD_20`, `SW_SDD_22`, `SW_SDD_24`, `SW_SDD_25`, AS-2/5/7/8/10/11/12 (after the SDD update).
2. `src/ccp_ecu.py` l.1–50, l.84–120, l.207–231, l.259–296.
3. `src/cmds.json` (UPLOAD entry as template).
4. `docs/unittest_spec/ccp_unittests.md` §2.5 and §4; `test/ccp_unittests.json` tests 036–044, 055.

## 6. Gaps, ambiguities and stale-context risks

* **0x33 ACCESS_DENIED** for "upload of classified data" (§16.1 p.48): no classified/read-protected region exists in `CCP_MEM_MAP`, so 0x33 is never produced for SHORT_UP (see impact-analysis Q5).
* Check order and codes for size/address errors all map to 0x32, so order is not observable.
* Hidden coupling: `CCP_UT_055`; SDD text "exactly six" in several places (SW_SDD_24, 32, 33, AS-10, §1).
* `ccp_memory` is a Python `bytearray`; a slice beyond the array would silently shorten data, so the map check **must** precede the slice (it does in the pattern above).
* Line numbers go stale after any SDD/code edit; re-locate by symbol.
