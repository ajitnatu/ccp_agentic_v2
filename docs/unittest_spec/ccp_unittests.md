# Unit Test Specification — CCP 2.1 ECU-side Component

Derived from `spec/ccp211_une.pdf` (CCP 2.1) and `docs/sdd/CCP_sdd_ecu_python.md` (SDD, history entry 2026-12-06). Expected results come from the standard and the SDD, **not** from the implementation. Executable counterparts: `test/ccp_unittests.json` (run by `test/ccp_ut.py`) and `test/ccp_ut_wb.py` (white-box cases `CCP_UT_Wnn`).

## History

| Date | Change |
| --- | --- |
| 2026-12-06 | Initial CREATE: 62 black-box cases (`CCP_UT_001`–`CCP_UT_062`) and 11 white-box cases (`CCP_UT_W01`–`CCP_UT_W11`). |
| 2026-12-06 | UPDATE for CR-001 (SHORT_UP): new section 2.9 with cases `CCP_UT_063`–`CCP_UT_078` and white-box `CCP_UT_W12`; `CCP_UT_055` changed (code `0F` is no longer unsupported, replaced by `11`); coverage matrix and open points updated. Expected values derive from CCP §12.9 p.24, §16.1 p.48 and SDD SW_SDD_36 / AS-22 … AS-25. |

## 1. Conventions

* All values are hexadecimal unless noted. `--` = "don't care" (sent as `00` unless stated, never checked in DTOs). `c` = the command counter (CTR) of the CRO; every positive/negative DTO must carry `c` in byte 2.
* Every DTO checked by a black-box case must additionally be: on CAN ID `0x211`, 8 bytes long, byte 0 = `FF` (SDD SW_SDD_1, 15; CCP §7.2.2 p.8).
* **Address/identity constants (SDD AS-1/AS-2/AS-5):** CRO ID `0x210`, DTO ID `0x211`, station address `0x0200`, memory map: ext 0 `00000000–000000FF` read-only, ext 0 `00000100–0000FFFF` read/write, memory initially all `00`. Multi-byte addresses are big-endian; station addresses little-endian.
* **CRO macros** (8 bytes each; CCP §12):

| Macro | Bytes |
| --- | --- |
| `CONNECT(c, st=0200)` | `01 c st_lo st_hi 00 00 00 00` |
| `VER(c, maj, min)` | `1B c maj min 00 00 00 00` |
| `SET_MTA(c, n, ext, addr)` | `02 c n ext a3 a2 a1 a0` |
| `DNLOAD(c, size, d…)` | `03 c size d0 d1 d2 d3 d4` (unused data bytes `00`) |
| `UPLOAD(c, size)` | `04 c size 00 00 00 00 00` |
| `SHORT_UP(c, size, ext, addr)` | `0F c size ext a3 a2 a1 a0` |
| `DISC(c, mode, st=0200)` | `07 c mode 00 st_lo st_hi 00 00` |

* **DTO notation:** `ACK` = `FF 00 c -- -- -- -- --`; `ERR(e)` = `FF e c -- -- -- -- --`; `NONE` = no DTO within the runner timeout.
* Unless stated otherwise each case starts from a freshly initialised ECU (setup: `ccp_init()` / new ECU process) and ends with the ECU being discarded (cleanup), so cases are independent. Cases that need an established connection issue `CONNECT` as their first step; that step's `ACK` is always expected.

## 2. Black-box cases (executed through CAN frames)

### 2.1 CONNECT (SW_SDD_2, 14, 16, 25; CCP §12.1 p.15)

| ID | Title | Steps (stimulus → expected) | SDD | Spec |
| --- | --- | --- | --- | --- |
| CCP_UT_001 | CONNECT, specification example | `01 45 00 02 -- -- -- --` → `FF 00 45 -- -- -- -- --` | 16, 15 | §12.1 p.15 example |
| CCP_UT_002 | CONNECT while already connected is acknowledged | `CONNECT(01)` → ACK; `CONNECT(02)` → ACK | 16 | §12.1 p.15 |
| CCP_UT_003 | CONNECT ignores don't-care bytes | `01 10 00 02 AA BB CC DD` → `FF 00 10 …` | 16 | §12.1 |
| CCP_UT_004 | CTR echoed at boundary values | `CONNECT(00)` → `FF 00 00`; `VER(FF,02,01)` → `FF 00 FF 02 01` | 15, 16, 17 | §7.2.2 p.8 |
| CCP_UT_005 | CONNECT to a foreign station gets no response and does not connect | `CONNECT(11, 0201)` → NONE; `VER(12,02,01)` → NONE | 16, 25 | §12.1 p.15; AS-6 |
| CCP_UT_006 | CONNECT to a foreign station disconnects an active session | `CONNECT(01)` → ACK; `CONNECT(02, 0300)` → NONE; `VER(03,02,01)` → NONE; `CONNECT(04)` → ACK; `VER(05,02,01)` → `FF 00 05 02 01 …` | 16, 25, 27 | §12.1 p.15; AS-18 |
| CCP_UT_007 | MTA retained across CONNECT to a foreign station | `CONNECT(01)`; `SET_MTA(02,0,0,00001000)` → ACK; `DNLOAD(03,3,11 22 33)` → `FF 00 03 00 00 00 10 03`; `CONNECT(04,0300)` → NONE; `CONNECT(05)` → ACK; `DNLOAD(06,1,44)` → `FF 00 06 00 00 00 10 04` | 3, 16, 19 | §12.1 p.15; §12.15 p.30; AS-18 |
| CCP_UT_008 | All commands before CONNECT are ignored | With no CONNECT: `VER(01,02,01)`, `SET_MTA(02,0,0,00001000)`, `DNLOAD(03,1,AA)`, `UPLOAD(04,1)`, `DISC(05,00)`, `EE 06 00 00 00 00 00 00` → each NONE | 2, 14, 25 | §12.1 p.15 |

