# Software Design Document — CCP 2.1 ECU-side Component (Python 3)

## History

| Date | Change |
| --- | --- |
| 2026-12-06 | Initial CREATE of the SDD for the six-command baseline (CONNECT, GET_CCP_VERSION, SET_MTA, DNLOAD, UPLOAD, DISCONNECT) and the host-test support modules. |
| 2026-12-06 | UPDATE for CR-001: added command SHORT_UP (0x0F, CCP §12.9 p.24) — new SW_SDD_36; revised SW_SDD_1, 3, 24, 25, 32, 33, §1, §2.1, §6, AS-10; new assumptions AS-22 … AS-25. MTA0 is not affected by SHORT_UP. |
| 2026-12-07 | UPDATE for CR-002: added command DNLOAD_6 (0x23, CCP §12.7 p.22) — new SW_SDD_37; revised SW_SDD_1, 3, 4, 24, 25, 28, 32, 33, §1, §2.1, §6, AS-10; new assumptions AS-26 … AS-30. DNLOAD_6 writes 6 bytes at MTA0 and post-increments MTA0 by 6. |

## 1. Purpose, scope and references

This document specifies the design of the ECU-side (slave) implementation of the **CAN Calibration Protocol (CCP) Version 2.1** in Python 3. It is derived from `spec/ccp211_une.pdf` (CCP 2.1, 18-Feb-1999) and `guidelines/sdd_guidelines.md`.

Page references `p.N` are the **printed** page numbers of the CCP document (PDF page = printed page + 3).

**Supported commands (initial six-command baseline plus SHORT_UP added by CR-001 and DNLOAD_6 added by CR-002; exactly eight):**

| Command | Code | CCP section |
| --- | --- | --- |
| CONNECT | 0x01 | §12.1, p.15 |
| SET_MTA | 0x02 | §12.5, p.20 |
| DNLOAD | 0x03 | §12.6, p.21 |
| DNLOAD_6 (optional command) | 0x23 | §12.7, p.22 |
| UPLOAD | 0x04 | §12.8, p.23 |
| SHORT_UP (optional command) | 0x0F | §12.9, p.24 |
| DISCONNECT | 0x07 | §12.15, p.30 |
| GET_CCP_VERSION | 0x1B | §12.28, p.43 |

All other CCP commands are out of scope (see Assumption AS-10). The component is a bare-metal-style module: a background loop calls `ccp_background()` repeatedly; the CAN driver is accessed only through `hal_can_read()` / `hal_can_write()`.

Naming of the design requirements: `SW_SDD_<n>`. Requirements of the production component are SW_SDD_1 … SW_SDD_29, SW_SDD_36 (added by CR-001) and SW_SDD_37 (added by CR-002), without renumbering existing IDs; host-test support modules are SW_SDD_30 … SW_SDD_35.

## 2. Protocol summary used by the design

* **CRO** (tester → ECU): 8 bytes; byte 0 = command code `CMD`, byte 1 = command counter `CTR`, bytes 2..7 parameters (§7.2.1, p.7). DLC is always 8.
* **DTO / CRM** (ECU → tester): 8 bytes; byte 0 = PID `0xFF` (command return message), byte 1 = command return code `ERR`, byte 2 = `CTR` copied from the CRO, bytes 3..7 command-specific data (§7.2.2, p.8). Unused ("don't care") bytes are transmitted as `0x00` (AS-12).
* A slave does not respond to any command unless it has been addressed by a prior CONNECT with the correct station address (§12.1, p.15).
* Return codes used by this design (§11, p.14): `0x00` acknowledge, `0x30` unknown command, `0x32` parameter(s) out of range, `0x33` access denied.
* Byte order of multi-byte data is **not defined by CCP** (§7.1, p.6), except station addresses which are little-endian (Intel). This design uses **big-endian (Motorola)** order for the 32-bit MTA address, as in the specification examples (e.g. 0x34002000 → `34 00 20 00`, p.20/21), and little-endian for station addresses (AS-2).

### 2.1 CRO / DTO encodings (design baseline)

| Command | CRO bytes 2..7 | Positive DTO bytes 3..7 | Spec |
| --- | --- | --- | --- |
| CONNECT | b2,b3 = station address (LE); b4..b7 don't care | don't care | §12.1 p.15 |
| GET_CCP_VERSION | b2 = desired main version, b3 = desired release; b4..b7 don't care | b3 = main version (2), b4 = release (1); b5..b7 don't care | §12.28 p.43 |
| SET_MTA | b2 = MTA number (0,1), b3 = address extension, b4..b7 = address (BE) | don't care | §12.5 p.20 |
| DNLOAD | b2 = size (1..5), b3..b7 = data | b3 = MTA0 extension, b4..b7 = MTA0 address after post-increment (BE) | §12.6 p.21 |
| DNLOAD_6 | b2..b7 = 6 data bytes (no size field) | b3 = MTA0 extension, b4..b7 = MTA0 address after post-increment by 6 (BE) | §12.7 p.22 |
| UPLOAD | b2 = size (1..5), b3..b7 don't care | b3..b3+size-1 = data (size bytes) | §12.8 p.23 |
| SHORT_UP | b2 = size (1..5), b3 = address extension, b4..b7 = source address (BE) | b3..b3+size-1 = data (size bytes); MTA0 unchanged | §12.9 p.24 |
| DISCONNECT | b2 = 0x00 temporary / 0x01 end of session, b3 don't care, b4,b5 = station address (LE), b6,b7 don't care | don't care | §12.15 p.30 |

## 3. Design requirements — constants and data

### SW_SDD_1 — Protocol constants
Type: Module constants
Description:

