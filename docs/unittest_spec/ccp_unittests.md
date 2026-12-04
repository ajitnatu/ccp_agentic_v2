# CCP ECU (Python 3) — Unit Test Specification

| Item | Value |
|---|---|
| Document | `docs/unittest_spec/ccp_unittests.md` |
| Component under test | ECU-side CCP 2.1 implementation (`src/ccp_ecu.py`, design `SW_SDD_1` – `SW_SDD_46`) |
| Normative protocol source | `spec/ccp211_une.pdf` (CCP 2.1, 18-Feb-1999). `CCP p.N` = printed page N (PDF page N+3) |
| Approved design | `docs/sdd/CCP_sdd_ecu_python.md` (baseline: `CONNECT`, `GET_CCP_VERSION`, `SET_MTA`, `DNLOAD`, `UPLOAD`, `DISCONNECT`) |
| Guidelines | `guidelines/testgen_guidelines.md` |
| Executable artifacts | `test/ccp_ut.py` (runner), `test/ccp_unittests.json` (case data), `test/readme.md` |

## History

| Date | Change |
|---|---|
| 2026-12-04 | Initial CREATE of the unit-test specification for the six-command baseline. Authored from the CCP specification and the SDD only; `src/` was **not** consulted. |

## 1. Authority, scope and method

* **Authority order:** CCP 2.1 for protocol behavior → SDD for the ECU subset, placeholders (`ASM-n`) and ambiguity
  resolutions (`RA-n`) → this document. Expected values that come from an SDD assumption (not from the CCP text) are
  tagged **[ASM-n]** in the case; they are *design-defined*, not CCP-normative.
* **In scope:** every requirement `SW_SDD_1` – `SW_SDD_46`. Out-of-scope CCP commands (SDD §1.2) are tested only for
  the specified `0x30` / ignore behavior (`SW_SDD_42`, `SW_SDD_43`).
* **Not testable by unit tests:** `SW_SDD_45` (5 ms platform call period) and the time-out figures of CCP §10 (see
  `CCP_UT_102`); `ASM-18` (single-threaded runtime).
* **Test levels:**
  * **BB** – *frame level*: only CRO frames on CAN ID `CCP_CRO_CAN_ID` and DTO frames on `CCP_DTO_CAN_ID` are used
    (the interface the CCP master sees). A case is BB when no step needs ECU internals.
  * **WB** – *module level*: the case needs direct access to the SDD-defined globals (`ccp_state`, `ccp_mta`,
    `ccp_diag`, `cro_queue`, `ccp_pending_dto*`, `CMD_HANDLERS`), to SDD functions, to HAL substitution
    (`hal_can_read`/`hal_can_write`, SDD §2.3) or to a non-default configuration. If the executable harness cannot
    provide this, the case is reported **BLOCKED**, never silently dropped.

## 2. Conventions

### 2.1 Default configuration (SDD `SW_SDD_6`, `SW_SDD_7`; placeholders ASM-1..4)

`CCP_CRO_CAN_ID = 0x0210`, `CCP_DTO_CAN_ID = 0x0211`, `CCP_STATION_ADDRESS = 0x0200`, `CCP_BYTE_ORDER = "big"`,
`CCP_CRO_QUEUE_DEPTH = 16`, `CCP_TX_MAX_ATTEMPTS = 3`.

| Region | ext | base | last address | R | W |
|---|---|---|---|---|---|
| RAM | `0x00` | `0x20000000` | `0x20000FFF` | yes | yes |
| ROM | `0x00` | `0x08000000` | `0x08000FFF` | yes | no |
| Classified | `0x00` | `0x30000000` | `0x300000FF` | no | no |

Memory is zero-filled by `ccp_init`.

### 2.2 Frame notation

Frames are 8 hex bytes. `CTR` values are chosen per step and must be echoed in the DTO at byte 2.