### 2.2 GET_CCP_VERSION (SW_SDD_17; CCP §12.28 p.43, §8/§9 p.12)

| ID | Title | Steps | SDD | Spec |
| --- | --- | --- | --- | --- |
| CCP_UT_009 | Specification example | `CONNECT(01)`; `1B 27 02 01 -- -- -- --` → `FF 00 27 02 01 -- -- --` | 17 | §12.28 p.43 example |
| CCP_UT_010 | Different desired versions still get the implemented version | `CONNECT(01)`; `VER(02,01,00)` → `FF 00 02 02 01`; `VER(03,FF,FF)` → `FF 00 03 02 01` | 17 | §8/§9 p.12; AS-9 |
| CCP_UT_011 | GET_CCP_VERSION does not alter state | `CONNECT(01)`; `SET_MTA(02,0,0,00002000)`; `VER(03,02,01)`; `DNLOAD(04,1,AA)` → `FF 00 04 00 00 00 20 01` | 3, 17 | §12.28 |

### 2.3 SET_MTA (SW_SDD_3, 4, 18, 22; CCP §12.5 p.20, §16.1 p.48)

| ID | Title | Steps | SDD | Spec |
| --- | --- | --- | --- | --- |
| CCP_UT_012 | Valid MTA0 | `CONNECT`; `SET_MTA(02,0,0,00001000)` → `FF 00 02 …` | 18 | §12.5 |
| CCP_UT_013 | Valid MTA1 | `CONNECT`; `SET_MTA(02,1,0,00002000)` → ACK | 3, 18 | §12.5 |
| CCP_UT_014 | MTA number 2 rejected | `CONNECT`; `SET_MTA(03,2,0,00001000)` → `FF 32 03 …` | 18 | §16.1 p.48 |
| CCP_UT_015 | MTA number FF rejected | `CONNECT`; `SET_MTA(03,FF,0,00001000)` → `FF 32 03 …` | 18 | §16.1 |
| CCP_UT_016 | Address 0x00010000 (one past memory) rejected | `CONNECT`; `SET_MTA(05,0,0,00010000)` → `FF 32 05 …` | 18, 22 | §16.1 |
| CCP_UT_017 | Specification example address (ext 2, 0x34002000) is outside the ECU map | `CONNECT`; `02 23 00 02 34 00 20 00` → `FF 32 23 …` | 18, 22 | §12.5 example; §16.1; AS-5 |
| CCP_UT_018 | Non-zero extension 1 rejected | `CONNECT`; `SET_MTA(06,0,1,00001000)` → `FF 32 06 …` | 18, 22 | §16.1 |
| CCP_UT_019 | Highest valid address 0x0000FFFF | `CONNECT`; `SET_MTA(02,0,0,0000FFFF)` → ACK | 18, 22 | §12.5 |
| CCP_UT_020 | Address 0 (start of read-only area) is accepted | `CONNECT`; `SET_MTA(02,0,0,00000000)` → ACK | 18, 22 | §12.5; AS-11 |
| CCP_UT_021 | A rejected SET_MTA leaves the previous MTA0 | `CONNECT`; `SET_MTA(02,0,0,00002000)` → ACK; `SET_MTA(03,0,0,00010000)` → `FF 32 03`; `DNLOAD(04,1,AA)` → `FF 00 04 00 00 00 20 01` | 18, 19 | §12.5 |
| CCP_UT_022 | MTA1 does not define MTA0 | `CONNECT`; `SET_MTA(02,1,0,00001000)` → ACK; `DNLOAD(03,1,AA)` → `FF 32 03 …` | 3, 18, 19 | §12.5 p.20; AS-8 |
| CCP_UT_023 | A new SET_MTA replaces the previous MTA0 | `CONNECT`; `SET_MTA(02,0,0,00001000)`; `SET_MTA(03,0,0,00001800)`; `DNLOAD(04,1,AA)` → `FF 00 04 00 00 00 18 01` | 3, 18, 19 | §12.5 |

### 2.4 DNLOAD (SW_SDD_4, 19, 22; CCP §12.6 p.21, §16.1 p.48)