| Name | Value | Meaning / source |
| --- | --- | --- |
| `CCP_CRO_CAN_ID` | `0x210` | CAN ID of CRO frames (AS-1; §7.1 p.6 – assigned by description file) |
| `CCP_DTO_CAN_ID` | `0x211` | CAN ID of DTO frames (AS-1) |
| `CCP_STATION_ADDRESS` | `0x0200` | Station address of this ECU (AS-1) |
| `CCP_VERSION_MAJOR` / `CCP_VERSION_MINOR` | `2` / `1` | Implemented protocol version (§8 p.12, §12.28 p.43) |
| `CCP_FRAME_LENGTH` | `8` | CRO/DTO length (§7.2 p.7/8) |
| `CCP_PID_CRM` | `0xFF` | Packet ID of a command return message (§7.2.2 p.8) |
| `CCP_CMD_CONNECT`, `CCP_CMD_SET_MTA`, `CCP_CMD_DNLOAD`, `CCP_CMD_DNLOAD_6`, `CCP_CMD_UPLOAD`, `CCP_CMD_SHORT_UP`, `CCP_CMD_DISCONNECT`, `CCP_CMD_GET_CCP_VERSION` | `0x01, 0x02, 0x03, 0x23, 0x04, 0x0F, 0x07, 0x1B` | Command codes (§10 p.13) |
| `CCP_CRC_OK`, `CCP_CRC_UNKNOWN_COMMAND`, `CCP_CRC_OUT_OF_RANGE`, `CCP_CRC_ACCESS_DENIED` | `0x00, 0x30, 0x32, 0x33` | Command return codes (§11 p.14) |
| `CCP_CRO_QUEUE_SIZE` | `16` | Capacity of `cro_queue` |
| `CCP_RX_READ_MAX` | `16` | Maximum `hal_can_read()` calls per `ccp_receive()` call |
| `CCP_TX_RETRY_MAX` | `3` | Maximum transmission attempts per DTO (AS-16) |
| `CCP_MAX_BLOCK` | `5` | Maximum DNLOAD/UPLOAD/SHORT_UP block size in bytes (§12.6 p.21; §16.1 p.48); not applicable to DNLOAD_6 |
| `CCP_DNLOAD6_SIZE` | `6` | Fixed data length of DNLOAD_6 (§12.7 p.22) |
| `CCP_MEM_SIZE` | `0x10000` | Size of the simulated memory in bytes |
| `CCP_MEM_MAP` | see SW_SDD_4 | Memory region table |

### SW_SDD_2 — Global variable `ccp_connected`
Type: Global variable
Name: `ccp_connected: bool`
Description: `True` while the logical connection to the tester is established (after a valid CONNECT, until a DISCONNECT or a CONNECT addressed to another station). While `False`, all commands except CONNECT are ignored without response (§12.1 p.15).
Initial value: `False`.

### SW_SDD_3 — Global variable `ccp_mta`
Type: Global variable
Name: `ccp_mta: List[Optional[List[int]]]`
Description: Memory Transfer Addresses MTA0 and MTA1 (§12.5 p.20). Element *n* is `None` while MTA*n* is undefined, otherwise `[extension, address]` with `extension` 0..255 and `address` 0..0xFFFFFFFF. MTA0 is used by DNLOAD, DNLOAD_6 and UPLOAD; SHORT_UP neither uses nor modifies MTA0 or MTA1 (AS-22). MTA1 is accepted and stored by SET_MTA but not used by any supported command (it belongs to MOVE, AS-10).
Size: exactly 2 elements.
Initial value: `[None, None]`.

### SW_SDD_4 — Global data `ccp_memory` and `CCP_MEM_MAP`
Type: Global variables
Names: `ccp_memory: bytearray` (size `CCP_MEM_SIZE`, initially all zero); `CCP_MEM_MAP: List[Tuple[int, int, int, bool]]`
Description: Simulated ECU memory addressable by DNLOAD/DNLOAD_6/UPLOAD/SHORT_UP. Each `CCP_MEM_MAP` entry is `(extension, start_address, end_address_exclusive, writable)`:

| Entry | Extension | Address range | Writable |
| --- | --- | --- | --- |
| 0 | 0 | `0x00000000 … 0x000000FF` | no (read-only, "ROM") |
| 1 | 0 | `0x00000100 … 0x0000FFFF` | yes (RAM) |

Because the map starts at address 0 with extension 0, the index into `ccp_memory` equals the address (AS-5).

### SW_SDD_5 — Global variable `cro_queue`
Type: Global variable
Name: `cro_queue: List[List[int]]`
Description: FIFO of received, accepted CROs, each a list of exactly 8 integers (0..255).
Size: at most `CCP_CRO_QUEUE_SIZE` (16) messages × 8 bytes.

### SW_SDD_6 — Global variables `tx_pending`, `tx_retry_count`
Type: Global variables
Names: `tx_pending: Optional[List[int]]` (DTO awaiting transmission or `None`), `tx_retry_count: int` (failed transmission attempts for `tx_pending`).
Description: Single-slot transmit buffer that lets the component retry a DTO when `hal_can_write()` returns `False` (non-blocking HAL).

## 4. Design requirements — functions

All functions reside in module `ccp_ecu` (`src/ccp_ecu.py`). Docstrings below are the normative interface documentation; the implementation shall carry equivalent docstrings.

### SW_SDD_7 — Platform interface `hal_can_read` (provided by `can_hal`)
Type: Platform function (not implemented in `ccp_ecu`; imported with `from can_hal import hal_can_read, hal_can_write`)
Signature: `def hal_can_read() -> Tuple[List[int], int]`
Contract (unchanged from `guidelines/sdd_guidelines.md`): non-blocking, consumes at most one frame; returns `(buff, can_id)`; `buff` has at most 8 integers 0..255 and is **empty if no frame is pending**; `can_id` is an 11-bit identifier. No third return value is introduced. The value of `can_id` when `buff == []` is unspecified and shall be ignored by `ccp_ecu` (AS-3).