| Macro | Meaning |
|---|---|
| `INIT` | Fresh ECU after `ccp_init()` with the default configuration: `DISCONNECTED`, MTAs unset, memory zero, queue empty, no pending DTO, `ccp_diag` all 0. |
| `CONN(c)` | CRO `01 c 00 02 00 00 00 00` → expects `ACK(c)`. |
| `ACK(c)` | DTO `FF 00 c 00 00 00 00 00` (CCP p.8 ACK; bytes 3..7 are don't-care in CCP, transmitted as `00` per **[ASM-6]**). |
| `ERR(e,c)` | DTO `FF e c 00 00 00 00 00` (SDD `SW_SDD_44`). |
| `NONE` | No DTO is transmitted for the CRO (harness waits at least the harness response time-out). |
| `MTA0(a)` | CRO `02 c 00 00 A3 A2 A1 A0` (a = `A3A2A1A0`, big-endian **[ASM-3]**) → `ACK(c)`. `MTA0x(e,a)` uses extension `e`. `MTA1(a)` uses MTA number `01`. |
| `DN(c,n,d…)` | CRO `03 c n d0..d4` (unused data bytes are `00` unless stated). |
| `UP(c,n)` | CRO `04 c n 00 00 00 00 00`. Positive DTO `FF 00 c d0..d(n-1)` + `00` padding **[ASM-6]**. |
| `FILL(a,bytes)` | `MTA0(a)` followed by `DN` blocks of ≤ 5 bytes covering `bytes`; afterwards MTA0 = `a + len(bytes)`. |
| `ARMED` | `FILL(0x20000600, 01 02 03 … 0F)` then `MTA0(0x20000600)`. A later `UP(·,5)` must return `01 02 03 04 05` iff neither memory nor MTA0 was altered by the preceding failing command(s). |
| `EDGE_ROM` | `MTA0(0x08000FFE)`. After a failing command, `UP(·,2)` → ACK iff MTA0 was unchanged (a moved MTA0 would be outside ROM → `0x32`). |
| `DISC_T` / `DISC_E` | CRO `07 c 00 00 00 02 00 00` (temporary) / `07 c 01 00 00 02 00 00` (end of session) → `ACK(c)`. |

### 2.3 Isolation and teardown (applies to **every** case)

Each case starts with `INIT` and performs no reliance on earlier cases. **Teardown:** the ECU process/module is
re-initialized (or terminated) by the harness, discarding all state, and any substituted HAL / non-default
configuration is restored. Cases therefore have no case-specific teardown unless stated.

### 2.4 Requirement references

`SW_SDD_n` as in the SDD; CCP references as section/printed page. Case-to-requirement coverage is summarized in §13.

---

## 3. Initialization and session reset (`SW_SDD_8`, `SW_SDD_10`–`SW_SDD_12`, `SW_SDD_16`, `SW_SDD_18`, `SW_SDD_19`)

| ID | Lvl | Title | SDD | CCP | Setup | Stimulus | Expected |
|---|---|---|---|---|---|---|---|
| CCP_UT_001 | WB | `ccp_init` default configuration | 6, 7, 9–16, 18 | §12.15 p.30 | Substitute `hal_can_write` with a recorder. | Call `ccp_init()`. | Returns `True`. `ccp_state == DISCONNECTED (0)`; `ccp_mta == [None, None]`; `cro_queue == []`; `ccp_pending_dto is None`; `ccp_pending_dto_attempts == 0`; all `ccp_diag` counters (`rx_discarded`, `queue_overflow`, `tx_dropped`, `ignored_not_connected`) are 0; `ccp_mem_map` has the 3 regions of §2.1 with `len(data) == size` and all-zero data; recorder saw **no** frame. |
| CCP_UT_002 | WB | `ccp_init` rejects invalid configuration | 6, 7, 18 | — | One variant per row, each started from the default config with a single change. | Call `ccp_init()`. | Returns `False`, does not raise; afterwards `ccp_state == DISCONNECTED` and `cro_queue == []`. Variants: (a) `CCP_DTO_CAN_ID == CCP_CRO_CAN_ID`; (b) `CCP_CRO_CAN_ID = 0x800`; (c) `CCP_DTO_CAN_ID = -1`; (d) `CCP_STATION_ADDRESS = 0x10000`; (e) `CCP_STATION_ADDRESS = -1`; (f) `CCP_BYTE_ORDER = "middle"`; (g) `CCP_CRO_QUEUE_DEPTH = 0`; (h) `CCP_TX_MAX_ATTEMPTS = 0`; (i) two overlapping regions with equal extension; (j) a region with `size = 0`; (k) a region with `base + size - 1 > 0xFFFFFFFF`; (l) a region with extension 256. |
| CCP_UT_003 | WB | `ccp_init` accepts boundary-valid configuration | 6, 7, 18 | — | Variants from default config. | Call `ccp_init()`. | Returns `True` for each: (a) CAN IDs `0x000` and `0x7FF`; (b) station `0x0000` and `0xFFFF`; (c) `CCP_BYTE_ORDER = "little"`; (d) queue depth 1; (e) tx attempts 1; (f) regions with equal base but different extensions; (g) a region ending exactly at `0xFFFFFFFF`. |
| CCP_UT_004 | WB | Re-initialization clears all state | 8, 10–16, 18, 19 | §12.15 p.30 | `INIT`; `CONN`; `MTA0(0x20000010)`; `DN(·,2,AA,BB)`; make `ccp_diag["rx_discarded"]`, `queue_overflow` ≥ 1 by direct field writes or stimuli; set `ccp_pending_dto` to a dummy 8-byte list. | Call `ccp_init()` again. | Returns `True`; state/MTAs/queue/pending/attempts/diag exactly as in `CCP_UT_001`; memory at `0x20000010` is `00 00`. |
| CCP_UT_005 | WB | `ccp_reset_session` scope | 10, 11, 12, 13, 14, 16, 19 | §12.15 p.30 | `INIT`; `CONN`; `MTA0(0x20000020)`; `DN(·,1,5A)`; put one CRO in `cro_queue`; set `ccp_pending_dto` to a dummy DTO, `ccp_diag["tx_dropped"] = 2`. | Call `ccp_reset_session()`. | `ccp_state == DISCONNECTED`; `ccp_mta == [None, None]`; memory byte at `0x20000020` still `5A`; `cro_queue`, `ccp_pending_dto`, `ccp_diag` unchanged. |

---

## 4. CONNECT (`SW_SDD_2`, `SW_SDD_8`, `SW_SDD_10`, `SW_SDD_25`, `SW_SDD_35`, `SW_SDD_42`; CCP §12.1 p.15)

| ID | Lvl | Title | SDD | CCP | Setup | Stimulus | Expected |
|---|---|---|---|---|---|---|---|
| CCP_UT_006 | BB | CONNECT nominal (spec example) | 2, 3, 35 | §12.1 p.15 | `INIT` | CRO `01 45 00 02 00 00 00 00` | DTO `FF 00 45 00 00 00 00 00`. Afterwards `GET_CCP_VERSION` is answered (state CONNECTED). |
| CCP_UT_007 | BB | CONNECT ignores bytes 4..7 | 35 | §12.1 p.15 ("4..7 don't care") | `INIT` | CRO `01 46 00 02 FF A5 5A 01` | DTO `FF 00 46 00 00 00 00 00`. |
| CCP_UT_008 | BB | CONNECT command-counter boundaries | 26, 35 | §12.1 p.15 | `INIT` per variant | CTR `00`, then CTR `FF` (CRO `01 c 00 02 00 00 00 00`). | `ACK(00)`; `ACK(FF)`. |
| CCP_UT_009 | BB | CONNECT to an already connected station is acknowledged; session data retained | 35 | §12.1 p.15 ("acknowledged") | `INIT`; `CONN(1)`; `ARMED` | `CONN(2)`; then `UP(3,5)` | `ACK(2)`; `FF 00 03 01 02 03 04 05` (MTA0 not reset). |
| CCP_UT_010 | BB | CONNECT with wrong station while `DISCONNECTED` | 35, 42, RA-1 | §12.1 p.15 | `INIT` | CRO `01 01 01 02 00 00 00 00` (station `0x0201`), then CRO `1B 02 02 01 00 00 00 00` | `NONE` for both; ECU remains not connected (the second CRO is ignored). |
| CCP_UT_011 | BB | CONNECT with wrong station while `CONNECTED` → temporary disconnect | 35, 42 | §12.1 p.15 ("temporarily disconnects the active station") **[ASM-10, ASM-11]** | `INIT`; `CONN(1)` | CRO `01 02 00 03 00 00 00 00` (station `0x0300`); then `GET_CCP_VERSION` `1B 03 02 01 00 00 00 00` | First: `NONE`; second: `NONE`. Then `CONN(4)` → `ACK(4)` and `GET_CCP_VERSION` is answered again. (WB add-on: after the mismatching CONNECT `ccp_state == TEMP_DISCONNECTED`.) |
| CCP_UT_012 | BB | Station address is little-endian | 35 | §12.1 p.15 ("Intel format, low byte first") | `INIT` per variant | (a) CRO `01 01 02 00 00 00 00 00` (= `0x0002`); (b) CRO `01 02 00 02 …` (= `0x0200`) | (a) `NONE`; (b) `ACK(2)`. |
| CCP_UT_013 | BB | CONNECT resumes a temporarily disconnected session | 8, 35, 40 | §12.1, §12.15 p.30 | `INIT`; `CONN(1)`; `ARMED`; `DISC_T` | `CONN(5)`; `UP(6,5)` | `ACK(5)`; `FF 00 06 01 02 03 04 05` (MTA0 retained). |
| CCP_UT_014 | BB | CONNECT after end of session starts with cleared MTAs | 8, 19, 35, 40 | §12.15 p.30 | `INIT`; `CONN(1)`; `ARMED`; `DISC_E` | `CONN(5)`; `UP(6,1)` | `ACK(5)`; `ERR(32,6)` (MTA0 unset **[ASM-13]**). |

---

## 5. GET_CCP_VERSION (`SW_SDD_1`, `SW_SDD_2`, `SW_SDD_25`, `SW_SDD_36`; CCP §12.28 p.43, §8–§9 p.12)

| ID | Lvl | Title | SDD | CCP | Setup | Stimulus | Expected |
|---|---|---|---|---|---|---|---|
| CCP_UT_015 | BB | GET_CCP_VERSION nominal (spec example) | 1, 36 | §12.28 p.43 | `INIT`; `CONN(1)` | CRO `1B 27 02 01 00 00 00 00` | DTO `FF 00 27 02 01 00 00 00` (CCP: main 2, release 1; byte 5..7 padding **[ASM-6]**). |
| CCP_UT_016 | BB | Desired version does not alter the reply | 36 | §12.28 p.43 **[ASM-12]** | `INIT`; `CONN(1)` | Desired main/release `(01,00)`, `(02,00)`, `(03,05)`, `(FF,FF)`, `(00,00)` with CTR `10..14`. | Each: `FF 00 c 02 01 00 00 00`. |
| CCP_UT_017 | BB | GET_CCP_VERSION has no side effects | 36 | §12.28 p.43 | `INIT`; `CONN(1)`; `ARMED` | `GET_CCP_VERSION` (CTR `FF`), then `UP(·,5)` | `FF 00 FF 02 01 00 00 00`; `UP` returns `01 02 03 04 05`. |
| CCP_UT_018 | BB | GET_CCP_VERSION is ignored while not connected | 25, 36, 42 | §12.1 p.15 | (a) `INIT`; (b) `INIT`, `CONN`, `DISC_T`; (c) `INIT`, `CONN`, `DISC_E` | CRO `1B 27 02 01 00 00 00 00` | `NONE` in all three. |

---

## 6. SET_MTA (`SW_SDD_2`, `SW_SDD_7`, `SW_SDD_11`, `SW_SDD_30`, `SW_SDD_31`, `SW_SDD_37`; CCP §12.5 p.20, §16.1 p.48)

| ID | Lvl | Title | SDD | CCP | Setup | Stimulus | Expected |
|---|---|---|---|---|---|---|---|
| CCP_UT_019 | BB | SET_MTA MTA0 in RAM | 37 | §12.5 p.20 | `INIT`; `CONN(1)` | CRO `02 23 00 00 20 00 00 10` (MTA0, ext `00`, `0x20000010`); `DN(24,1,7E)`; `MTA0(0x20000010)`; `UP(25,1)` | `FF 00 23 00 00 00 00 00`; `FF 00 24 00 20 00 00 11`; `ACK`; `FF 00 25 7E 00 00 00 00`. |
| CCP_UT_020 | BB/WB | SET_MTA MTA1 accepted and independent of MTA0 | 11, 37 | §12.5 p.20 | `INIT`; `CONN(1)`; `ARMED` | `MTA1(0x20000800)` (CRO `02 c 01 00 20 00 08 00`); then `UP(·,5)` | `ACK`; `UP` → `01 02 03 04 05` (MTA0 untouched). WB add-on: `ccp_mta == [(0,0x20000600), (0,0x20000800)]` (MTA0 value as left by `ARMED`). |
| CCP_UT_021 | BB | Invalid MTA number | 37, 44 | §12.5 p.20 ("0, 1"), §16.1 p.48 | `INIT`; `CONN(1)`; `ARMED` | CRO `02 c N 00 20 00 00 10` for `N = 02, 03, 80, FF` | `ERR(32,c)` each; then `UP(·,5)` → `01 02 03 04 05` (MTA0 unchanged). |
| CCP_UT_022 | BB | Unmapped address extension | 37 | §16.1 p.48 ("illegal address ext.") | `INIT`; `CONN(1)`; `ARMED` | `MTA0x(01,0x20000000)`, `MTA0x(FF,0x20000000)`, `MTA0x(02,0x08000000)` | `ERR(32,c)` each; MTA0 unchanged (`UP` → `01 02 03 04 05`). |
| CCP_UT_023 | BB | Unmapped address | 31, 37 | §16.1 p.48 ("illegal base address") | `INIT`; `CONN(1)`; `ARMED` | `MTA0` to `0x00000000`, `0x10000000`, `0x7FFFFFFF`, `0xFFFFFFFF` | `ERR(32,c)` each; MTA0 unchanged. |
| CCP_UT_024 | BB | Region boundary addresses accepted | 7, 31, 37 | §12.5 p.20 | `INIT`; `CONN(1)` | `MTA0` to `0x20000000`, `0x20000FFF`, `0x08000000`, `0x08000FFF` | `ACK(c)` each. |
| CCP_UT_025 | BB | Addresses immediately outside regions rejected | 31, 37 | §16.1 p.48 | `INIT`; `CONN(1)` | `MTA0` to `0x1FFFFFFF`, `0x20001000`, `0x07FFFFFF`, `0x08001000` | `ERR(32,c)` each. |
| CCP_UT_026 | BB | Classified region cannot be selected as MTA | 7, 37 | §16.1 p.48 ("attempted read of classified data") | `INIT`; `CONN(1)`; `ARMED` | `MTA0` to `0x30000000`, `0x30000080`, `0x300000FF` | `ERR(33,c)` each; MTA0 unchanged. `0x30000100` → `ERR(32,c)` (outside). |
| CCP_UT_027 | BB | SET_MTA address is big-endian | 30, 37 | §12.5 p.20 example **[ASM-3]** | `INIT`; `CONN(1)` | `MTA0` CRO `02 c 00 00 20 00 01 00`; `DN(·,1,11)` | `ACK`; DNLOAD DTO bytes 3..7 = `00 20 00 01 01` (address `0x20000100` + 1). A byte-reversed decode (`0x00010020`) would have been unmapped → `ERR(32)`. |
| CCP_UT_028 | BB | Repeated SET_MTA re-targets MTA0 | 37 | §12.5 p.20 | `INIT`; `CONN(1)` | `MTA0(0x20000100)`; `DN(·,1,AA)`; `MTA0(0x20000100)`; `DN(·,1,BB)`; `MTA0(0x20000100)`; `UP(·,1)` | Both DNLOAD DTOs report address `0x20000101`; `UP` → `BB` (second SET_MTA restarted at the same address). |
| CCP_UT_029 | BB | SET_MTA while not connected is ignored | 37, 42 | §12.1 p.15 | `INIT` | CRO `02 c 00 00 20 00 00 10`; then `CONN`; `UP(·,1)` | `NONE`; after `CONN` the `UP` → `ERR(32)` (MTA0 never set). |

---

## 7. DNLOAD (`SW_SDD_2`, `SW_SDD_5`, `SW_SDD_11`, `SW_SDD_29`, `SW_SDD_31`–`SW_SDD_34`, `SW_SDD_38`; CCP §12.6 p.21, §14.2 p.45, §16.1 p.48)

| ID | Lvl | Title | SDD | CCP | Setup | Stimulus | Expected |
|---|---|---|---|---|---|---|---|
| CCP_UT_030 | BB | DNLOAD 5 bytes, MTA0 post-increment, read-back | 29, 33, 34, 38 | §12.6 p.21 | `INIT`; `CONN(1)`; `MTA0(0x20000100)` | CRO `03 10 05 10 11 12 13 14`; then `MTA0(0x20000100)`; `UP(·,5)` | DTO `FF 00 10 00 20 00 01 05` (ext `00`, address `0x20000105`); `UP` → `10 11 12 13 14`. |
| CCP_UT_031 | WB | DNLOAD CCP spec example addresses (ext `02`, `0x34002000`) | 7, 29, 38 | §12.6 p.21 example, §12.5 p.20 | Non-default memory map with an additional writable+readable region `(ext 02, base 0x34002000, size 0x100)`; `INIT`; `CONN(1)` | `MTA0x(02,0x34002000)` (CRO `02 23 00 02 34 00 20 00`); CRO `03 23 05 10 11 12 13 14` | `ACK(23)`; DTO `FF 00 23 02 34 00 20 05`. (SDD §7 states this configuration is a test-configuration choice.) |
| CCP_UT_032 | BB | DNLOAD partial blocks write exactly `size` bytes | 34, 38 | §12.6 p.21 | `INIT`; `CONN(1)`; per `n ∈ {1,2,3,4}` a fresh `INIT`/`CONN`; `MTA0(0x20000200)` | CRO `03 c n AA BB CC DD EE`; `MTA0(0x20000200)`; `UP(·,5)` | DTO address bytes 4..7 = `0x20000200 + n` (e.g. `n=3` → `FF 00 c 00 20 00 02 03`); `UP` → first `n` bytes of `AA BB CC DD EE` followed by `00`s. |
| CCP_UT_033 | BB | DNLOAD data extremes | 34, 38 | §12.6 p.21 | `INIT`; `CONN(1)`; `MTA0(0x20000280)` | `DN(·,5,00 00 00 00 00)`; `DN(·,5,FF FF FF FF FF)`; `MTA0(0x20000280)`; `UP(·,5)`; `UP(·,5)` | DNLOAD DTO addresses `0x20000285`, `0x2000028A`; uploads: `00 00 00 00 00`, `FF FF FF FF FF`. |
| CCP_UT_034 | BB | Consecutive DNLOADs accumulate the MTA0 offset | 38 | §12.6 p.21 | `INIT`; `CONN(1)`; `MTA0(0x20000300)` | `DN(·,5,01..05)`, `DN(·,5,06..0A)`, `DN(·,3,0B 0C 0D)`; `MTA0(0x20000300)`; `UP(·,5)` ×2, `UP(·,3)` | DTO addresses `0x20000305`, `0x2000030A`, `0x2000030D`; uploads `01 02 03 04 05`, `06 07 08 09 0A`, `0B 0C 0D`. |
| CCP_UT_035 | BB | DNLOAD size 0 rejected | 38, 44 | §16.1 p.48 **[ASM-13, RA-5]** | `INIT`; `CONN(1)`; `ARMED` | CRO `03 c 00 11 22 33 44 55` | `ERR(32,c)`; then `UP(·,5)` → `01 02 03 04 05` (memory and MTA0 unchanged). |
| CCP_UT_036 | BB | DNLOAD size > 5 rejected | 5, 38, 44 | §12.6 p.21 ("up to 5"), §16.1 p.48 ("data block size >5") | `INIT`; `CONN(1)`; `ARMED` | CRO `03 c N 11 22 33 44 55` for `N = 06, 07, 80, FF` | `ERR(32,c)` each; `UP(·,5)` → `01 02 03 04 05`. |
| CCP_UT_037 | BB | DNLOAD without a prior SET_MTA | 38 | **[ASM-13, RA-6]** | `INIT`; `CONN(1)` | `DN(c,1,55)` | `ERR(32,c)`; a following `MTA0(0x20000000)`, `UP(·,1)` returns `00`. |
| CCP_UT_038 | BB | DNLOAD to ROM denied | 7, 32, 38, 44 | §16.1 p.48 ("write attempt to ROM") | `INIT`; `CONN(1)`; `EDGE_ROM` | `DN(c,2,AA BB)` | `ERR(33,c)`; then `UP(·,2)` → `FF 00 c' 00 00 00 00 00` (ROM unchanged, MTA0 unchanged, since a moved MTA0 would give `ERR(32)`). Second variant: `MTA0(0x08000000)`, `DN(·,5,…)` → `ERR(33)`, `UP(·,5)` → all zero. |
| CCP_UT_039 | BB | DNLOAD range crossing the end of RAM rejected | 32, 38 | §16.1 p.48 | `INIT`; `CONN(1)`; `MTA0(0x20000FFE)` | `DN(c,3,A1 A2 A3)`; then `UP(·,2)` | `ERR(32,c)`; `UP(·,2)` → `00 00` (no byte written, MTA0 unchanged: still ACK rather than range error). |
| CCP_UT_040 | BB | DNLOAD ending exactly at the end of RAM; next block rejected | 32, 38 | §12.6 p.21 | `INIT`; `CONN(1)`; `MTA0(0x20000FFE)` | `DN(c,2,A1 A2)`; `DN(c2,1,A3)` | First: `FF 00 c 00 20 00 10 00` (MTA0 post-incremented to `0x20001000`, which is legal to *report*); second: `ERR(32,c2)`. Then `MTA0(0x20000FFE)`; `UP(·,2)` → `A1 A2`. |
| CCP_UT_041 | BB | DNLOAD uses MTA0 and not MTA1 | 11, 38 | §12.5 p.20 | `INIT`; `CONN(1)`; `MTA0(0x20000400)`; `MTA1(0x20000500)` | `DN(·,1,9C)`; `MTA0(0x20000400)`; `UP(·,1)`; `MTA0(0x20000500)`; `UP(·,1)` | DNLOAD DTO address `0x20000401`; `UP` at `0x20000400` → `9C`; `UP` at `0x20000500` → `00`. |
| CCP_UT_042 | BB | DNLOAD while not connected is ignored | 38, 42 | §12.1 p.15 | `INIT` (`CONN` not sent); then `CONN`; `MTA0(0x20000000)`; `UP(·,1)` | CRO `03 c 01 99 00 00 00 00` (before `CONN`) | `NONE`; after `CONN`, memory `0x20000000` reads `00`. (Also for `TEMP_DISCONNECTED`: `INIT`, `CONN`, `MTA0`, `DISC_T`, DNLOAD → `NONE`, then `CONN` → `UP` shows no write.) |
| CCP_UT_043 | WB | DNLOAD to a non-writable, non-readable region (forced MTA0) | 32, 38 | §16.1 p.48 | `INIT`; `CONN`; set `ccp_mta[0] = (0, 0x30000000)` directly | Dispatch CRO `03 c 01 99 00 00 00 00` | `ERR(33,c)`; `ccp_mta[0] == (0,0x30000000)`; classified data unchanged. |
| CCP_UT_044 | WB | DNLOAD with forced MTA0 outside any region | 32, 38 | §16.1 p.48 | `INIT`; `CONN`; set `ccp_mta[0] = (0, 0x50000000)` | Dispatch `DN(c,1,99)` | `ERR(32,c)`; `ccp_mta[0]` unchanged. |

---

## 8. UPLOAD (`SW_SDD_2`, `SW_SDD_5`, `SW_SDD_11`, `SW_SDD_31`–`SW_SDD_33`, `SW_SDD_39`; CCP §12.8 p.23, §14.3 p.45, §16.1 p.48)

| ID | Lvl | Title | SDD | CCP | Setup | Stimulus | Expected |
|---|---|---|---|---|---|---|---|
| CCP_UT_045 | BB | UPLOAD 4 bytes (spec example) | 26, 39 | §12.8 p.23 | `INIT`; `CONN(1)`; `FILL(0x20000100, 10 11 12 13)`; `MTA0(0x20000100)` | CRO `04 23 04 00 00 00 00 00` | DTO `FF 00 23 10 11 12 13 00` (byte 7 padding **[ASM-6]**). |
| CCP_UT_046 | BB | UPLOAD sizes 1..5 | 39 | §12.8 p.23 | `INIT`; `CONN(1)`; `FILL(0x20000100, 11 22 33 44 55)`; per `n`: `MTA0(0x20000100)` | `UP(c,n)` for `n = 1..5` | `FF 00 c` + first `n` bytes of `11 22 33 44 55` + `00` padding to byte 7. |
| CCP_UT_047 | BB | UPLOAD post-increments MTA0 (new MTA not reported) | 39 | §12.8 p.23 | `INIT`; `CONN(1)`; `FILL(0x20000100, 01..0A)`; `MTA0(0x20000100)` | `UP(·,3)`, `UP(·,3)`, `UP(·,4)` | `01 02 03`, `04 05 06`, `07 08 09 0A` (each followed by `00` padding). |
| CCP_UT_048 | BB | UPLOAD size 0 rejected | 39, 44 | §16.1 p.48 **[ASM-13]** | `INIT`; `CONN(1)`; `ARMED` | `UP(c,0)` | `ERR(32,c)`; next `UP(·,5)` → `01 02 03 04 05` (MTA0 unchanged). |
| CCP_UT_049 | BB | UPLOAD size > 5 rejected | 5, 39, 44 | §12.8 p.23, §16.1 p.48 | `INIT`; `CONN(1)`; `ARMED` | `UP(c,N)` for `N = 06, 07, 80, FF` | `ERR(32,c)` each; MTA0 unchanged. |
| CCP_UT_050 | BB | UPLOAD without a prior SET_MTA | 39 | **[ASM-13, RA-6]** | `INIT`; `CONN(1)` | `UP(c,1)` | `ERR(32,c)`. |
| CCP_UT_051 | BB | UPLOAD range crossing the end of RAM rejected | 32, 39 | §16.1 p.48 | `INIT`; `CONN(1)`; `FILL(0x20000FFE, A1 A2)`; `MTA0(0x20000FFE)` | `UP(c,3)`; then `UP(c2,2)` | `ERR(32,c)`; `FF 00 c2 A1 A2 00 00 00` (MTA0 unchanged after the failure). |
| CCP_UT_052 | BB | UPLOAD ending exactly at the end of RAM; next read rejected | 32, 39 | §12.8 p.23 | `INIT`; `CONN(1)`; `FILL(0x20000FFF, 5E)`; `MTA0(0x20000FFF)` | `UP(c,1)`; `UP(c2,1)` | `FF 00 c 5E 00 00 00 00`; `ERR(32,c2)` (MTA0 now `0x20001000`). |
| CCP_UT_053 | BB | UPLOAD from ROM (readable) | 7, 32, 39 | §12.8 p.23 | `INIT`; `CONN(1)`; `MTA0(0x08000000)` | `UP(c,5)`; then `MTA0(0x08000FFF)`, `UP(c2,1)`, `UP(c3,1)` | `ACK` with data `00 00 00 00 00` (ROM is zero-filled by `ccp_init`); `FF 00 c2 00 …`; `ERR(32,c3)`. |
| CCP_UT_054 | WB | UPLOAD from a non-readable region (forced MTA0) | 32, 39 | §16.1 p.48 ("upload of classified data") | `INIT`; `CONN`; set `ccp_mta[0] = (0, 0x30000000)` | Dispatch `UP(c,1)` | `ERR(33,c)`; `ccp_mta[0]` unchanged. |
| CCP_UT_055 | WB | UPLOAD with forced MTA0 outside any region | 32, 39 | §16.1 p.48 | `INIT`; `CONN`; set `ccp_mta[0] = (0, 0x50000000)` | Dispatch `UP(c,1)` | `ERR(32,c)`; `ccp_mta[0]` unchanged. |
| CCP_UT_056 | BB | UPLOAD ignores CRO bytes 3..7 | 39 | §12.8 p.23 | `INIT`; `CONN(1)`; `FILL(0x20000100, 11 22 33)`; `MTA0(0x20000100)` | CRO `04 c 03 FF FF FF FF FF` | `FF 00 c 11 22 33 00 00`. |
| CCP_UT_057 | BB | UPLOAD uses MTA0 and not MTA1 | 11, 39 | §12.5 p.20 | `INIT`; `CONN(1)`; `FILL(0x20000100, 77)`; `MTA0(0x20000100)`; `MTA1(0x20000200)` | `UP(c,1)` | `FF 00 c 77 00 00 00 00`. |
| CCP_UT_058 | BB | UPLOAD while not connected is ignored | 39, 42 | §12.1 p.15 | (a) `INIT`; (b) `INIT`, `CONN`, `ARMED`, `DISC_T` | `UP(c,5)` | `NONE`. For (b), after `CONN`, `UP(·,5)` → `01 02 03 04 05`. |

---

## 9. DISCONNECT (`SW_SDD_2`, `SW_SDD_8`, `SW_SDD_10`, `SW_SDD_19`, `SW_SDD_40`; CCP §12.15 p.30, §16.1 p.48)

| ID | Lvl | Title | SDD | CCP | Setup | Stimulus | Expected |
|---|---|---|---|---|---|---|---|
| CCP_UT_059 | BB | Temporary disconnect (spec example form) | 40 | §12.15 p.30 | `INIT`; `CONN(1)` | CRO `07 23 00 00 00 02 00 00` (mode 0, station `0x0200`); then `GET_CCP_VERSION` | `ACK(23)` (DTO still sent after the state change); the following command → `NONE`. WB add-on: `ccp_state == TEMP_DISCONNECTED`. |
| CCP_UT_060 | BB | End of session | 19, 40 | §12.15 p.30 | `INIT`; `CONN(1)` | CRO `07 24 01 00 00 02 00 00` (mode 1); then `GET_CCP_VERSION`; then `CONN(5)` | `ACK(24)`; `NONE`; `ACK(5)`. WB add-on: `ccp_state == DISCONNECTED`, `ccp_mta == [None, None]`. |
| CCP_UT_061 | BB | Invalid mode rejected | 40, 44 | §16.1 p.48 ("invalid temporary disconnect param.") | `INIT`; `CONN(1)`; `ARMED` | CRO `07 c M 00 00 02 00 00` for `M = 02, 7F, FF` | `ERR(32,c)` each; ECU still connected (`UP(·,5)` → `01 02 03 04 05`). |
| CCP_UT_062 | BB | Station mismatch rejected | 40, 44 | §16.1 p.48 ("invalid station address") | `INIT`; `CONN(1)`; `ARMED` | CRO `07 c 01 00 S0 S1 00 00` for station `0x0201`, `0x0100`, `0x0000`, `0xFFFF`; also with mode `00` | `ERR(32,c)` each; state and MTA0 unchanged. |
| CCP_UT_063 | BB | DISCONNECT station address is little-endian | 40 | §12.15 p.30, §12.1 p.15 | `INIT`; `CONN(1)` per variant | (a) CRO `07 c 00 00 02 00 00 00` (= `0x0002`); (b) CRO `07 c 00 00 00 02 00 00` (= `0x0200`) | (a) `ERR(32,c)` (and still connected); (b) `ACK(c)`. |
| CCP_UT_064 | BB | DISCONNECT ignores CRO bytes 3, 6, 7 | 40 | §12.15 p.30 | `INIT`; `CONN(1)` | CRO `07 c 00 FF 00 02 FF FF` | `ACK(c)`. |
| CCP_UT_065 | BB | Temporary disconnect retains session data | 8, 40 | §12.15 p.30 | `INIT`; `CONN(1)`; `ARMED`; `DISC_T`; `CONN(7)` | `UP(·,5)` | `01 02 03 04 05` (MTA0 retained across temporary disconnect). |
| CCP_UT_066 | BB | End of session clears MTAs but not memory | 12, 19, 40 | §12.15 p.30 (state invalidated) | `INIT`; `CONN(1)`; `FILL(0x20000700, 4C)`; `DISC_E`; `CONN(5)` | `UP(c,1)`; then `MTA0(0x20000700)`; `UP(c2,1)` | `ERR(32,c)`; `FF 00 c2 4C 00 00 00 00` (memory contents survive the session). |
| CCP_UT_067 | BB | DISCONNECT while not connected is ignored | 40, 42 | §12.1 p.15 | (a) `INIT`; (b) `INIT`, `CONN`, `ARMED`, `DISC_T` | CRO `07 c 01 00 00 02 00 00` | `NONE`. For (b), after `CONN` the `UP(·,5)` → `01 02 03 04 05` (the ignored end-of-session did not clear MTA0). |
| CCP_UT_068 | BB | Error response to DISCONNECT keeps the session | 40, 44 | §16.1 p.48 | `INIT`; `CONN(1)` | Invalid DISCONNECT (mode 2), then `GET_CCP_VERSION` | `ERR(32,·)`; version DTO `FF 00 c 02 01 00 00 00`. |

---

## 10. Dispatch, gating and error policy (`SW_SDD_17`, `SW_SDD_25`, `SW_SDD_42`, `SW_SDD_43`, `SW_SDD_44`, `SW_SDD_26`)

| ID | Lvl | Title | SDD | CCP | Setup | Stimulus | Expected |
|---|---|---|---|---|---|---|---|
| CCP_UT_069 | BB | Valid-but-out-of-scope commands answered `0x30` while connected | 17, 25, 43 | §10 p.13 command codes, §11 p.14 (`0x30`) **[RA-3]** | `INIT`; `CONN(1)`; `ARMED` | CRO `X c 00 00 00 00 00 00` for `X ∈ {05,06,08,09,0C,0D,0E,0F,10,11,12,13,14,15,16,17,18,19,20,21,22,23}` | `ERR(30,c)` each; session unchanged (`UP(·,5)` → `01 02 03 04 05`). |
| CCP_UT_070 | BB | Undefined command codes answered `0x30` while connected | 25, 43 | §11 p.14 | `INIT`; `CONN(1)` | CRO `X c 00 …` for `X ∈ {00, 24, 30, 7F, 80, FE, FF}`; `CTR ∈ {00, A5, FF}` | `ERR(30,c)`. |
| CCP_UT_071 | BB | All commands but CONNECT ignored when `DISCONNECTED` | 25, 42 | §12.1 p.15 | `INIT` | CROs for `02, 03, 04, 07, 1B` (valid parameters) and an unknown code `55` | `NONE` for each. WB add-on: `ccp_diag["ignored_not_connected"] == 6`; no other counter changes. |
| CCP_UT_072 | BB | All commands but CONNECT ignored when `TEMP_DISCONNECTED` | 25, 42 | §12.15 p.30 | `INIT`; `CONN(1)`; `DISC_T` | Same CROs as `CCP_UT_071` | `NONE` for each. WB add-on: `ignored_not_connected == 6`. |
| CCP_UT_073 | BB | CTR is echoed in every response type | 26, 44 | §7.2.2 p.8 | `INIT`; `CONN(1)` | For `c ∈ {00, 01, 7F, 80, FF}`: `GET_CCP_VERSION`, valid `SET_MTA`, invalid `SET_MTA` (MTA# 5), `DNLOAD` (size 0), `UPLOAD` (size 9), unknown command `77`, `DISCONNECT` (mode 5) | Byte 0 of every DTO is `FF`, byte 2 equals the CTR of its CRO. |
| CCP_UT_074 | BB | Error responses have no side effects | 44 | §16.1 p.48 | `INIT`; `CONN(1)`; `ARMED` | For each of `SET_MTA` bad number, `DN` size 0, `UP` size 6, unknown `77`, `DISCONNECT` bad mode: a fresh `INIT`/`CONN`/`ARMED`, the failing command, then `UP(·,5)` (no new `SET_MTA`) | `UP` → `01 02 03 04 05` (memory and MTA0 unchanged) and the ECU still answers, i.e. is still connected (ASM-16). |
| CCP_UT_075 | WB | Dispatch table has exactly the six baseline handlers | 17 | §10 p.13 | none | Inspect `CMD_HANDLERS` | Keys equal `{0x01, 0x02, 0x03, 0x04, 0x07, 0x1B}`; each value callable; `CMD_CONNECT == 0x01`, `CMD_SET_MTA == 0x02`, `CMD_DNLOAD == 0x03`, `CMD_UPLOAD == 0x04`, `CMD_DISCONNECT == 0x07`, `CMD_GET_CCP_VERSION == 0x1B`, `PID_CRM == 0xFF`, return codes `0x00, 0x10, 0x30, 0x32, 0x33`, `CCP_VERSION_MAJOR == 2`, `CCP_VERSION_RELEASE == 1`, `CCP_MAX_DATA_BLOCK == 5`. |
| CCP_UT_076 | WB | `ccp_dispatch_cro` return contract | 25, 35 | §12.1 p.15 | `INIT` | Call `ccp_dispatch_cro` directly with: CONNECT (match) while `DISCONNECTED`; CONNECT (mismatch) while `DISCONNECTED`; GET_CCP_VERSION while `DISCONNECTED`; unknown `77` while `CONNECTED` | `ACK` list of 8 ints; `None`; `None` (and `ignored_not_connected` +1); `ERR(30)` list. |

---

## 11. Receive path, queue and transmit path (`SW_SDD_13`–`SW_SDD_16`, `SW_SDD_20`–`SW_SDD_24`, `SW_SDD_27`, `SW_SDD_28`, `SW_SDD_41`, `SW_SDD_46`)

For WB cases of this section `hal_can_read` returns a scripted sequence and `hal_can_write` is a recorder that can be
scripted to return `False`.

| ID | Lvl | Title | SDD | CCP | Setup | Stimulus | Expected |
|---|---|---|---|---|---|---|---|
| CCP_UT_077 | BB | Frames on other CAN IDs are ignored | 21, 41 | §7.1 p.6 | `INIT` | CONNECT frame `01 01 00 02 00 00 00 00` sent with CAN ID `0x0211`, `0x0212`, `0x020F`, `0x0000`, `0x07FF`; then the same frame on `0x0210` | `NONE` for the first five (ECU remains not connected); `ACK(1)` for the last. |
| CCP_UT_078 | BB/WB | CRO with DLC ≠ 8 discarded | 21, 41 | §7.2.1 p.7 (DLC always 8) **[ASM-15]** | `INIT` | CONNECT bytes truncated to 1..7 bytes on CAN ID `0x0210` (the over-long 9-byte list cannot be put on the host IPC link and is exercised in `CCP_UT_079`) | `NONE`; ECU remains not connected (a following valid `CONN` is answered). WB add-on: `ccp_diag["rx_discarded"] == 7`; `cro_queue` empty. |
| CCP_UT_079 | WB | CRO bytes outside 0..255 and 9-byte frames discarded | 21, 41 | **[ASM-15]** | `INIT`; scripted `hal_can_read` | Frames `[1,1,0,2,0,0,0,256]`, `[1,1,0,2,0,0,0,-1]` and a 9-byte list `[1,1,0,2,0,0,0,0,0]` on `0x0210` | `ccp_poll_receive()` → `False`; `rx_discarded` increments for each (1, 2, 3); queue empty; no frame written. |
| CCP_UT_080 | WB | No frame pending | 21, 46 | — | `INIT`; `hal_can_read` returns `([], X)` with `X ∈ {0x0210, 0x0000, 0x7FF, 12345}` | `ccp_poll_receive()` | `False`; queue empty; counters unchanged (`can_id` never evaluated). |
| CCP_UT_081 | WB | Valid CRO is enqueued as a copy | 13, 21, 22 | §7.2.1 p.7 | `INIT`; `hal_can_read` returns `([1,1,0,2,0,0,0,0], 0x0210)` | `ccp_poll_receive()`; then mutate the list the HAL returned | `True`; `cro_queue == [[1,1,0,2,0,0,0,0]]`; mutation does not change the queue entry. |
| CCP_UT_082 | WB | `ccp_cro_dequeue` FIFO and empty behavior | 13, 22, 23 | — | `INIT` | `ccp_cro_dequeue()` on empty; enqueue A, B, C; dequeue ×4 | `None`; then `A, B, C, None`. |
| CCP_UT_083 | WB | One background iteration processes at most one command, in FIFO order | 20, 24 | §6.1 p.5 | `INIT`; `ccp_state = CONNECTED` (via `CONN`); enqueue GET_CCP_VERSION (CTR 1), SET_MTA (CTR 2), GET_CCP_VERSION (CTR 3); `hal_can_read` returns `([], 0)` | Call `ccp_background()` three times | One DTO per call, in order CTR 1, 2, 3, each on CAN ID `0x0211`; `cro_queue` decreases by exactly one per call. |
| CCP_UT_084 | WB | Per-iteration HAL budget | 20, 45, 46 | — | `INIT`; connected; `hal_can_read` scripted with a valid CRO; recorder counts calls | `ccp_background()` | `hal_can_read` called exactly once; `hal_can_write` called at most twice; at most one command executed. |
| CCP_UT_085 | WB | Queue overflow while connected → BUSY DTO | 13, 21, 22, 44 | §11 p.14 (`0x10`) | `INIT`; connected; fill `cro_queue` with 16 CROs (default depth); `hal_can_read` returns CRO `[0x1B, 0x42, 2, 1, 0,0,0,0]` on `0x0210` | `ccp_poll_receive()` | Returns `False`; `len(cro_queue) == 16` (unchanged); `ccp_diag["queue_overflow"] == 1`; exactly one write: data `[FF,10,42,00,00,00,00,00]` on `0x0211`. |
| CCP_UT_086 | WB | Queue overflow while not connected → no BUSY | 13, 21, 42 | — | As `CCP_UT_085` but `INIT` without `CONN`, the 16 queue entries inserted with `ccp_cro_enqueue` | `ccp_poll_receive()` | `False`; `queue_overflow == 1`; **no** write. |
| CCP_UT_087 | WB | BUSY write rejected → `tx_dropped` | 21, 16 | §11 p.14 | As `CCP_UT_085`; `hal_can_write` returns `False` | `ccp_poll_receive()` | `False`; `tx_dropped == 1`; `ccp_pending_dto is None` (BUSY is best-effort, not retried). |
| CCP_UT_088 | WB | No BUSY while a DTO is pending | 14, 21 | — | As `CCP_UT_085`; set `ccp_pending_dto` to a dummy DTO | `ccp_poll_receive()` | `False`; `queue_overflow == 1`; no write. |
| CCP_UT_089 | WB | `ccp_cro_enqueue` capacity boundary | 13, 22 | — | `INIT` (depth 16); and a variant with `CCP_CRO_QUEUE_DEPTH = 1` | Enqueue 16th (resp. 1st) then 17th (resp. 2nd) CRO | 16th/1st: `True`; 17th/2nd: `False`, queue unchanged, `queue_overflow == 1`. |
| CCP_UT_090 | WB | `ccp_send_dto` accepted | 27, 46 | — | `INIT`; recorder returns `True` | `ccp_send_dto([FF,0,1,0,0,0,0,0])` | `True`; one write with the 8 bytes on `0x0211`; the written list is a copy (mutating the argument afterwards does not alter the recorded frame); `ccp_pending_dto is None`. |
| CCP_UT_091 | WB | `ccp_send_dto` rejected → pending | 14, 15, 27 | — | `INIT`; recorder returns `False` | `ccp_send_dto(d)` | `False`; `ccp_pending_dto == d`; `ccp_pending_dto_attempts == 1`. |
| CCP_UT_092 | WB | Rejected DTO is retried and delivered | 14, 15, 20, 28 | §11 p.14 | `INIT`; connected; first write returns `False`, second `True`; one CRO (GET_CCP_VERSION) queued | `ccp_background()` ×2 | Call 1: DTO written (rejected), pending set, attempts 1. Call 2: same DTO re-written first (accepted); `ccp_pending_dto is None`, attempts 0; `tx_dropped == 0`. |
| CCP_UT_093 | WB | DTO dropped after `CCP_TX_MAX_ATTEMPTS` | 15, 16, 28 | §11 p.14 **[ASM-7, ASM-8]** | `INIT`; connected (`CONN`); `ccp_mta[0] = (0, 0x20000010)` set directly; one queued `DN(c,1,5A)`; `hal_can_write` always returns `False` | `ccp_background()` until the DTO is dropped | Exactly 3 write attempts in total for that DTO; then `ccp_pending_dto is None`, attempts `0`, `tx_dropped == 1`; the DNLOAD side effect is **not** undone (byte at `0x20000010` is `5A`). |
| CCP_UT_094 | WB | No new command while a DTO is pending | 14, 20, 24 | — | `INIT`; connected; `ccp_pending_dto` set to a dummy DTO with `ccp_pending_dto_attempts = 1`, `hal_can_write` returns `False`; one CRO queued | `ccp_background()` | The queued CRO remains in `cro_queue`; no new DTO other than the pending one is written. After the pending DTO is accepted, the next iteration executes the queued CRO. |
| CCP_UT_095 | WB | `ccp_flush_pending_dto` with nothing pending | 28 | — | `INIT` | `ccp_flush_pending_dto()` | `False`; no `hal_can_write` call. |
| CCP_UT_096 | WB | `ccp_process_next_command` empty queue / no response | 24 | — | `INIT` (a) empty queue; (b) `DISCONNECTED`, queue holds CONNECT with station mismatch | `ccp_process_next_command()` | (a) no write; (b) CRO consumed, no write. |
| CCP_UT_097 | BB | Every DTO uses `CCP_DTO_CAN_ID` and DLC 8 | 3, 26, 27 | §7.2.2 p.8 | `INIT`; `CONN(1)`; `MTA0(0x20000000)`; `UP(·,1)`; unknown cmd | Observe the CAN ID and length of each DTO frame | CAN ID `0x0211`; length 8; byte 0 `FF`. |

---

## 12. Utility functions and integration

| ID | Lvl | Title | SDD | CCP | Setup | Stimulus | Expected |
|---|---|---|---|---|---|---|---|
| CCP_UT_098 | WB | `ccp_build_dto` valid inputs | 26 | §7.2.2 p.8 | none | `(0,0x45)`; `(0x32,0x01,None)`; `(0,7,[1])`; `(0,7,[1,2,3,4,5])`; `(0xFF,0xFF,[0xFF]*5)` | `[FF,00,45,0,0,0,0,0]`; `[FF,32,01,0,0,0,0,0]`; `[FF,0,7,1,0,0,0,0]`; `[FF,0,7,1,2,3,4,5]`; `[FF,FF,FF,FF,FF,FF,FF,FF]`. Length always 8. |
| CCP_UT_099 | WB | `ccp_build_dto` invalid inputs | 26 | — | none | `data` of 6 bytes; `err = 256`; `err = -1`; `ctr = 256`; `ctr = -1`; data byte `256`; data byte `-1` | `ValueError` each. |
| CCP_UT_100 | WB | `ccp_encode_address` / `ccp_decode_address` | 29, 30 | §12.5 p.20, §12.6 p.21 **[ASM-3]** | `CCP_BYTE_ORDER` = `"big"` and then `"little"` | `encode(2,0x34002000)`; `encode(0,0)`; `encode(255,0xFFFFFFFF)`; `decode([0x34,0,0x20,0])`; round-trip of `0x00000000`, `0x12345678`, `0xFFFFFFFF` | big: `[2,0x34,0x00,0x20,0x00]`, `[0,0,0,0,0]`, `[255,255,255,255,255]`, `0x34002000`; little: `[2,0x00,0x20,0x00,0x34]`; `decode([0,0x20,0,0x34]) == 0x34002000`; round trips return the input. |
| CCP_UT_101 | WB | Memory services: region lookup, access check, read/write | 9, 12, 31–34 | §16.1 p.48 | `INIT` | `ccp_find_region`: `(0,0x20000000)`, `(0,0x20000FFF)`, `(0,0x20001000)`, `(0,0x1FFFFFFF)`, `(1,0x20000000)`, `(0,0x08000000)`, `(0,0x300000FF)`. `ccp_mem_check(ext,addr,size,for_write)`: `(0,0x20000000,5,T/F)`; `(0,0x20000FFC,5,T/F)`; `(0,0x20000FFB,5,T/F)`; `(0,0x08000000,1,F)`; `(0,0x08000000,1,T)`; `(0,0x08000FFF,2,T)`; `(0,0x30000000,1,F/T)`; `(0,0x300000FF,2,F)`; `(0,0x50000000,1,F)`; `(1,0x20000000,1,F)`. `ccp_mem_write(0,0x20000010,[1,2,3])` then `ccp_mem_read(0,0x2000000F,5)`. | Regions: RAM, RAM, `None`, `None`, `None`, ROM, Classified. Checks: `0x00`/`0x00`; `0x32`/`0x32`; `0x00`/`0x00`; `0x00` (read of ROM); `0x33` (write to ROM); `0x32` (range before permission); `0x33`/`0x33`; `0x32` (range before permission); `0x32`; `0x32`. Read-back: `[0,1,2,3,0]`. Memory outside `0x20000010..12` unchanged. |
| CCP_UT_102 | — | Response timing (`SW_SDD_45`, CCP §10 p.13) | 45 | §10 p.13 | — | — | **NOT TESTABLE as a unit test:** the 5 ms call period is a platform integration requirement and the 25 ms ACK timeout depends on the target scheduler. Only the structural budget (`CCP_UT_084`) is verified. Reported as an explicit coverage gap. |
| CCP_UT_103 | BB | Complete session scenario | 2, 35–40 | §12.1, §12.5, §12.6, §12.8, §12.15, §12.28 | `INIT` | `CONN(1)`; `GET_CCP_VERSION(2)`; `MTA0(0x20000A00)`; `DN(·,5,DE AD BE EF 01)`; `MTA0(0x20000A00)`; `UP(·,5)`; `DISC_E(·)`; `GET_CCP_VERSION`; `CONN`; `MTA0(0x20000A00)`; `UP(·,2)` | `ACK(1)`; `FF 00 02 02 01 00 00 00`; `ACK`; DNLOAD DTO address `0x20000A05`; `ACK`; `DE AD BE EF 01`; `ACK`; `NONE`; `ACK`; `ACK`; `DE AD 00 00 00` (memory persists across sessions). |
| CCP_UT_104 | harness | Runner isolation and result reporting | — | — | Reference cases `006`, `009`, `035`, `038`, `066` | Run them in normal order, reversed order and each alone (the whole suite can additionally be run with `--reverse`) | Identical PASS/FAIL result for every case in all runs; the runner prints identifier and `PASS`/`FAIL` for each executed case and a final summary; unmet harness capabilities are reported as `BLOCKED`, not `PASS`. |

---

## 13. Traceability

### 13.1 SDD requirement → test cases

| SDD | Test cases |
|---|---|
| SW_SDD_1 | 015, 016, 075 |
| SW_SDD_2 | 006, 015, 019, 030, 045, 059, 075, 103 |
| SW_SDD_3 | 075, 097 |
| SW_SDD_4 | 075, 085 (0x10), 069/070 (0x30), 021/035 (0x32), 026/038 (0x33) |
| SW_SDD_5 | 036, 049, 075 |
| SW_SDD_6 | 001, 002, 003, 077, 100 |
| SW_SDD_7, 9, 12 | 001, 002, 003, 024–026, 031, 053, 101 |
| SW_SDD_8, 10 | 009, 011, 013, 059, 060, 065, 072, 076 |
| SW_SDD_11 | 020, 028, 041, 057 |
| SW_SDD_13 | 081, 082, 085, 089 |
| SW_SDD_14, 15 | 088, 091, 092, 093, 094 |
| SW_SDD_16 | 004, 071, 072, 078, 079, 085–087, 093 |
| SW_SDD_17 | 069, 070, 075 |
| SW_SDD_18 | 001–004 |
| SW_SDD_19 | 005, 014, 060, 066 |
| SW_SDD_20 | 083, 084, 092, 094 |
| SW_SDD_21 | 077–081, 085–088 |
| SW_SDD_22 | 081, 082, 085, 089 |
| SW_SDD_23 | 082 |
| SW_SDD_24 | 083, 094, 096 |
| SW_SDD_25 | 069–072, 076 |
| SW_SDD_26 | 008, 073, 097, 098, 099 |
| SW_SDD_27 | 090, 091, 097 |
| SW_SDD_28 | 092, 093, 095 |
| SW_SDD_29, 30 | 027, 030, 031, 100 |
| SW_SDD_31–34 | 023, 025, 038–040, 043, 044, 051–055, 101 |
| SW_SDD_35 | 006–014, 076 |
| SW_SDD_36 | 015–018 |
| SW_SDD_37 | 019–029 |
| SW_SDD_38 | 030–044 |
| SW_SDD_39 | 045–058 |
| SW_SDD_40 | 059–068 |
| SW_SDD_41 | 077–079 |
| SW_SDD_42 | 010, 018, 029, 042, 058, 067, 071, 072, 086 |
| SW_SDD_43 | 069, 070 |
| SW_SDD_44 | 021, 035, 036, 038, 048, 049, 061, 062, 068, 073, 074, 085 |
| SW_SDD_45 | 084 (structural budget only); 102 (not testable) |
| SW_SDD_46 | 080, 084, 090 |

(All IDs abbreviate `CCP_UT_nnn`.)

### 13.2 Design ambiguities / assumptions that influence expected values

| Ref | Effect on this specification |
|---|---|
| RA-1 / ASM-11 | CONNECT with wrong station → no response (`CCP_UT_010`, `011`, `012`). The CCP matrix (p.48) lists `0x32`; the SDD resolution is followed and flagged for confirmation. |
| ASM-3 / RA-4 | Big-endian address bytes (`CCP_UT_027`, `100`). |
| ASM-6 | Don't-care DTO bytes are asserted as `00` in this suite although CCP allows any value. |
| ASM-10 | Mismatching CONNECT while connected → `TEMP_DISCONNECTED` (`CCP_UT_011`). |
| ASM-12 | Desired version ignored (`CCP_UT_016`). |
| ASM-13 / RA-5 / RA-6 | `size == 0` and unset MTA0 → `0x32` (`CCP_UT_035`, `037`, `048`, `050`). |
| ASM-15 | Malformed CRO silently discarded (`CCP_UT_078`, `079`). |
| ASM-8 | Side effects not undone after a dropped DTO (`CCP_UT_093`). |

### 13.3 Known coverage gaps (by design)

* `SW_SDD_45` timing — `CCP_UT_102`.
* MTA1 value is observable only at WB level (`CCP_UT_020`); at BB level only its non-interference is tested.
* Address wrap-around `(addr + size) & 0xFFFFFFFF` (`SW_SDD_38`/`39` step 5) cannot be reached with the default memory
  map and is not tested unless a non-default region ending at `0xFFFFFFFF` is configured (`CCP_UT_003(g)` validates only
  configuration acceptance).
* Pure-`SET_MTA` for a classified region reached through a *writable-but-unreadable* or *readable-but-unwritable*
  combination other than ROM is not available in the default map.
* The CCP document was not exhaustively re-read for features outside the six-command scope (SDD §1.6).

## 14. Specification review record (performed before test-code generation)

| Check | Result |
|---|---|
| Every command in SDD §1.2 has nominal, boundary, invalid-input, state and error cases | Yes (§4–§9) |
| Expected DTO bytes consistent with SDD §7 and the CCP examples (p.15, 20, 21, 23, 30, 43) | Yes; spec examples reproduced in `006`, `015`, `030/031`, `045`, `059`. |
| Error matrix SDD §6 `SW_SDD_44` fully covered (`0x10`, `0x30`, `0x32`, `0x33`) | Yes (`085`, `069/070`, `019–025`, `035–037`, `048–050`, `061–063`, `026`, `038`, `043`, `054`) |
| Cases contain no knowledge of implementation internals other than SDD-defined names | Yes |
| Teardown/isolation defined | §2.3, `CCP_UT_104` |
| Internal contradictions | Review pass corrected ambiguous stimulus text in `019`, `028`, `067`, `074`, `093`, `094`; no remaining contradictions identified. |
| Open points for the CCP owner | RA-1 (CONNECT with wrong station: no response vs `0x32`) affects `010`, `011`, `012`. |