| ID | Title | Steps | SDD | Spec |
| --- | --- | --- | --- | --- |
| CCP_UT_024 | 5-byte download, post-incremented MTA0, data stored | `CONNECT`; `SET_MTA(02,0,0,00001000)`; `DNLOAD(03,5,10 11 12 13 14)` → `FF 00 03 00 00 00 10 05`; `SET_MTA(04,0,0,00001000)`; `UPLOAD(05,5)` → `FF 00 05 10 11 12 13 14` | 19, 20 | §12.6 example p.21 |
| CCP_UT_025 | 1-byte download | `CONNECT`; `SET_MTA(02,0,0,00001000)`; `DNLOAD(03,1,AB)` → `FF 00 03 00 00 00 10 01` | 19 | §12.6 |
| CCP_UT_026 | Size 0 rejected | `CONNECT`; `SET_MTA(02,0,0,00001000)`; `DNLOAD(03,0)` → `FF 32 03`; `DNLOAD(04,1,AA)` → `FF 00 04 00 00 00 10 01` (MTA0 unchanged) | 19 | §16.1; AS-7 |
| CCP_UT_027 | Size 6 rejected, memory and MTA unchanged | `CONNECT`; `SET_MTA(02,0,0,00001000)`; `03 03 06 01 02 03 04 05` → `FF 32 03`; `UPLOAD(04,1)` → `FF 00 04 00` | 19, 20 | §12.6 ("up to 5 bytes"); §16.1 "block size >5" |
| CCP_UT_028 | Size 255 rejected | `CONNECT`; `SET_MTA(02,0,0,00001000)`; `DNLOAD(03,FF,01 02 03 04 05)` → `FF 32 03` | 19 | §16.1 |
| CCP_UT_029 | MTA0 undefined (never set) | `CONNECT`; `DNLOAD(02,1,AA)` → `FF 32 02` | 3, 19 | AS-8 |
| CCP_UT_030 | Write to read-only memory is denied, nothing changes | `CONNECT`; `SET_MTA(02,0,0,00000010)`; `DNLOAD(03,2,55 66)` → `FF 33 03`; `UPLOAD(04,2)` → `FF 00 04 00 00` (MTA0 unchanged, data unchanged) | 19, 22 | §16.1 "write attempt to ROM"; §11 p.14 (0x33) |
| CCP_UT_031 | Download crossing from read-only into RAM is denied | `CONNECT`; `SET_MTA(02,0,0,000000FE)`; `DNLOAD(03,5,01 02 03 04 05)` → `FF 33 03`; `UPLOAD(04,5)` → `FF 00 04 00 00 00 00 00` | 19, 22 | §16.1; AS-5 |
| CCP_UT_032 | Download running past the end of memory is rejected | `CONNECT`; `SET_MTA(02,0,0,0000FFFE)`; `DNLOAD(03,3,01 02 03)` → `FF 32 03`; `UPLOAD(04,2)` → `FF 00 04 00 00` | 19, 22 | §16.1 |
| CCP_UT_033 | Download of the last byte; MTA0 then points past memory | `CONNECT`; `SET_MTA(02,0,0,0000FFFF)`; `DNLOAD(03,1,7E)` → `FF 00 03 00 00 01 00 00`; `UPLOAD(04,1)` → `FF 32 04`; `SET_MTA(05,0,0,0000FFFF)`; `UPLOAD(06,1)` → `FF 00 06 7E` | 19, 20, 22 | §12.6 |
| CCP_UT_034 | Consecutive downloads continue at the incremented MTA0 | `CONNECT`; `SET_MTA(02,0,0,00001000)`; `DNLOAD(03,5,01 02 03 04 05)` → `… 00 00 00 10 05`; `DNLOAD(04,5,06 07 08 09 0A)` → `… 00 00 00 10 0A`; `SET_MTA(05,0,0,00001000)`; `UPLOAD(06,5)` → `… 01 02 03 04 05`; `UPLOAD(07,5)` → `… 06 07 08 09 0A` | 19, 20 | §12.6, §12.8, §14.2/14.3 p.45 |
| CCP_UT_035 | Data bytes beyond "size" are not written | `CONNECT`; `SET_MTA(02,0,0,00001000)`; `DNLOAD(03,2,AA BB CC DD EE)` → `… 00 00 00 10 02`; `SET_MTA(04,0,0,00001000)`; `UPLOAD(05,3)` → `FF 00 05 AA BB 00` | 19 | §12.6 |

### 2.5 UPLOAD (SW_SDD_20, 22; CCP §12.8 p.23)