### SW_SDD_8 — Platform interface `hal_can_write` (provided by `can_hal`)
Type: Platform function
Signature: `def hal_can_write(buff: List[int], can_id: int) -> bool`
Contract: non-blocking; `buff` has at most 8 integers 0..255 and is not modified; `can_id` is 0x000..0x7FF; returns `True` if accepted for transmission and `False` if rejected (nothing queued). `True` does not indicate bus delivery.

### SW_SDD_9 — `ccp_init`
Signature: `def ccp_init() -> bool`
```python
"""Initialize the CCP component at ECU start-up.

Resets all protocol state: ccp_connected = False, ccp_mta = [None, None],
cro_queue emptied, tx_pending = None, tx_retry_count = 0, and ccp_memory
filled with zero bytes.

Returns:
    bool: True on success (always, since no resource can fail to initialize).
"""
```
Failure behavior: none defined; the function does not touch the CAN driver.

### SW_SDD_10 — `ccp_background`
Signature: `def ccp_background() -> None`
```python
"""Run one pass of CCP processing; to be called repeatedly by the background loop.

Steps: (1) ccp_receive(); (2) ccp_send_pending(); (3) only if no DTO remains
pending, ccp_process() (at most one CRO is handled per call).

Returns:
    None.
"""
```
Rationale: bounded execution time per call and in-order DTO transmission (AS-17).

### SW_SDD_11 — `ccp_receive`
Signature: `def ccp_receive() -> int`
```python
"""Read pending CAN frames and enqueue valid CROs.

Calls hal_can_read() at most CCP_RX_READ_MAX times, stopping early when it
returns an empty buff or when cro_queue holds CCP_CRO_QUEUE_SIZE entries
(remaining frames stay in the driver, so no CRO is dropped by this function).
A frame is enqueued only if can_id == CCP_CRO_CAN_ID and len(buff) == 8
(CCP_FRAME_LENGTH); every other frame is discarded without response (AS-4).

Returns:
    int: Number of CROs appended to cro_queue by this call.
"""
```
Spec: §7.2.1 p.7 (DLC always 8; CRO has its own message object).

### SW_SDD_12 — `ccp_send_pending`
Signature: `def ccp_send_pending() -> bool`
```python
"""Try to transmit the DTO held in tx_pending.

If tx_pending is None, returns True. Otherwise calls
hal_can_write(tx_pending, CCP_DTO_CAN_ID). On True the slot is cleared and
tx_retry_count reset. On False tx_retry_count is incremented; once it reaches
CCP_TX_RETRY_MAX the DTO is dropped (slot cleared, counter reset) (AS-16).

Returns:
    bool: True if no DTO remains pending after the call, False if the DTO
    stays pending for a later retry.
"""
```

### SW_SDD_13 — `ccp_process`
Signature: `def ccp_process() -> bool`
```python
"""Process at most one queued CRO.

Pops the oldest CRO from cro_queue, passes it to ccp_dispatch(), and if a DTO
is returned stores it in tx_pending and calls ccp_send_pending().

Precondition: tx_pending is None (guaranteed by ccp_background()).

Returns:
    bool: True if a CRO was taken from the queue, False if the queue was empty.
"""
```

### SW_SDD_14 — `ccp_dispatch`
Signature: `def ccp_dispatch(cro: List[int]) -> Optional[List[int]]`
```python
"""Decode a CRO and execute the addressed command.

Rules (in order):
 1. If len(cro) != 8: return None.
 2. If cro[0] == CCP_CMD_CONNECT: execute ccp_cmd_connect (works in any state).
 3. Else if not ccp_connected: return None (no response, CCP 12.1).
 4. Else look up cro[0] in CCP_COMMAND_TABLE and execute the handler.
 5. Unknown / unsupported command code: return a CRM with CCP_CRC_UNKNOWN_COMMAND
    (0x30) and the CRO's CTR (AS-10).

Parameters:
    cro (List[int]): 8 bytes (0..255).

Returns:
    Optional[List[int]]: The 8-byte DTO to transmit, or None if no response
    shall be sent.
"""
```

### SW_SDD_15 — `ccp_build_crm`
Signature: `def ccp_build_crm(err: int, ctr: int, payload: Optional[List[int]] = None) -> List[int]`
```python
"""Build a command return message (DTO with PID 0xFF).

Parameters:
    err (int): Command return code (byte 1).
    ctr (int): Command counter copied from the CRO (byte 2).
    payload (Optional[List[int]]): Up to 5 bytes for DTO bytes 3..7.

Returns:
    List[int]: 8 integers: [0xFF, err, ctr, *payload, 0 ...] padded with 0x00.
"""
```
Spec: §7.2.2 p.8.

### SW_SDD_16 — `ccp_cmd_connect`
Signature: `def ccp_cmd_connect(cro: List[int]) -> Optional[List[int]]`
```python
"""Execute CONNECT (CCP 12.1, p.15).

station = cro[2] | (cro[3] << 8)  (little-endian).
 * station == CCP_STATION_ADDRESS: ccp_connected = True; return CRM(0x00, CTR).
   A CONNECT while already connected is acknowledged and changes no other state.
 * station != CCP_STATION_ADDRESS: this ECU is not addressed; ccp_connected is
   set to False (temporary disconnect, state such as MTA is kept) and None is
   returned (no response) (AS-6, AS-18).

Returns:
    Optional[List[int]]: CRM or None.
"""
```

### SW_SDD_17 — `ccp_cmd_get_ccp_version`
Signature: `def ccp_cmd_get_ccp_version(cro: List[int]) -> Optional[List[int]]`
```python
"""Execute GET_CCP_VERSION (CCP 12.28, p.43).

The desired version in cro[2], cro[3] is accepted but not evaluated; the CRM
is always positive and reports the implemented version:
CRM(0x00, CTR, [CCP_VERSION_MAJOR, CCP_VERSION_MINOR]) (AS-9).
No protocol state is changed.
"""
```

### SW_SDD_18 — `ccp_cmd_set_mta`
Signature: `def ccp_cmd_set_mta(cro: List[int]) -> Optional[List[int]]`
```python
"""Execute SET_MTA (CCP 12.5, p.20).

mta_no = cro[2]; ext = cro[3]; addr = big-endian 32-bit value of cro[4..7].
 * mta_no not in (0, 1): CRM(CCP_CRC_OUT_OF_RANGE).
 * (ext, addr) not mapped in CCP_MEM_MAP (checked with
   ccp_check_memory_access(ext, addr, 1, False)): CRM(CCP_CRC_OUT_OF_RANGE).
   (CCP 16.1, p.48: illegal MTA#, base address, address extension.)
 * Otherwise ccp_mta[mta_no] = [ext, addr]; CRM(CCP_CRC_OK).
On any error the previous MTA values are unchanged. SET_MTA does not test
writability (that is checked by DNLOAD).
"""
```

### SW_SDD_19 — `ccp_cmd_dnload`
Signature: `def ccp_cmd_dnload(cro: List[int]) -> Optional[List[int]]`
```python
"""Execute DNLOAD (CCP 12.6, p.21).

size = cro[2]. Checks, in order (first failing check determines the response;
no state is changed on error):
 1. size not in 1..CCP_MAX_BLOCK: CRM(CCP_CRC_OUT_OF_RANGE) (CCP 16.1 p.48; size 0: AS-7).
 2. ccp_mta[0] is None: CRM(CCP_CRC_OUT_OF_RANGE) (AS-8).
 3. err = ccp_check_memory_access(ext, addr, size, True); if err != 0: CRM(err)
    (0x32 if any target byte is unmapped, else 0x33 if any is read-only; CCP 16.1).
On success: cro[3:3+size] is copied to ccp_memory[addr:addr+size], MTA0 address is
post-incremented by size (modulo 2**32), and the CRM is
CRM(0x00, CTR, [ext, addr_new >> 24, addr_new >> 16, addr_new >> 8, addr_new] & 0xFF),
i.e. the extension and post-incremented address big-endian. Data bytes beyond
'size' are ignored.
"""
```

### SW_SDD_20 — `ccp_cmd_upload`
Signature: `def ccp_cmd_upload(cro: List[int]) -> Optional[List[int]]`
```python
"""Execute UPLOAD (CCP 12.8, p.23).

size = cro[2]. Checks in order, without state change on error:
 1. size not in 1..CCP_MAX_BLOCK: CRM(CCP_CRC_OUT_OF_RANGE) (AS-7).
 2. ccp_mta[0] is None: CRM(CCP_CRC_OUT_OF_RANGE) (AS-8).
 3. ccp_check_memory_access(ext, addr, size, False) != 0: CRM(CCP_CRC_OUT_OF_RANGE).
On success the CRM is CRM(0x00, CTR, ccp_memory[addr:addr+size]) (data in DTO
bytes 3..3+size-1, remaining bytes 0x00) and MTA0 address is post-incremented by
size. The new MTA0 is not reported in the DTO. Read-only memory is readable (AS-11).
"""
```

### SW_SDD_21 — `ccp_cmd_disconnect`
Signature: `def ccp_cmd_disconnect(cro: List[int]) -> Optional[List[int]]`
```python
"""Execute DISCONNECT (CCP 12.15, p.30).

mode = cro[2]; station = cro[4] | (cro[5] << 8) (little-endian). Checks in order:
 1. mode not in (0x00, 0x01): CRM(CCP_CRC_OUT_OF_RANGE) (CCP 16.1: invalid temporary disconnect parameter).
 2. station != CCP_STATION_ADDRESS: CRM(CCP_CRC_OUT_OF_RANGE) (CCP 16.1: invalid station address) (AS-19).
On error the connection state is unchanged (ECU remains connected).
Success: the positive CRM is built first; then
 * mode 0x00 (temporary): ccp_connected = False; MTA values are retained.
 * mode 0x01 (end of session): ccp_connected = False and ccp_mta = [None, None]
   (all session state invalidated, AS-20).
"""
```

### SW_SDD_22 — `ccp_check_memory_access`
Signature: `def ccp_check_memory_access(ext: int, addr: int, size: int, write: bool) -> int`
```python
"""Validate access to size bytes starting at (ext, addr).

Every byte address addr .. addr+size-1 is looked up in CCP_MEM_MAP.

Returns:
    int: CCP_CRC_OUT_OF_RANGE (0x32) if any byte is not mapped;
         else CCP_CRC_ACCESS_DENIED (0x33) if write is True and any byte lies in
         a read-only region; else CCP_CRC_OK (0x00).
"""
```

### SW_SDD_23 — `ccp_pack_u32` / `ccp_unpack_u32`
Signatures: `def ccp_pack_u32(value: int) -> List[int]`, `def ccp_unpack_u32(data: List[int]) -> int`
Description: `ccp_pack_u32` returns the 4 bytes of `value & 0xFFFFFFFF`, most significant byte first. `ccp_unpack_u32` converts 4 bytes (most significant first) to an integer. (Design assumption AS-2.)

### SW_SDD_24 — Command table `CCP_COMMAND_TABLE`
Type: Global constant
Name: `CCP_COMMAND_TABLE: Dict[int, Callable[[List[int]], Optional[List[int]]]]`
Content: `{0x01: ccp_cmd_connect, 0x02: ccp_cmd_set_mta, 0x03: ccp_cmd_dnload, 0x04: ccp_cmd_upload, 0x07: ccp_cmd_disconnect, 0x0F: ccp_cmd_short_up, 0x1B: ccp_cmd_get_ccp_version, 0x23: ccp_cmd_dnload_6}`. Exactly the eight supported commands.

### SW_SDD_25 — Error and response policy
Summarizes the observable behavior (each row is a normative design rule):