| ID | Title | Steps | SDD | Spec |
| --- | --- | --- | --- | --- |
| CCP_UT_036 | Upload from untouched RAM returns zeros | `CONNECT`; `SET_MTA(02,0,0,00002000)`; `UPLOAD(03,4)` → `FF 00 03 00 00 00 00 --` | 20, 4 | §12.8 |
| CCP_UT_037 | Upload returns downloaded data and post-increments MTA0 | `CONNECT`; `SET_MTA(02,0,0,00001000)`; `DNLOAD(03,5,10 11 12 13 14)`; `SET_MTA(04,0,0,00001000)`; `UPLOAD(05,4)` → `FF 00 05 10 11 12 13 --`; `UPLOAD(06,1)` → `FF 00 06 14` | 19, 20 | §12.8 example p.23 |
| CCP_UT_038 | Maximum block of 5 bytes | `CONNECT`; `SET_MTA(02,0,0,00003000)`; `DNLOAD(03,5,A1 A2 A3 A4 A5)`; `SET_MTA(04,0,0,00003000)`; `UPLOAD(05,5)` → `FF 00 05 A1 A2 A3 A4 A5` | 20 | §12.8 (DTO has 5 data bytes) |
| CCP_UT_039 | Size 6 rejected | `CONNECT`; `SET_MTA(02,0,0,00001000)`; `UPLOAD(03,6)` → `FF 32 03` | 20 | §16.1 "block size >5" |
| CCP_UT_040 | Size 0 rejected | `CONNECT`; `SET_MTA(02,0,0,00001000)`; `UPLOAD(03,0)` → `FF 32 03` | 20 | AS-7 |
| CCP_UT_041 | MTA0 undefined | `CONNECT`; `UPLOAD(02,1)` → `FF 32 02` | 3, 20 | AS-8 |
| CCP_UT_042 | Read-only memory is readable | `CONNECT`; `SET_MTA(02,0,0,00000000)`; `UPLOAD(03,5)` → `FF 00 03 00 00 00 00 00` | 20 | AS-11 |
| CCP_UT_043 | Upload running past the end of memory is rejected, MTA0 unchanged | `CONNECT`; `SET_MTA(02,0,0,0000FFFE)`; `UPLOAD(03,3)` → `FF 32 03`; `UPLOAD(04,2)` → `FF 00 04 00 00` | 20, 22 | §16.1 |
| CCP_UT_044 | Upload across the read-only/RAM boundary | `CONNECT`; `SET_MTA(02,0,0,000000FE)`; `UPLOAD(03,4)` → `FF 00 03 00 00 00 00 --` | 20, 22 | AS-5, AS-11 |

### 2.6 DISCONNECT (SW_SDD_21, 27; CCP §12.15 p.30)

| ID | Title | Steps | SDD | Spec |
| --- | --- | --- | --- | --- |
| CCP_UT_045 | Temporary disconnect | `CONNECT(01)`; `07 23 00 00 00 02 00 00` → `FF 00 23 …`; `VER(24,02,01)` → NONE | 21, 25 | §12.15 example |
| CCP_UT_046 | Temporary disconnect retains MTA0 | `CONNECT(01)`; `SET_MTA(02,0,0,00003000)`; `DISC(03,00)` → ACK; `CONNECT(04)` → ACK; `DNLOAD(05,1,AA)` → `FF 00 05 00 00 00 30 01` | 3, 21 | §12.15 ("MTA values … unchanged") |
| CCP_UT_047 | End of session resets MTA0 and disconnects | `CONNECT(01)`; `SET_MTA(02,0,0,00003000)`; `DISC(03,01)` → ACK; `VER(04,02,01)` → NONE; `CONNECT(05)` → ACK; `DNLOAD(06,1,AA)` → `FF 32 06`; `UPLOAD(07,1)` → `FF 32 07` | 3, 21 | §12.15 ("terminating the session invalidates all state information"); AS-20 |
| CCP_UT_048 | End of session keeps memory contents | `CONNECT(01)`; `SET_MTA(02,0,0,00003000)`; `DNLOAD(03,1,5A)`; `DISC(04,01)`; `CONNECT(05)`; `SET_MTA(06,0,0,00003000)`; `UPLOAD(07,1)` → `FF 00 07 5A` | 4, 21 | AS-20 |
| CCP_UT_049 | Invalid mode rejected, session stays connected | `CONNECT(01)`; `DISC(02,02)` → `FF 32 02`; `DISC(03,FF)` → `FF 32 03`; `VER(04,02,01)` → `FF 00 04 02 01` | 21 | §16.1 "invalid temporary disconnect parameter" |
| CCP_UT_050 | Invalid station address rejected, session stays connected | `CONNECT(01)`; `DISC(02,00,0201)` → `FF 32 02`; `DISC(03,01,0000)` → `FF 32 03`; `VER(04,02,01)` → `FF 00 04 02 01` | 21 | §16.1 "invalid station address"; AS-19 |
| CCP_UT_051 | Reconnect after disconnect | `CONNECT(01)`; `DISC(02,00)`; `CONNECT(03)` → ACK; `DISC(04,01)`; `CONNECT(05)` → ACK; `VER(06,02,01)` → `FF 00 06 02 01` | 16, 21 | §12.1, §12.15 |
| CCP_UT_052 | DISCONNECT ignores don't-care bytes | `CONNECT(01)`; `07 02 00 AA 00 02 BB CC` → `FF 00 02 …` | 21 | §12.15 |

### 2.7 Unknown/unsupported commands and framing (SW_SDD_11, 14, 25)