| Situation | Behavior | Source |
| --- | --- | --- |
| Frame with `can_id != CCP_CRO_CAN_ID` | Discarded, no response | §7.1 |
| Frame with length ≠ 8 | Discarded, no response (AS-4) | §7.2.1 p.7 |
| Command other than CONNECT while `ccp_connected` is `False` | No response | §12.1 p.15 |
| CONNECT with other station address | No response; ECU becomes (temporarily) disconnected | §12.1 p.15, AS-6/AS-18 |
| Unknown / unsupported command (connected) | CRM `0x30` | §11 p.14, AS-10 |
| Parameter errors (MTA number, address, block size, DISCONNECT parameter/station) | CRM `0x32`, no state change | §11, §16.1 p.48 |
| SHORT_UP with size ∉ 1..5, any byte of `addr … addr+size-1` unmapped for the extension, or unsupported address extension | CRM `0x32`, no state change (MTA0 unchanged) | §12.9 p.24, §16.1 p.48, AS-23, AS-24 |
| SHORT_UP success | CRM `0x00` with the data; MTA0/MTA1 and memory unchanged; independent of MTA0 | §12.9 p.24, AS-22 |
| DNLOAD into read-only memory | CRM `0x33`, no state change | §11, §16.1 p.48 |
| DNLOAD_6 with MTA0 undefined, or any of the 6 target bytes unmapped (including unsupported address extension or running past the end of memory) | CRM `0x32`, no state change (memory, MTA0 unchanged) | §12.7 p.22, §16.1 p.48, AS-8, AS-29, AS-30 |
| DNLOAD_6 with any of the 6 target bytes in read-only memory (all bytes mapped) | CRM `0x33`, no state change | §11, §16.1 p.48, AS-29 |
| DNLOAD_6 success | 6 bytes written at MTA0; MTA0 post-incremented by 6; CRM `0x00` with MTA0 extension and new address; MTA1 unchanged | §12.7 p.22, AS-26 |
| DNLOAD_6 frame with length ≠ 8 | Discarded, no response (AS-4); there is no size field to validate | §7.2.1 p.7, AS-27 |
| DTO transmission rejected by HAL | Retry up to `CCP_TX_RETRY_MAX` attempts, then drop | AS-16 |
| CTR | Echoed unchanged in every CRM; not validated | §7.2.2 p.8, AS-14 |

Return codes of categories C0–C2 (0x01, 0x10–0x12, 0x18–0x19, 0x20–0x23) and `0x31`, `0x34`, `0x35`, `0x36` are never generated by this design (AS-13).

### SW_SDD_26 — Background loop flowchart
```text
                +--------------------+
                |  ECU start-up      |
                +---------+----------+
                          v
                +--------------------+
                |  ccp_init()        |  SW_SDD_9
                +---------+----------+
                          v
        +----------------------------------------+
  +---->|  ccp_background()                      |  SW_SDD_10
  |     +-------------------+--------------------+
  |                         v
  |     +----------------------------------------+
  |     | ccp_receive(): up to 16 x hal_can_read |  SW_SDD_11
  |     |  frame empty?  --yes--> stop reading   |
  |     |  can_id==CRO ID and len==8? --no--> discard
  |     |  --yes--> append to cro_queue (max 16) |
  |     +-------------------+--------------------+
  |                         v
  |     +----------------------------------------+
  |     | ccp_send_pending(): tx_pending set?    |  SW_SDD_12
  |     |  hal_can_write ok -> clear slot        |
  |     |  rejected -> retry++ (drop at 3)       |
  |     +-------------------+--------------------+
  |           DTO still pending? --yes--> end of pass
  |                         | no
  |                         v
  |     +----------------------------------------+
  |     | ccp_process(): cro_queue empty?        |  SW_SDD_13
  |     |  --yes--> end of pass                  |
  |     |  --no--> pop oldest CRO                |
  |     +-------------------+--------------------+
  |                         v
  |     +----------------------------------------+
  |     | ccp_dispatch(cro)                      |  SW_SDD_14
  |     |  CONNECT? --yes--> ccp_cmd_connect     |
  |     |  not ccp_connected? --yes--> None      |
  |     |  table lookup -> ccp_cmd_* handler     |
  |     |  unknown --> CRM 0x30                  |
  |     +-------------------+--------------------+
  |                         v
  |           DTO is None? --yes--> end of pass
  |                         | no
  |                         v
  |     +----------------------------------------+
  |     | tx_pending = DTO; ccp_send_pending()   |
  |     +-------------------+--------------------+
  |                         v
  +-------------------- end of pass
```

### SW_SDD_27 — State model
| State | `ccp_connected` | Entered by | Left by |
| --- | --- | --- | --- |
| DISCONNECTED (initial) | False | `ccp_init`, DISCONNECT (either mode), CONNECT to a foreign station | CONNECT with `CCP_STATION_ADDRESS` |
| CONNECTED | True | CONNECT with `CCP_STATION_ADDRESS` | see left column above |

The session-state diagram of CCP §13 (p.44) (cold start, calibration data init, DAQ init, running, fault) is not modelled because no command of the baseline triggers those transitions (AS-13). End-of-session DISCONNECT resets `ccp_mta`; temporary DISCONNECT and CONNECT-to-foreign-station keep it.

### SW_SDD_28 — Timing
CCP requires the ACK within 25 ms for the supported commands (§10, p.13). The design handles one CRO per `ccp_background()` pass with O(1) work (at most 6 bytes copied). Meeting 25 ms is therefore a property of the background-loop period on the target platform and is **not verifiable** in host tests (AS-15).

### SW_SDD_29 — Host launcher `main`
Signature: `def main(argv: Optional[List[str]] = None) -> int`
Description (host test only; not used on the target): parse `--ecu-port <int>` (default `45010`) and `--tester-port <int>` (default `45011`); configure `can_hal` with a `ccp_ipc.UdpEndpoint(local_port=ecu_port, peer_port=tester_port)`; call `ccp_init()`; print the line `CCP_ECU_READY` (flushed); then loop calling `ccp_background()` followed by a short sleep (≤ 1 ms) until interrupted (Ctrl-C), returning 0.

### SW_SDD_36 — `ccp_cmd_short_up` (added by CR-001)
Signature: `def ccp_cmd_short_up(cro: List[int]) -> Optional[List[int]]`
```python
"""Execute SHORT_UP (CCP 12.9, p.24).

size = cro[2]; ext = cro[3]; addr = big-endian 32-bit value of cro[4..7]
(AS-2). Checks in order, without any state change on error:
 1. size not in 1..CCP_MAX_BLOCK: CRM(CCP_CRC_OUT_OF_RANGE) (CCP 16.1 p.48;
    size 0: AS-23).
 2. ccp_check_memory_access(ext, addr, size, False) != 0:
    CRM(CCP_CRC_OUT_OF_RANGE) (illegal address / address extension, CCP 16.1
    p.48; AS-24). Read-only memory is readable (AS-11); no wrap-around at 2**32.
On success the CRM is CRM(0x00, CTR, ccp_memory[addr:addr+size]) (data in DTO
bytes 3..3+size-1, remaining bytes 0x00). The command does not use, test or
modify ccp_mta (MTA0 and MTA1 remain unchanged, also while MTA0 is undefined)
and does not modify ccp_memory (AS-22). The access check is performed before
the memory is read. CCP_CRC_ACCESS_DENIED is not generated (AS-25).

Returns:
    Optional[List[int]]: CRM.
"""
```
Spec: §12.9 p.24 (CRO/DTO layout, "The MTA0 pointer remains unchanged"), §16.1 p.48, §10 p.13 (optional command).

### SW_SDD_37 — `ccp_cmd_dnload_6` (added by CR-002)
Signature: `def ccp_cmd_dnload_6(cro: List[int]) -> Optional[List[int]]`
```python
"""Execute DNLOAD_6 (CCP 12.7, p.22).

The CRO carries no size field: data = cro[2:8], i.e. exactly CCP_DNLOAD6_SIZE
(6) bytes, and every one of them is data (AS-26). Checks in order (the first
failing check determines the response; no state is changed on error):
 1. ccp_mta[0] is None: CRM(CCP_CRC_OUT_OF_RANGE) (AS-8).
 2. err = ccp_check_memory_access(ext, addr, CCP_DNLOAD6_SIZE, True) with
    (ext, addr) = ccp_mta[0]; if err != 0: CRM(err) (0x32 if any of the 6 target
    bytes is unmapped, including an unsupported address extension or a block
    running past the end of memory; else 0x33 if any is read-only; AS-29,
    AS-30; CCP 16.1 p.48). The check covers all 6 bytes before any byte is
    written, so there is no partial write.
On success cro[2:8] is copied to ccp_memory[addr:addr+6], the MTA0 address is
post-incremented by 6 (modulo 2**32), and the CRM is
CRM(0x00, CTR, [ext] + ccp_pack_u32(addr_new)), i.e. the MTA0 extension and the
post-incremented address, big-endian (DTO bytes 3..7). MTA1 is neither used nor
modified. CCP_MAX_BLOCK does not apply. A CRO whose length is not 8 never
reaches this function (SW_SDD_11, SW_SDD_14, AS-27).

Returns:
    Optional[List[int]]: CRM.
"""
```
Spec: §12.7 p.22 (CRO/DTO layout, post-increment by 6), §12.5 p.20 (MTA0 is used by DNLOAD_6), §10 p.13 (optional command, 25 ms), §16.1 p.48.

## 5. Design requirements — host-test support modules

These modules exist only for host testing (`guidelines/codegen_guidelines.md` §4). The ECU module depends on them only through `can_hal`.

### SW_SDD_30 — `ccp_ipc` (IPC layer)
**Choice and rationale:** localhost **UDP datagrams**. One datagram carries one CAN frame, preserving message boundaries like CAN; the standard library suffices; it is non-blocking, cross-platform (Windows/Linux) and works between independent processes. 
Datagram schema: bytes 0..1 = CAN ID (big-endian, 0..0x7FF); bytes 2..9 = 0..8 data bytes. Datagrams violating this are dropped.
Interface:
* Constants `LOOPBACK = "127.0.0.1"`, `DEFAULT_ECU_PORT = 45010`, `DEFAULT_TESTER_PORT = 45011`.
* `encode_frame(can_id: int, data: List[int]) -> bytes`; `decode_frame(datagram: bytes) -> Optional[Tuple[int, List[int]]]`.
* `class UdpEndpoint(local_port: int, peer_port: int)` with `send(can_id: int, data: List[int]) -> bool` (False on invalid frame or socket error), `recv(timeout: float = 0.0) -> Optional[Tuple[int, List[int]]]` (None if nothing received within `timeout` seconds), `close() -> None`. The ECU side is `UdpEndpoint(ecu_port, tester_port)`, the tester side `UdpEndpoint(tester_port, ecu_port)`.
* `class InProcessEndpoint` and `make_inprocess_pair() -> Tuple[InProcessEndpoint, InProcessEndpoint]` returning `(ecu_side, tester_side)` with identical `send`/`recv`/`close` semantics, for single-process tests.

### SW_SDD_31 — `can_hal` (host CAN HAL)
Implements `hal_can_read` and `hal_can_write` exactly as SW_SDD_7/8 on top of a `ccp_ipc` endpoint. Additional host-only function `configure(endpoint) -> None` selects the endpoint (default: a lazily created `UdpEndpoint` with the default ECU-side ports). `hal_can_read` returns `([], 0)` when no frame is pending. `hal_can_write` returns `False` for `len(buff) > 8`, any byte outside 0..255, or `can_id` outside 0x000..0x7FF, or endpoint failure.