| ID | Title | Steps | SDD | Spec |
| --- | --- | --- | --- | --- |
| CCP_UT_053 | Unknown command code | `CONNECT(01)`; `EE 02 00 00 00 00 00 00` → `FF 30 02 …` | 14, 25 | §11 p.14 (0x30) |
| CCP_UT_054 | Defined but unsupported command EXCHANGE_ID | `CONNECT(01)`; `17 02 00 00 00 00 00 00` → `FF 30 02 …` | 14; AS-10 | §10 p.13, §11 |
| CCP_UT_055 | Other unsupported codes (changed by CR-001: `0F` is now SHORT_UP and moved to §2.9; `11` SELECT_CAL_PAGE, an optional command not supported by the SDD, takes its place) | `CONNECT(01)`; each of `00`, `05`, `06`, `11`, `23`, `FF` as `code 02 00 00 00 00 00 00` → `FF 30 02 …` | 14; AS-10 | §10 p.13; CR-001 AC-008 |
| CCP_UT_056 | An unknown command does not change state | `CONNECT(01)`; `SET_MTA(02,0,0,00001000)`; `EE 03 …` → `FF 30 03`; `DNLOAD(04,1,AA)` → `FF 00 04 00 00 00 10 01` | 3, 14 | §11 |
| CCP_UT_057 | CRO on a wrong CAN ID is ignored | `CONNECT(01)`; `VER(02,02,01)` sent on CAN IDs `0x211`, `0x7FF`, `0x000` → NONE each; `VER(03,02,01)` on `0x210` → `FF 00 03 02 01` | 11, 25 | §7.1 p.6 |
| CCP_UT_058 | CRO with length ≠ 8 is ignored | `CONNECT(01)`; `1B 02 02 01 00 00 00` (7 bytes) → NONE; `1B` (1 byte) → NONE; `VER(03,02,01)` → `FF 00 03 02 01` | 11, 25 | §7.2.1 p.7; AS-4 |
| CCP_UT_059 | Back-to-back CROs are answered in order | Send without waiting: `CONNECT(61)`, `SET_MTA(62,0,0,00001000)`, `DNLOAD(63,3,01 02 03)`, `VER(64,02,01)`; then receive: `FF 00 61`, `FF 00 62`, `FF 00 63 00 00 00 10 03`, `FF 00 64 02 01` | 5, 10–13 | §6.1 p.5 (handshake per command) |
| CCP_UT_060 | Burst longer than the CRO queue (17 CROs) is fully answered in order | Send `CONNECT(01)` and 16 × `VER(c,02,01)` (c = 02…11 hex) without waiting; receive 17 DTOs in order with CTR 01…11 | 5, 10, 11 | §6.1 |

### 2.8 Tester encoding and use-case sequences (SW_SDD_32, 33)

| ID | Title | Steps | SDD | Spec |
| --- | --- | --- | --- | --- |
| CCP_UT_061 | Tester command definitions encode the specification examples | Named commands must produce exactly: `CONNECT ctr=45 station=0x0200` → `01 45 00 02 00 00 00 00`; `GET_CCP_VERSION ctr=27 major=2 minor=1` → `1B 27 02 01 00 00 00 00`; `SET_MTA ctr=23 mta=0 ext=2 address=0x34002000` → `02 23 00 02 34 00 20 00`; `DNLOAD ctr=23 size=5 d0..d4=10..14` → `03 23 05 10 11 12 13 14`; `UPLOAD ctr=23 size=4` → `04 23 04 00 00 00 00 00`; `DISCONNECT ctr=23 mode=0 station=0x0208` → `07 23 00 00 08 02 00 00`. The CRO is checked (`expect_cro`) before it is sent; the six frames are sent in the listed order. Expected ECU responses: `ACK` (first), `FF 00 27 02 01` (second), `FF 32 23` (third, unmapped address, AS-5), `FF 32 23` (DNLOAD, MTA0 still undefined, AS-8), `FF 32 23` (UPLOAD, MTA0 undefined, AS-8), `FF 32 23` (DISCONNECT, station 0x0208 ≠ 0x0200, AS-19) | 32, 33 | §12.1, §12.28, §12.5, §12.6, §12.8, §12.15 examples |
| CCP_UT_062 | Calibration use case (session log-in, block download, block upload, disconnect) via named commands | `CONNECT`; `GET_CCP_VERSION 2.1` → `FF 00 c 02 01`; `SET_MTA 0,0,0x00001000`; `DNLOAD size 5 (10..14)` → `… 00 00 00 10 05`; `SET_MTA 0,0,0x00001000`; `UPLOAD 5` → `… 10 11 12 13 14`; `DISCONNECT mode 1` → ACK | all | §14.1–§14.3 p.45 |

### 2.9 SHORT_UP (SW_SDD_1, 22, 24, 25, 36; CCP §12.9 p.24, §16.1 p.48; CR-001 AC-001 … AC-008)

Memory state: initially all `00` (RAM from `0x100`, ROM `0x00–0xFF`). "Fill" = `SET_MTA(n,0,0,A)` followed by `DNLOAD` to place known data; the DNLOAD response is checked as in §2.4. `SHORT_UP` data bytes beyond `size` in the DTO are don't care.