### SW_SDD_32 — `ccp_tester` (tester/master simulator)
Implements only the eight supported commands.
* `load_commands(path: str) -> dict` loads the JSON command definition (SW_SDD_33).
* `class CcpTester(endpoint, commands: dict, pump: Optional[Callable[[], None]] = None)`: 
  * `encode_command(name: str, params: Optional[dict] = None, ctr: Optional[int] = None) -> List[int]` builds the 8-byte CRO (unspecified parameters use the JSON `default` or 0; the CTR auto-increments modulo 256 when not given);
  * `send_frame(data: List[int], can_id: Optional[int] = None) -> bool` sends a raw frame (default `can_id` = CRO ID);
  * `receive_dto(timeout: float = 0.3) -> Optional[Tuple[int, List[int]]]`: waits up to `timeout` s; `pump` (if given) is called repeatedly while waiting (used for the in-process ECU);
  * `execute(name, params=None) -> Optional[Tuple[int, List[int]]]` = encode + send + receive;
  * `decode_dto(frame) -> str` human-readable text (PID, return code name, CTR, data).
* CLI: `python src/ccp_tester.py <cmds.json> [--ecu-port N] [--tester-port N] [--script "NAME k=v ...; NAME ..."]`. Without `--script` a minimal shell is offered: `help`, `list`, `send NAME [k=v ...]` (select a command by name or code), `seq NAME` (run a sequence from the JSON), `quit`. Responses are printed with `decode_dto`.

### SW_SDD_33 — `cmds.json` structure
```json
{
  "cro_can_id": "0x210", "dto_can_id": "0x211",
  "commands": {
    "<NAME>": { "code": "0x01",
                "params": [ {"name": "station", "offset": 2, "size": 2,
                             "endian": "little", "default": "0x0200"} ] } },
  "sequences": { "<NAME>": [ "CONNECT", "SET_MTA mta=0 address=0x1000" ] }
}
```
Numbers may be JSON integers or strings accepted by `int(x, 0)`. `endian` is `"little"` or `"big"`; `offset` is the CRO byte index; unlisted bytes are 0. The file shall define the eight supported commands (including `SHORT_UP`: code `0x0F`, parameters `size` at offset 2, `ext` at offset 3, `address` at offset 4, size 4, big-endian; and `DNLOAD_6`: code `0x23`, parameters `d0` … `d5` at offsets 2 … 7, size 1 each).

### SW_SDD_34 — Host test runner interface (informative design reference)
`test/ccp_ut.py <tests.json> [--backend {ipc,inprocess}] [--cmds PATH] [--filter TEXT] [--ecu-port N] [--tester-port N] [--verbose]`. `ipc` (default): the runner starts `src/ccp_ecu.py` as a **separate process** for every test (guaranteeing test independence), talks to it via UDP and stops it afterwards. `inprocess`: ECU and tester run in one process over `InProcessEndpoint`; `ccp_init()` is called before each test. Prints `<test id> PASS|FAIL` per test and a summary; exit code 0 only if all tests pass.

### SW_SDD_35 — Test-data schema (informative design reference)
`test/ccp_unittests.json`: `{"defaults": {...}, "tests": [{"id", "title", "sdd": [...], "spec": [...], "steps": [...]}]}`. A step is `{"cmd": NAME, "params": {...}, "ctr": n}` (CRO encoded by `CcpTester.encode_command`) or `{"raw": [bytes], "can_id": n}` (frame sent unmodified), with `"expect": [8 values] | "none"`; each value is an integer, a string accepted by `int(x, 0)`, `null` (don't care) or the string `"ctr"` (equals the CTR of the CRO). An optional `"expect_cro": [8 bytes]` asserts the encoded CRO before sending. A step may also be `{"burst": [step, ...]}` (all CROs sent before any DTO is read, DTOs checked in order). If `ctr` is omitted it is assigned 1, 2, 3 … within the test.

## 6. Traceability: CCP specification → SDD

| CCP requirement | Spec ref. | SDD |
| --- | --- | --- |
| CRO format / DLC 8 | §7.2.1 p.7 | SW_SDD_1, 11, 25 |
| CRM format, PID 0xFF, CTR echo | §7.2.2 p.8 | SW_SDD_1, 15, 25 |
| Handshake (every command answered) | §6.1 p.5 | SW_SDD_10–14 |
| Station addressing, no response unless connected | §12.1 p.15 | SW_SDD_2, 14, 16, 25 |
| CONNECT | §12.1 p.15 | SW_SDD_16 |
| GET_CCP_VERSION / version policy | §8, §9 p.12; §12.28 p.43 | SW_SDD_17 |
| SET_MTA | §12.5 p.20 | SW_SDD_3, 18, 22 |
| DNLOAD | §12.6 p.21 | SW_SDD_4, 19, 22, 23 |
| DNLOAD_6 | §12.7 p.22; §16.1 p.48 | SW_SDD_1, 3, 4, 22, 23, 24, 25, 37 |
| UPLOAD | §12.8 p.23 | SW_SDD_4, 20, 22 |
| SHORT_UP | §12.9 p.24; §16.1 p.48 | SW_SDD_1, 22, 24, 25, 36 |
| DISCONNECT temporary / end of session | §12.15 p.30 | SW_SDD_21, 27 |
| Command codes | §10 p.13 | SW_SDD_1, 24 |
| Return codes, error matrix | §11 p.14; §16.1 p.48 | SW_SDD_1, 25 |
| Timeout 25 ms | §10 p.13 | SW_SDD_28 |
| Byte order | §7.1 p.6 | AS-2 |

## 7. Assumptions (not normative CCP requirements)

| ID | Assumption / resolved ambiguity |
| --- | --- |
| AS-1 | CAN IDs (CRO `0x210`, DTO `0x211`) and station address `0x0200` are project choices; CCP assigns them in the slave description file (§7.1 p.6). CRO has the lower ID, i.e. higher priority (recommended, §7.1). |
| AS-2 | Byte order of MTA addresses is big-endian (consistent with the examples in §12.5/§12.6); station addresses are little-endian as mandated (§12.1, §12.15). |
| AS-3 | `hal_can_read()` returns `([], 0)` from the host HAL when nothing is pending; the SDD treats only `buff == []` as "no frame" and never evaluates `can_id` in that case (the HAL contract defines no `frame_available` value). |
| AS-4 | CCP states the DLC of a CRO is always 8 but defines no reaction to other lengths; such frames are discarded silently. |
| AS-5 | The ECU memory is a 64 KiB simulation (extension 0 only) with a 256-byte read-only region at address 0, to make "write attempt to ROM" (§16.1 p.48) testable. Real targets replace `CCP_MEM_MAP`/`ccp_memory`. |
| AS-6 | **Ambiguity:** §12.1 says an unaddressed slave does not respond, whereas the error matrix (§16.1 p.48, garbled in the PDF text layer) lists "invalid station address" for CONNECT. Resolved in favour of the normative text: CONNECT with a foreign station address gets no response. |
| AS-7 | DNLOAD/UPLOAD with size 0 is not defined by CCP; it is rejected with `0x32` (valid block size is 1..5). |
| AS-8 | MTA0 is undefined after start-up and after end of session; CCP does not define the behavior of DNLOAD/UPLOAD then. Design: `0x32`. |
| AS-9 | CCP does not define the ECU reaction to a desired version that differs from the implemented one (§8/§9 place the compatibility decision on the master). Design: always positive, always reports 2.1. |
| AS-10 | Scope: only the eight commands of §1 (the original six plus SHORT_UP, CR-001, and DNLOAD_6, CR-002) are supported. Every other command code (including defined CCP commands such as EXCHANGE_ID, which §9 p.12 lists as non-optional for full ASAP1a conformity, and the optional PROGRAM_6 `0x22`) is answered with `0x30`. The component is therefore **not** a fully conformant CCP 2.1 slave. |
| AS-11 | Read-only memory can be read via UPLOAD. |
| AS-12 | "Don't care" DTO bytes are sent as `0x00`. |
| AS-13 | No seed&key protection, DAQ, session-status handling or error-category C0–C2 events; return codes `0x31`, `0x34`–`0x36` are not generated. |
| AS-14 | The ECU does not validate or de-duplicate the command counter. |
| AS-15 | The 25 ms acknowledge timeout depends on the target loop period; not host-verifiable. |
| AS-16 | Transmission retry policy (3 attempts, then drop) is a project choice; CCP defines retries only for the master (§11 p.14). |
| AS-17 | DTOs are transmitted in the order of the CROs; a pending DTO blocks processing of the next CRO. |
| AS-18 | CONNECT to another station "temporarily disconnects the active station" (§12.1) is implemented as `ccp_connected = False` with state retained (same as temporary DISCONNECT, §12.15). |
| AS-19 | DISCONNECT with an invalid station address uses `0x32` per §16.1 (p.48); the connection stays. |
| AS-20 | End-of-session DISCONNECT clears `ccp_mta`; memory contents are application data and are not cleared. |
| AS-21 | Code is written with the standard library only and without syntax newer than Python 3.8 (not verified on 3.8; tests were run on the Python 3 version of the development host, see the verification report). |
| AS-22 | SHORT_UP neither requires, reads nor modifies MTA0/MTA1; it works while MTA0 is undefined and after error responses (CCP §12.9: "The MTA0 pointer remains unchanged"). |
| AS-23 | SHORT_UP with size outside 1..5, including 0, is rejected with `0x32` (same policy as UPLOAD/DNLOAD, AS-7; CCP §16.1 "Block size > 5"). |
| AS-24 | SHORT_UP requires every byte `addr … addr+size-1` to be mapped for the given address extension in `CCP_MEM_MAP`; otherwise `0x32` and no partial data (CCP §16.1 "illegal base addr./addr. ext."). An extension other than 0 is unmapped (AS-5). Read-only memory is readable (AS-11). There is no address wrap-around at 2**32. |
| AS-25 | This ECU has no classified (read-protected) memory, hence `0x33` is not generated for SHORT_UP (CCP §16.1 "Upload of classified data" is not applicable). A target with protected regions would need a read-protection attribute in `CCP_MEM_MAP`. |
| AS-26 | **Ambiguity:** the example in CCP §12.7 p.22 says "the size of data is 0x05", but DNLOAD_6 has no size field; the table in the same section and the example CRO bytes (`23 25 10 11 12 13 14 15`) show b2..b7 = 6 data bytes. Resolved: CRO bytes 2..7 are all data; byte 2 is never interpreted as a length. |
| AS-27 | DNLOAD_6 has a fixed length, so there is no block-size check and `CCP_MAX_BLOCK` (5) does not apply. The only "invalid request size" is a frame whose length is not 8, which is discarded without response (AS-4, SW_SDD_11). |
| AS-28 | MTA0 post-increment by 6 and the reported address are computed modulo 2**32 as for DNLOAD; MTA1 is not affected by DNLOAD_6 (CCP §12.5 p.20: MTA1 belongs to MOVE). |
| AS-29 | DNLOAD_6 checks all 6 target bytes at once with `ccp_check_memory_access(ext, addr, 6, True)`: `0x32` takes precedence over `0x33` (SW_SDD_22); no byte is written on error, MTA0 is unchanged; a block overlapping read-only memory (e.g. starting at `0x0000FD`) is denied with `0x33`. |
| AS-30 | CCP defines no reaction to DNLOAD_6 while MTA0 is undefined (AS-8) or when the MTA0 extension is unsupported: `0x32` (CCP §16.1 "illegal base addr./addr. ext."). SET_MTA already refuses unmapped extensions (AS-5), so an unsupported extension in MTA0 can only occur by direct state manipulation. |