| ID | Title | Steps (stimulus → expected) | SDD | Spec / AC |
| --- | --- | --- | --- | --- |
| CCP_UT_063 | SHORT_UP before CONNECT is ignored | No CONNECT: `SHORT_UP(01,1,0,00001000)` → NONE | 2, 14, 25 | §12.1 p.15; AC-001 |
| CCP_UT_064 | Specification example CRO is encoded and decoded | `CONNECT(01)`; tester `SHORT_UP ctr=23 size=4 ext=0 address=0x12345678` is checked to produce `0F 23 04 00 12 34 56 78` (hex ctr 23) before sending → `FF 32 23 …` (address `0x12345678` is outside the ECU map, AS-5; the command is recognised, i.e. not `0x30`) | 1, 24, 36 | §12.9 p.24 example; AC-001, AC-005 |
| CCP_UT_065 | Upload from an explicit address | `CONNECT`; `SET_MTA(02,0,0,00001000)`; `DNLOAD(03,5,10 11 12 13 14)` → `FF 00 03 00 00 00 10 05`; `SHORT_UP(04,4,0,00001000)` → `FF 00 04 10 11 12 13 --` (address taken from the CRO, not from MTA0 = `0x1005`) | 20, 36 | §12.9 p.24; AC-001 … AC-003 |
| CCP_UT_066 | Block sizes 1 and 5 (boundaries) | `CONNECT`; `SET_MTA(02,0,0,00003000)`; `DNLOAD(03,5,A1 A2 A3 A4 A5)`; `SHORT_UP(04,1,0,00003002)` → `FF 00 04 A3 -- -- -- --`; `SHORT_UP(05,5,0,00003000)` → `FF 00 05 A1 A2 A3 A4 A5` | 36 | §12.9 p.24; AC-002, AC-006 |
| CCP_UT_067 | Block sizes 2 and 3 | `CONNECT`; `SET_MTA(02,0,0,00001000)`; `DNLOAD(03,5,01 02 03 04 05)`; `SHORT_UP(04,2,0,00001000)` → `FF 00 04 01 02 -- -- --`; `SHORT_UP(05,3,0,00001001)` → `FF 00 05 02 03 04 -- --` | 36 | §12.9 p.24; AC-002 |
| CCP_UT_068 | Invalid sizes 0, 6 and 255 are rejected | `CONNECT`; `SHORT_UP(02,0,0,00001000)` → `FF 32 02`; `SHORT_UP(03,6,0,00001000)` → `FF 32 03`; `SHORT_UP(04,FF,0,00001000)` → `FF 32 04` | 36 | §12.9 (size 1…5), §16.1 p.48 "block size >5"; AS-23; AC-005, AC-006 |
| CCP_UT_069 | A defined MTA0 is not changed by SHORT_UP | `CONNECT`; `SET_MTA(02,0,0,00002000)`; `DNLOAD(03,2,AA BB)` → `FF 00 03 00 00 00 20 02`; `SET_MTA(04,0,0,00002000)`; `SHORT_UP(05,1,0,00001000)` → `FF 00 05 00`; `UPLOAD(06,2)` → `FF 00 06 AA BB` (still reads from `0x2000`); `UPLOAD(07,1)` → `FF 00 07 00` (MTA0 moved only by UPLOAD) | 3, 20, 36 | §12.9 "MTA0 pointer remains unchanged"; AS-22; AC-004 |
| CCP_UT_070 | SHORT_UP works while MTA0 is undefined and leaves it undefined | `CONNECT`; `SHORT_UP(02,1,0,00001000)` → `FF 00 02 00`; `UPLOAD(03,1)` → `FF 32 03`; `DNLOAD(04,1,AA)` → `FF 32 04` | 3, 36 | AS-8, AS-22; AC-004 |
| CCP_UT_071 | A rejected SHORT_UP leaves MTA0 unchanged | `CONNECT`; `SET_MTA(02,0,0,00002000)`; `SHORT_UP(03,6,0,00001000)` → `FF 32 03`; `SHORT_UP(04,1,0,00010000)` → `FF 32 04`; `DNLOAD(05,1,BB)` → `FF 00 05 00 00 00 20 01` | 3, 19, 36 | AS-22; AC-004, AC-005 |
| CCP_UT_072 | Unmapped addresses are rejected | `CONNECT`; `SHORT_UP(02,1,0,00010000)` → `FF 32 02`; `SHORT_UP(03,1,0,00020000)` → `FF 32 03`; `SHORT_UP(04,1,0,7FFFFFFF)` → `FF 32 04` | 22, 36 | §16.1 p.48 "illegal base addr."; AS-24; AC-005 |
| CCP_UT_073 | End of memory: last byte readable, request running past the end rejected | `CONNECT`; `SET_MTA(02,0,0,0000FFFF)`; `DNLOAD(03,1,7E)` → `FF 00 03 00 00 01 00 00`; `SHORT_UP(04,1,0,0000FFFF)` → `FF 00 04 7E`; `SHORT_UP(05,2,0,0000FFFF)` → `FF 32 05`; `SHORT_UP(06,3,0,0000FFFE)` → `FF 32 06`; `SHORT_UP(07,2,0,0000FFFE)` → `FF 00 07 00 7E` | 22, 36 | §16.1; AS-24; AC-005, AC-006 |
| CCP_UT_074 | Unsupported address extensions are rejected | `CONNECT`; `SHORT_UP(02,1,1,00001000)` → `FF 32 02`; `SHORT_UP(03,1,FF,00001000)` → `FF 32 03`; `SHORT_UP(04,1,0,00001000)` → `FF 00 04 00` | 22, 36 | §16.1 "address ext."; AS-5, AS-24; AC-005 |
| CCP_UT_075 | Read-only memory is readable, also across the ROM/RAM boundary | `CONNECT`; `SET_MTA(02,0,0,00000100)`; `DNLOAD(03,2,11 22)`; `SHORT_UP(04,5,0,00000000)` → `FF 00 04 00 00 00 00 00`; `SHORT_UP(05,4,0,000000FE)` → `FF 00 05 00 00 11 22 --` | 22, 36 | AS-5, AS-11; AC-002, AC-006 |
| CCP_UT_076 | No wrap-around at 2^32 | `CONNECT`; `SHORT_UP(02,1,0,FFFFFFFF)` → `FF 32 02`; `SHORT_UP(03,2,0,FFFFFFFF)` → `FF 32 03` | 22, 36 | AS-24; AC-005, AC-006 |
| CCP_UT_077 | CTR echoed at boundary values | `CONNECT(01)`; `SHORT_UP(00,1,0,00001000)` → `FF 00 00 00`; `SHORT_UP(FF,1,0,00001000)` → `FF 00 FF 00`; `SHORT_UP(FE,0,0,00001000)` → `FF 32 FE` | 15, 36 | §7.2.2 p.8; AC-003 |
| CCP_UT_078 | SHORT_UP is a pure read | `CONNECT`; `SET_MTA(02,0,0,00001000)`; `DNLOAD(03,5,01 02 03 04 05)`; `SHORT_UP(04,5,0,00001000)` → `FF 00 04 01 02 03 04 05`; `SHORT_UP(05,5,0,00001000)` → same data; `SET_MTA(06,0,0,00001000)`; `UPLOAD(07,5)` → `FF 00 07 01 02 03 04 05` | 4, 36 | §12.9; AS-22; AC-004, AC-008 |

## 3. White-box cases (`test/ccp_ut_wb.py`; HAL replaced by test doubles)

| ID | Title | Stimulus → expected | SDD |
| --- | --- | --- | --- |
| CCP_UT_W01 | `ccp_init` returns True and establishes the initial state | After arbitrary prior activity, `ccp_init()` → `True`; `ccp_connected` is False, `ccp_mta == [None, None]`, `cro_queue == []`, `tx_pending is None`, `tx_retry_count == 0`, `ccp_memory` is `CCP_MEM_SIZE` bytes all zero | 2–6, 9 |
| CCP_UT_W02 | `ccp_receive` with no pending frame | `hal_can_read` returns `([], 0)` → returns 0, queue empty, `hal_can_read` called once | 7, 11 |
| CCP_UT_W03 | `ccp_receive` filters by CAN ID and length | Frames: wrong ID/8 bytes, correct ID/7 bytes, correct ID/8 bytes, then empty → returns 1, queue holds only the last valid frame | 11 |
| CCP_UT_W04 | `ccp_receive` respects queue capacity | 20 valid frames pending → first call returns 16 and 4 frames remain in the HAL; after one `ccp_process`, next call enqueues one more; no frame is lost | 5, 11 |
| CCP_UT_W05 | `ccp_build_crm` layout | `ccp_build_crm(0x00, 0x5A)` → `[FF,00,5A,0,0,0,0,0]`; `ccp_build_crm(0x32, 1, [1,2,3,4,5])` → `[FF,32,01,01,02,03,04,05]`; both length 8 | 15 |
| CCP_UT_W06 | `ccp_pack_u32` / `ccp_unpack_u32` | `ccp_pack_u32(0x34002000) == [0x34,0,0x20,0]`; `ccp_pack_u32(0x1_0000_0001) == [0,0,0,1]`; `ccp_unpack_u32([0x12,0x34,0x56,0x78]) == 0x12345678` | 23 |
| CCP_UT_W07 | `ccp_process` on empty queue | returns False, `hal_can_write` not called | 13 |
| CCP_UT_W08 | DTO is written with DTO ID and 8 bytes | Queue a valid CONNECT, `ccp_process()` → True; `hal_can_write` called once with `([FF,00,ctr,0,0,0,0,0], 0x211)` | 8, 12, 13 |
| CCP_UT_W09 | TX retry succeeds before the limit | `hal_can_write` returns False, False, True: `ccp_send_pending()` → False, False, True; DTO written 3 times, `tx_pending` None afterwards, counter reset | 6, 12 |
| CCP_UT_W10 | TX DTO dropped after `CCP_TX_RETRY_MAX` rejections | `hal_can_write` always False: results False, False, True; `tx_pending` None afterwards; 3 write attempts; next `ccp_background()` processes the next CRO | 6, 12 |
| CCP_UT_W11 | A pending DTO blocks processing of the next CRO | Two CONNECT CROs (CTR 1, 2) pending in the HAL; `hal_can_write` returns False, False, True, True. First `ccp_background()` → CRO 1 processed, 1 write attempt (rejected), CRO 2 still queued; second `ccp_background()` → retry rejected, CRO 2 **still queued**, 2 attempts; third `ccp_background()` → DTO 1 sent, then CRO 2 processed and its DTO sent; writes in order: DTO(CTR 1), DTO(CTR 1), DTO(CTR 1), DTO(CTR 2) with 4 calls in total, queue empty, `tx_pending` None | 10, 12, 13 |
| CCP_UT_W12 | SHORT_UP table entry and absence of side effects (CR-001) | `CCP_COMMAND_TABLE[0x0F]` is `ccp_cmd_short_up`; with a connected ECU, `ccp_mta == [[0, 0x2000], None]` and a filled memory, `ccp_dispatch([0F, 5, 4, 0, 0, 0, 0x20, 0])` returns `[FF, 00, 05, d0, d1, d2, d3, 00]` with the four bytes stored at `0x2000`; afterwards `ccp_mta`, `ccp_memory` and `ccp_connected` equal their values before the call; `ccp_dispatch([0F, 6, 6, 0, 0, 0, 0x20, 0])` returns `[FF, 32, 06, 0, 0, 0, 0, 0]` and again changes no state | 1, 24, 36 |

## 4. Coverage matrix

| SDD requirement | Cases |
| --- | --- |
| SW_SDD_1 (constants) | 001, 057, 063–064, W05, W08, W12 |
| SW_SDD_2 (`ccp_connected`) | 001, 005, 006, 008, 045, 047, W01 |
| SW_SDD_3 (`ccp_mta`) | 007, 011, 013, 021–023, 029, 041, 046, 047, 069–071, W01, W12 |
| SW_SDD_4 (memory) | 024, 030–033, 036, 042–044, 048, 065–067, 073, 075, 078, W01 |
| SW_SDD_5 (`cro_queue`) | 059, 060, W04, W11 |
| SW_SDD_6 (TX slot) | W09–W11, W01 |
| SW_SDD_7/8 (HAL) | W02, W08 (HAL used through test doubles; the host `can_hal` is exercised by every black-box case) |
| SW_SDD_9 (`ccp_init`) | W01 (and every case's setup) |
| SW_SDD_10 (`ccp_background`) | 059, 060, W11 |
| SW_SDD_11 (`ccp_receive`) | 057, 058, 060, W02–W04 |
| SW_SDD_12 (`ccp_send_pending`) | W08–W11 |
| SW_SDD_13 (`ccp_process`) | W07, W08, W11 |
| SW_SDD_14 (`ccp_dispatch`) | 008, 053–056 |
| SW_SDD_15 (`ccp_build_crm`) | 001, 004, W05 |
| SW_SDD_16 (CONNECT) | 001–007, 051 |
| SW_SDD_17 (GET_CCP_VERSION) | 004, 009–011 |
| SW_SDD_18 (SET_MTA) | 012–023 |
| SW_SDD_19 (DNLOAD) | 024–035 |
| SW_SDD_20 (UPLOAD) | 036–044, 065, 069, 078 |
| SW_SDD_21 (DISCONNECT) | 045–052 |
| SW_SDD_22 (memory check) | 016–020, 030–033, 042–044, 072–076 |
| SW_SDD_23 (pack/unpack) | W06 (and every address-bearing case) |
| SW_SDD_24 (command table) | 053–055 (negative), every command case (positive), 064, W12 |
| SW_SDD_25 (error policy) | 005, 006, 008, 014–016, 030, 053, 057, 058, 063, 068, 071–076 |
| SW_SDD_26/27 (flow/state) | 006, 045–047, 051 |
| SW_SDD_28 (timing 25 ms) | **not covered** — platform dependent (AS-15) |
| SW_SDD_29 (host launcher) | exercised by the `ipc` backend of every black-box case |
| SW_SDD_30/31 (IPC, HAL) | exercised by every black-box case in the `ipc` backend |
| SW_SDD_32/33 (tester, cmds.json) | 061, 062, 064 |
| SW_SDD_34/35 (runner, data schema) | informative; implicitly exercised |
| SW_SDD_36 (SHORT_UP) | 063–078, W12 |

## 5. Open points / undefined behavior (not tested as normative)

* Behavior for a desired CCP version different from 2.1 (AS-9), size 0 (AS-7), undefined MTA0 (AS-8), non-8-byte frames (AS-4), foreign station addresses (AS-6, AS-18), unsupported-command code (AS-10) and TX retry policy (AS-16) is **design-defined** because CCP leaves it open. Cases 005–007, 010, 026, 029, 040, 041, 054, 055, 058, 068, 070, 074, 076 and W09–W11 verify the SDD decision (AS-5 … AS-25), not a CCP requirement. SHORT_UP: the 0x33 return code is not generated (AS-25) and therefore not tested.
* The 25 ms acknowledge timeout (CCP §10 p.13) cannot be demonstrated in host tests.
* Tests of commands outside the seven-command scope (original six plus SHORT_UP) are intentionally absent; only their rejection (`0x30`) is tested.
