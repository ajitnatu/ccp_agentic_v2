# CCP ECU (Python 3) — Software Design Document

| Item | Value |
|---|---|
| Document | `docs/sdd/CCP_sdd_ecu_python.md` (maintained source); `docs/sdd/CCP_sdd_ecu_python.pdf` (rendered copy) |
| Component | ECU-side (slave) implementation of the CAN Calibration Protocol (CCP) Version 2.1 |
| Authoritative protocol source | `spec/ccp211_une.pdf` — *CAN Calibration Protocol, Version 2.1, 18-Feb-1999* (52 PDF pages) |
| Design guidelines | `guidelines/sdd_guidelines.md` |
| Baseline command scope | `CONNECT`, `GET_CCP_VERSION`, `SET_MTA`, `DNLOAD`, `UPLOAD`, `DISCONNECT` |

## History

| Date | Description of change |
|---|---|
| 2026-12-04 | Initial CREATE of the SDD for the six-command baseline (CONNECT, GET_CCP_VERSION, SET_MTA, DNLOAD, UPLOAD, DISCONNECT) with functions, data structures, flowcharts, assumptions and traceability. |

## Table of contents

1. Introduction
2. Architecture and design overview
3. Constants and configuration (`SW_SDD_1` – `SW_SDD_7`)
4. Data structures and global variables (`SW_SDD_8` – `SW_SDD_17`)
5. Functions (`SW_SDD_18` – `SW_SDD_40`)
6. Behavioral and non-functional design requirements (`SW_SDD_41` – `SW_SDD_46`)
7. Command message encodings
8. Flowcharts and state diagram
9. Assumptions
10. Specification ambiguities and their resolution
11. Traceability matrix
12. Review checklist and limitations

---

## 1. Introduction

### 1.1 Purpose

This document specifies the design of the ECU-side Python 3 implementation of CCP 2.1 in enough detail for subsequent
generation of Python code and of unit-test specifications. It follows `guidelines/sdd_guidelines.md`.

### 1.2 Scope

**In scope (initial baseline — exactly six commands):**

| Command | Code | Spec section | CCP page | Optional per CCP? |
|---|---|---|---|---|
| `CONNECT` | `0x01` | 12.1 | p.15 | No |
| `GET_CCP_VERSION` | `0x1B` | 12.28 | p.43 | No |
| `SET_MTA` | `0x02` | 12.5 | p.20 | No |
| `DNLOAD` | `0x03` | 12.6 | p.21 | No |
| `UPLOAD` | `0x04` | 12.8 | p.23 | No |
| `DISCONNECT` | `0x07` | 12.15 | p.30 | No |

Command codes and optionality: CCP §10 (p.13).

**Out of scope for this baseline** (not designed, although present in CCP 2.1): `EXCHANGE_ID`, `GET_SEED`, `UNLOCK`,
`DNLOAD_6`, `SHORT_UP`, `SELECT_CAL_PAGE`, all DAQ commands (`GET_DAQ_SIZE`, `SET_DAQ_PTR`, `WRITE_DAQ`, `START_STOP`,
`START_STOP_ALL`), `SET_S_STATUS`, `GET_S_STATUS`, `BUILD_CHKSUM`, `CLEAR_MEMORY`, `PROGRAM`, `PROGRAM_6`, `MOVE`,
`TEST`, `GET_ACTIVE_CAL_PAGE`, `DIAG_SERVICE`, `ACTION_SERVICE`; DAQ Data Acquisition Messages (PID `0x00`–`0xFD`);
Event Messages (PID `0xFE`); seed&key protection; 29-bit CAN identifiers.

### 1.3 Page-reference convention

`CCP p.N` is the page number **printed** on the CCP 2.1 document page. The corresponding PDF page of
`spec/ccp211_une.pdf` is `N + 3` (e.g. printed page 15 = PDF page 18). `CCP §x.y` is the CCP section number.

### 1.4 Terminology

CRO = Command Receive Object (master → slave, 8 bytes); DTO = Data Transmission Object (slave → master); CRM = Command
Return Message (a DTO with PID `0xFF`); CTR = command counter; MTA = Memory Transfer Address; ACK = return code `0x00`
(CCP §5, §7, p.4–8).

### 1.5 Identifier and notation conventions

* Design requirements carry unique identifiers `SW_SDD_<n>` (numeric). Identifiers are stable; they must not be
  renumbered in later UPDATEs.
* "Type" is one of: *Constant*, *Python class*, *Global variable*, *Python function*, *Design rule*.
* All byte values are integers in `0..255`. All Python code is Python 3 with `typing` annotations.
* Hexadecimal literals are written `0x..`.

### 1.6 Source evidence limitations

The CCP PDF was read in full for the relevant sections (§5–§13, §14.1–14.3, §16.1). Tables were verified visually for
§13 (state diagram, p.44) and §16.1 (error-code matrix, p.48). Not all CCP sections beyond the six-command scope were
analysed for design.

---

## 2. Architecture and design overview

### 2.1 Runtime model

CCP on the ECU is a **polled, non-blocking, single-threaded** component. The platform's main program executes a
background loop that repeatedly calls `ccp_background()` (`SW_SDD_20`). Each call performs a bounded amount of work:
retry a pending response, read at most one CAN frame, and process at most one command (`SW_SDD_45`).

### 2.2 Layering

```
 main background loop (platform)
        │  ccp_background()
        ▼
 ┌──────────────────────────────────────────────────────────────────────────┐
 │ Receive path : ccp_poll_receive → ccp_cro_enqueue → cro_queue             │
 │ Command path : ccp_process_next_command → ccp_dispatch_cro → ccp_cmd_*    │
 │ Response path: ccp_build_dto → ccp_send_dto / ccp_flush_pending_dto       │
 │ Memory path  : ccp_mem_check / ccp_mem_read / ccp_mem_write / ccp_find_region │
 │ Session      : ccp_state, ccp_mta, ccp_reset_session                      │
 └──────────────────────────────────────────────────────────────────────────┘
        │ hal_can_read() / hal_can_write()        (platform-provided CAN HAL)
        ▼
     CAN driver
```

Suggested module allocation (assumption `ASM-14`): a single module `src/ccp_ecu.py` containing all items below.

### 2.3 Platform CAN HAL contract (unchanged)

The HAL signatures below are fixed by `guidelines/sdd_guidelines.md` and **must not be changed** by this design. The CCP
module resolves the names `hal_can_read` and `hal_can_write` at call time from its module namespace (platform-supplied;
unit tests may substitute them).

```python
def hal_can_read() -> Tuple[List[int], int]:
    """Read the next available CAN frame from the low-level CAN driver.

    Parameters:
        None.

    Returns:
        Tuple[List[int], int]: (buff, can_id)

        buff (List[int]): At most 8 integers in the range 0..255.
            The list is empty if no CAN frame is pending; otherwise it
            contains only the received frame's data bytes.
        can_id (int): 11-bit CAN identifier in 0x000..0x7FF.

    Notes:
        - Non-blocking; each call consumes at most one frame.
        - Intended to be called repeatedly from the main background loop.
    """

def hal_can_write(buff: List[int], can_id: int) -> bool:
    """Pass a CAN frame to the low-level CAN driver for transmission.

    Parameters:
        buff (List[int]): At most 8 integer bytes (0..255); not modified.
        can_id (int): 11-bit CAN identifier (0x000..0x7FF).

    Returns:
        bool: True if accepted for transmission; False if rejected
        (for example, because the transmit buffer is full). On False,
        no frame was queued and the caller decides whether to retry or drop.

    Notes:
        - Non-blocking.
        - True indicates driver acceptance, not completed bus delivery.
    """
```

Design consequences (see `SW_SDD_46`): the "no frame" indication is **`buff == []` only**; no third return value
(`frame_available`) is introduced; the value of `can_id` when `buff == []` is **unspecified** and is never evaluated.

### 2.4 Supported-command inventory (current)

| Command | Handler | Dispatch key | Requirements |
|---|---|---|---|
| `CONNECT` | `ccp_cmd_connect` (`SW_SDD_35`) | `0x01` | `SW_SDD_2`, `SW_SDD_35` |
| `GET_CCP_VERSION` | `ccp_cmd_get_ccp_version` (`SW_SDD_36`) | `0x1B` | `SW_SDD_1`, `SW_SDD_36` |
| `SET_MTA` | `ccp_cmd_set_mta` (`SW_SDD_37`) | `0x02` | `SW_SDD_37` |
| `DNLOAD` | `ccp_cmd_dnload` (`SW_SDD_38`) | `0x03` | `SW_SDD_38` |
| `UPLOAD` | `ccp_cmd_upload` (`SW_SDD_39`) | `0x04` | `SW_SDD_39` |
| `DISCONNECT` | `ccp_cmd_disconnect` (`SW_SDD_40`) | `0x07` | `SW_SDD_40` |

---

## 3. Constants and configuration

### SW_SDD_1
**Type:** Constant
**Name:** `CCP_VERSION_MAJOR: int = 2`, `CCP_VERSION_RELEASE: int = 1`
**Description:** CCP protocol version implemented by this ECU (main version 2, release 1), reported by `GET_CCP_VERSION`.
**Source:** CCP §8–§9 (p.12), §12.28 (p.43).

### SW_SDD_2
**Type:** Constant
**Name:** Command codes
```python
CMD_CONNECT: int = 0x01
CMD_SET_MTA: int = 0x02
CMD_DNLOAD: int = 0x03
CMD_UPLOAD: int = 0x04
CMD_DISCONNECT: int = 0x07
CMD_GET_CCP_VERSION: int = 0x1B
```
**Description:** CRO byte 0 command codes of the six supported commands.
**Source:** CCP §10 (p.13); each command's section (p.15, 20, 21, 23, 30, 43).

### SW_SDD_3
**Type:** Constant
**Name:** `PID_CRM: int = 0xFF`
**Description:** Packet ID of a DTO carrying a Command Return Message. `0xFE` (Event Message) and `0x00..0xFD` (DAQ)
are not generated in this baseline.
**Source:** CCP §7.2.2 (p.7–8).

### SW_SDD_4
**Type:** Constant
**Name:** Command return codes used by this design
```python
ERR_ACK: int = 0x00               # acknowledge / no error
ERR_CMD_PROC_BUSY: int = 0x10     # command processor busy (category C1)
ERR_UNKNOWN_COMMAND: int = 0x30   # unknown command (category C3)
ERR_OUT_OF_RANGE: int = 0x32      # parameter(s) out of range (category C3)
ERR_ACCESS_DENIED: int = 0x33     # access denied (category C3)
```
**Description:** Subset of the CCP return-code table (CCP §11, p.14) that this design can emit. Other codes of the
table (`0x01`, `0x11`, `0x12`, `0x18`, `0x19`, `0x20`–`0x23`, `0x31`, `0x34`–`0x36`) are not emitted in the baseline.
**Source:** CCP §11 (p.14), §16.1 (p.48).

### SW_SDD_5
**Type:** Constant
**Name:** Frame and block limits
```python
CCP_FRAME_LEN: int = 8            # CRO and CRM data length code is always 8
CCP_MAX_CAN_ID: int = 0x7FF       # 11-bit identifier
CCP_MAX_DATA_BLOCK: int = 5       # max bytes carried by DNLOAD / UPLOAD
CCP_ADDRESS_MAX: int = 0xFFFFFFFF # 32-bit address space
```
**Description:** `CCP_MAX_DATA_BLOCK` = 5 follows from CRO/DTO bytes 3..7 (DNLOAD) and DTO bytes 3..7 (UPLOAD) and from
the error matrix "Data block size >5".
**Source:** CCP §7.2.1 (p.7), §7.2.2 (p.8), §12.6 (p.21), §12.8 (p.23), §16.1 (p.48).

### SW_SDD_6
**Type:** Constant (project configuration)
**Name:**
```python
CCP_CRO_CAN_ID: int = 0x0210      # CAN ID on which CROs are received   (placeholder, ASM-1)
CCP_DTO_CAN_ID: int = 0x0211      # CAN ID on which DTOs are transmitted (placeholder, ASM-1)
CCP_STATION_ADDRESS: int = 0x0200 # this ECU's CCP station address (16 bit) (placeholder, ASM-2)
CCP_BYTE_ORDER: str = "big"       # byte order of 32-bit addresses in CRO/DTO: "big" | "little" (ASM-3)
CCP_CRO_QUEUE_DEPTH: int = 16     # capacity of cro_queue (ASM-5)
CCP_TX_MAX_ATTEMPTS: int = 3      # total hal_can_write attempts per pending DTO (ASM-7)
```
**Description:** Build-time configuration. CAN identifiers and station address are assigned in the slave device
description file (CCP §7.1, p.6) and are therefore project parameters, not protocol constants. `ccp_init` validates them.
**Constraints:** `0 <= CCP_CRO_CAN_ID, CCP_DTO_CAN_ID <= 0x7FF` and they differ; `0 <= CCP_STATION_ADDRESS <= 0xFFFF`;
`CCP_BYTE_ORDER in {"big","little"}`; `CCP_CRO_QUEUE_DEPTH >= 1`; `CCP_TX_MAX_ATTEMPTS >= 1`.
**Source:** CCP §7.1 (p.6) for identifiers and byte order; §12.1 (p.15) for station address; see §9, §10.

### SW_SDD_7
**Type:** Constant (project configuration)
**Name:** `CCP_MEMORY_MAP_CONFIG: List[Tuple[int, int, int, bool, bool]]`
**Description:** Static description of the ECU memory visible through MTA0/MTA1, one tuple per region:
`(address_extension, base_address, size_in_bytes, readable, writable)`. Default content (placeholder values, `ASM-4`):

| Region | ext | base | size | readable | writable | Purpose |
|---|---|---|---|---|---|---|
| RAM | `0x00` | `0x20000000` | `0x1000` | True | True | calibration/RAM data |
| ROM | `0x00` | `0x08000000` | `0x1000` | True | False | write attempt → `0x33` |
| Classified | `0x00` | `0x30000000` | `0x0100` | False | False | classified data → `0x33` |

**Constraints:** regions with the same extension must not overlap; `size >= 1`; `base + size - 1 <= 0xFFFFFFFF`;
`0 <= ext <= 255`.
**Source:** CCP §12.5 (p.20: "address extension … may identify a switchable memory bank"), §16.1 (p.48: ROM write,
classified data, illegal MTA).

---

## 4. Data structures and global variables

### SW_SDD_8
**Type:** Python class
**Name:** `CcpState(IntEnum)`
```python
class CcpState(IntEnum):
    """Logical connection state of this ECU as seen by the CCP master.

    Members:
        DISCONNECTED (0): No active session. Power-up state and state after
            DISCONNECT with 'end of session'. Only CONNECT is answered.
        CONNECTED (1): A logical connection is established; all supported
            commands are answered.
        TEMP_DISCONNECTED (2): Temporary disconnect ("off line"). Session data
            (MTA values) is retained; only CONNECT is answered.
    """
    DISCONNECTED = 0
    CONNECTED = 1
    TEMP_DISCONNECTED = 2
```
**Source:** CCP §6.1 (p.5), §12.1 (p.15), §12.15 (p.30).

### SW_SDD_9
**Type:** Python class
**Name:** `MemRegion` (dataclass)
```python
@dataclass
class MemRegion:
    """One contiguous region of the ECU memory map.

    Attributes:
        ext (int): Address extension, 0..255.
        base (int): First address of the region, 0..0xFFFFFFFF.
        size (int): Region length in bytes, >= 1.
        readable (bool): True if UPLOAD may read the region.
        writable (bool): True if DNLOAD may write the region.
        data (bytearray): Backing store, len(data) == size. Zero-filled by ccp_init.
    """
    ext: int
    base: int
    size: int
    readable: bool
    writable: bool
    data: bytearray
```
**Description:** Backing store and access attributes for the memory abstraction (`ASM-4`).

### SW_SDD_10
**Type:** Global variable
**Name:** `ccp_state: CcpState`
**Description:** Current logical connection state. Initial value `CcpState.DISCONNECTED`. Modified only by
`ccp_init`, `ccp_reset_session`, `ccp_cmd_connect`, `ccp_cmd_disconnect`.

### SW_SDD_11
**Type:** Global variable
**Name:** `ccp_mta: List[Optional[Tuple[int, int]]]`
**Description:** Memory Transfer Address pointers, index = MTA number (0 or 1). Each entry is `(extension, address)` or
`None` when not yet set. `ccp_mta[0]` is used by `DNLOAD`/`UPLOAD`; `ccp_mta[1]` (used by the out-of-scope `MOVE`) is
stored but not otherwise used.
**Size:** exactly 2 entries. **Source:** CCP §12.5 (p.20).

### SW_SDD_12
**Type:** Global variable
**Name:** `ccp_mem_map: List[MemRegion]`
**Description:** Memory regions built from `CCP_MEMORY_MAP_CONFIG` by `ccp_init`.
**Size:** one entry per configured region.

### SW_SDD_13
**Type:** Global variable
**Name:** `cro_queue: List[List[int]]`
**Description:** FIFO of received CROs awaiting processing. Each entry is a list of exactly 8 integers (0..255).
Appended at the tail by `ccp_cro_enqueue`, removed from the head by `ccp_cro_dequeue`.
**Size:** at most `CCP_CRO_QUEUE_DEPTH` (16) messages, each 8 bytes.

### SW_SDD_14
**Type:** Global variable
**Name:** `ccp_pending_dto: Optional[List[int]]`
**Description:** A DTO (8 bytes) that `hal_can_write` rejected and that is awaiting retransmission; `None` if none.
At most one DTO is pending; while one is pending no new CRO is processed (`SW_SDD_24`).

### SW_SDD_15
**Type:** Global variable
**Name:** `ccp_pending_dto_attempts: int`
**Description:** Number of `hal_can_write` attempts already made for `ccp_pending_dto` (0 when none pending).
Range `0..CCP_TX_MAX_ATTEMPTS`.

### SW_SDD_16
**Type:** Global variable
**Name:** `ccp_diag: Dict[str, int]`
**Description:** Diagnostic counters, all initialised to 0 by `ccp_init`:

| Key | Incremented when |
|---|---|
| `rx_discarded` | a CCP-ID frame is discarded as malformed (DLC ≠ 8 or byte out of 0..255) |
| `queue_overflow` | a CRO cannot be enqueued because `cro_queue` is full |
| `tx_dropped` | a DTO is dropped after `CCP_TX_MAX_ATTEMPTS` failed writes, or a BUSY DTO write fails |
| `ignored_not_connected` | a CRO other than an accepted CONNECT is ignored because the ECU is not `CONNECTED` |

### SW_SDD_17
**Type:** Global variable
**Name:** `CMD_HANDLERS: Dict[int, Callable[[List[int]], Optional[List[int]]]]`
**Description:** Dispatch table mapping command code → handler. Exactly six entries:

| Key | Handler |
|---|---|
| `CMD_CONNECT` | `ccp_cmd_connect` |
| `CMD_GET_CCP_VERSION` | `ccp_cmd_get_ccp_version` |
| `CMD_SET_MTA` | `ccp_cmd_set_mta` |
| `CMD_DNLOAD` | `ccp_cmd_dnload` |
| `CMD_UPLOAD` | `ccp_cmd_upload` |
| `CMD_DISCONNECT` | `ccp_cmd_disconnect` |

A handler receives the validated 8-byte CRO and returns the 8-byte DTO to transmit, or `None` if no response shall be
sent.

---

## 5. Functions

### SW_SDD_18
**Type:** Python function
**Signature:** `def ccp_init() -> bool`
```python
def ccp_init() -> bool:
    """Initialize the CCP component and all protocol state.

    Called once at ECU startup before the first call to ccp_background().

    Parameters:
        None.

    Returns:
        bool: True on success. False if the configuration is invalid; in that
        case CCP is left disabled (ccp_state == DISCONNECTED, cro_queue empty)
        and ccp_background() shall not be called by the platform.

    Expected behavior:
        1. Validate configuration (SW_SDD_6, SW_SDD_7): CAN IDs in 0..0x7FF and
           different, station address in 0..0xFFFF, byte order in {"big",
           "little"}, queue depth >= 1, tx attempts >= 1, memory map regions
           valid and non-overlapping. Any violation -> return False.
        2. Build ccp_mem_map from CCP_MEMORY_MAP_CONFIG with zero-filled data.
        3. Clear cro_queue, set ccp_pending_dto = None and
           ccp_pending_dto_attempts = 0, zero all ccp_diag counters.
        4. Call ccp_reset_session() (ccp_state = DISCONNECTED, both MTAs None).
        5. Do not transmit any CAN frame.

    Failure behavior:
        Never raises for configuration errors; returns False.
    """
```
**Source:** CCP §12.15 (p.30: initial no-session state); guidelines "Illustrative function requirement".

### SW_SDD_19
**Type:** Python function
**Signature:** `def ccp_reset_session() -> None`
```python
def ccp_reset_session() -> None:
    """Invalidate all session state.

    Parameters:
        None.

    Returns:
        None.

    Expected behavior:
        Sets ccp_state = CcpState.DISCONNECTED and ccp_mta = [None, None].
        (The protection status reset required by CCP at end of session is a
        no-op in this baseline because no resource protection is implemented,
        ASM-9.) Does not touch ccp_mem_map contents, cro_queue,
        ccp_pending_dto or ccp_diag.
    """
```
**Source:** CCP §12.15 (p.30: "Terminating the session invalidates all state information and resets the slave protection status").

### SW_SDD_20
**Type:** Python function
**Signature:** `def ccp_background() -> None`
```python
def ccp_background() -> None:
    """Execute one iteration of CCP processing; call from the main background loop.

    Parameters:
        None.

    Returns:
        None.

    Expected behavior (in this order):
        1. ccp_flush_pending_dto()  - retry a previously rejected DTO.
        2. ccp_poll_receive()       - read at most one CAN frame and enqueue it
                                      if it is a well-formed CRO.
        3. If ccp_pending_dto is None: ccp_process_next_command() - process at
           most one queued CRO and transmit its response.

    Performance:
        Bounded work per call (at most 2 hal_can_write calls, 1 hal_can_read
        call, 1 command); non-blocking (SW_SDD_45).

    Failure behavior:
        Does not raise on protocol or HAL errors; they are handled as
        specified in SW_SDD_21 .. SW_SDD_28 and SW_SDD_44.
    """
```
**Source:** guidelines "Execution and build environment"; CCP §6.1 (p.5), §7.1 (p.6), §10 (p.13: 25 ms timeout).

### SW_SDD_21
**Type:** Python function
**Signature:** `def ccp_poll_receive() -> bool`
```python
def ccp_poll_receive() -> bool:
    """Read at most one frame from the CAN HAL and queue it if it is a valid CRO.

    Parameters:
        None.

    Returns:
        bool: True if a CRO was appended to cro_queue; False otherwise (no
        frame pending, frame not addressed to CCP, malformed frame, or queue full).

    Expected behavior:
        1. buff, can_id = hal_can_read().
        2. If buff == []: return False (no frame pending; can_id is not
           evaluated - SW_SDD_46).
        3. If can_id != CCP_CRO_CAN_ID: ignore the frame (not a CCP CRO);
           return False. Not counted as an error.
        4. If len(buff) != CCP_FRAME_LEN or any byte is outside 0..255:
           ccp_diag["rx_discarded"] += 1; discard; return False (SW_SDD_41).
        5. Enqueue via ccp_cro_enqueue(buff). If it returns False (queue full)
           and ccp_state == CONNECTED and ccp_pending_dto is None, make one
           best-effort attempt to send a BUSY DTO:
           hal_can_write(ccp_build_dto(ERR_CMD_PROC_BUSY, buff[1]), CCP_DTO_CAN_ID);
           if the write returns False, ccp_diag["tx_dropped"] += 1.
           Return False.
        6. Return True.

    Failure behavior:
        Never raises.
    """
```
**Source:** CCP §7.2.1 (p.7: CRO DLC always 8), §11 (p.14: `0x10` command processor busy), §7.1 (p.6: identifier assignment).

### SW_SDD_22
**Type:** Python function
**Signature:** `def ccp_cro_enqueue(cro: List[int]) -> bool`
```python
def ccp_cro_enqueue(cro: List[int]) -> bool:
    """Append a CRO to cro_queue.

    Parameters:
        cro (List[int]): Exactly 8 integers in 0..255.

    Returns:
        bool: True if appended. False if len(cro_queue) >= CCP_CRO_QUEUE_DEPTH
        (queue unchanged; ccp_diag["queue_overflow"] is incremented).

    Notes:
        A copy of cro is stored so later changes by the caller cannot affect the queue.
    """
```

### SW_SDD_23
**Type:** Python function
**Signature:** `def ccp_cro_dequeue() -> Optional[List[int]]`
```python
def ccp_cro_dequeue() -> Optional[List[int]]:
    """Remove and return the oldest CRO from cro_queue.

    Parameters:
        None.

    Returns:
        Optional[List[int]]: the oldest queued CRO (8 integers), or None if cro_queue is empty.
    """
```

### SW_SDD_24
**Type:** Python function
**Signature:** `def ccp_process_next_command() -> None`
```python
def ccp_process_next_command() -> None:
    """Process at most one queued CRO and transmit the resulting DTO.

    Parameters:
        None.

    Returns:
        None.

    Expected behavior:
        1. If ccp_pending_dto is not None: return (a rejected DTO must be
           delivered or dropped before the next command executes).
        2. cro = ccp_cro_dequeue(); if None: return.
        3. dto = ccp_dispatch_cro(cro).
        4. If dto is not None: ccp_send_dto(dto).
    """
```
**Source:** CCP §6.1 (p.5: every command is prompted by a handshake message).

### SW_SDD_25
**Type:** Python function
**Signature:** `def ccp_dispatch_cro(cro: List[int]) -> Optional[List[int]]`
```python
def ccp_dispatch_cro(cro: List[int]) -> Optional[List[int]]:
    """Parse a CRO and route it to its command handler (CRO parsing / dispatch).

    Parameters:
        cro (List[int]): A validated 8-byte CRO. cro[0] = command code (CMD),
            cro[1] = command counter (CTR), cro[2..7] = command parameters.

    Returns:
        Optional[List[int]]: the 8-byte DTO to transmit, or None when the ECU
        must not respond.

    Expected behavior:
        1. cmd = cro[0]; ctr = cro[1].
        2. If ccp_state != CONNECTED and cmd != CMD_CONNECT:
           ccp_diag["ignored_not_connected"] += 1; return None (SW_SDD_42).
        3. If cmd not in CMD_HANDLERS (reachable only when ccp_state ==
           CONNECTED, because CMD_CONNECT is always a key): return
           ccp_build_dto(ERR_UNKNOWN_COMMAND, ctr) (SW_SDD_43).
        4. Return CMD_HANDLERS[cmd](cro).
    """
```
**Source:** CCP §7.2.1 (p.7), §12.1 (p.15), §11 (p.14: `0x30`).

### SW_SDD_26
**Type:** Python function
**Signature:** `def ccp_build_dto(err: int, ctr: int, data: Optional[List[int]] = None) -> List[int]`
```python
def ccp_build_dto(err: int, ctr: int, data: Optional[List[int]] = None) -> List[int]:
    """Construct an 8-byte Command Return Message DTO.

    Parameters:
        err (int): Command return code (0..255), e.g. ERR_ACK.
        ctr (int): Command counter copied from the CRO (0..255).
        data (Optional[List[int]]): Bytes for DTO positions 3..7 (0 to 5
            bytes, each 0..255). None is treated as an empty list.

    Returns:
        List[int]: [PID_CRM, err, ctr, d3, d4, d5, d6, d7]; positions not
        covered by data are padded with 0x00 (don't-care, ASM-6). Length is always 8.

    Raises:
        ValueError: if len(data) > 5 or any argument is outside 0..255
        (programming error; never caused by CRO content).
    """
```
**Source:** CCP §7.2.2 (p.8: CRM layout PID, ERR, CTR, data; DLC always 8).

### SW_SDD_27
**Type:** Python function
**Signature:** `def ccp_send_dto(dto: List[int]) -> bool`
```python
def ccp_send_dto(dto: List[int]) -> bool:
    """Transmit a DTO on CCP_DTO_CAN_ID, retaining it for retry if the HAL rejects it.

    Parameters:
        dto (List[int]): An 8-byte DTO.

    Returns:
        bool: True if hal_can_write accepted the frame. False if rejected; in
        that case the DTO is stored in ccp_pending_dto and
        ccp_pending_dto_attempts is set to 1 (caller need not retry).

    Expected behavior:
        Calls hal_can_write(list(dto), CCP_DTO_CAN_ID). Must only be called
        when ccp_pending_dto is None.
    """
```
**Source:** guidelines (`hal_can_write` contract); CCP §10 (p.13: 25 ms timeout), §11 (p.14: retry for timeout).

### SW_SDD_28
**Type:** Python function
**Signature:** `def ccp_flush_pending_dto() -> bool`
```python
def ccp_flush_pending_dto() -> bool:
    """Retry transmission of the pending DTO, if any.

    Parameters:
        None.

    Returns:
        bool: True if a pending DTO was accepted by the HAL in this call;
        False if none was pending or the attempt failed.

    Expected behavior:
        1. If ccp_pending_dto is None: return False.
        2. Call hal_can_write(list(ccp_pending_dto), CCP_DTO_CAN_ID).
        3. On True: clear ccp_pending_dto, set ccp_pending_dto_attempts = 0; return True.
        4. On False: ccp_pending_dto_attempts += 1. If it reached
           CCP_TX_MAX_ATTEMPTS: drop the DTO (ccp_pending_dto = None,
           ccp_pending_dto_attempts = 0, ccp_diag["tx_dropped"] += 1). Return False.

    Notes:
        A dropped DTO is recovered by the master's timeout/retry mechanism
        (CCP §11, p.14); the ECU does not undo the command's effects (ASM-8).
    """
```

### SW_SDD_29
**Type:** Python function
**Signature:** `def ccp_encode_address(ext: int, addr: int) -> List[int]`
```python
def ccp_encode_address(ext: int, addr: int) -> List[int]:
    """Encode an address extension and 32-bit address for DTO positions 3..7.

    Parameters:
        ext (int): Address extension, 0..255.
        addr (int): 32-bit address, 0..0xFFFFFFFF.

    Returns:
        List[int]: 5 bytes [ext, a0, a1, a2, a3], where a0..a3 are the four
        address bytes in the order given by CCP_BYTE_ORDER ("big": most
        significant byte first; "little": least significant byte first).
    """
```
**Source:** CCP §12.6 (p.21: DTO bytes 3 = extension, 4..7 = address); §7.1 (p.6: byte order defined by description file); example p.21.

### SW_SDD_30
**Type:** Python function
**Signature:** `def ccp_decode_address(raw: List[int]) -> int`
```python
def ccp_decode_address(raw: List[int]) -> int:
    """Decode four address bytes taken from a CRO into a 32-bit integer.

    Parameters:
        raw (List[int]): Exactly 4 bytes in the order given by CCP_BYTE_ORDER.

    Returns:
        int: the address, 0..0xFFFFFFFF.
    """
```
**Source:** CCP §12.5 (p.20: bytes 4..7 = unsigned long address; example uses most-significant-byte first).

### SW_SDD_31
**Type:** Python function
**Signature:** `def ccp_find_region(ext: int, addr: int) -> Optional[MemRegion]`
```python
def ccp_find_region(ext: int, addr: int) -> Optional[MemRegion]:
    """Locate the memory region containing a given address.

    Parameters:
        ext (int): Address extension.
        addr (int): 32-bit address.

    Returns:
        Optional[MemRegion]: the region r in ccp_mem_map with r.ext == ext and
        r.base <= addr < r.base + r.size, or None if the address is unmapped.
    """
```

### SW_SDD_32
**Type:** Python function
**Signature:** `def ccp_mem_check(ext: int, addr: int, size: int, for_write: bool) -> int`
```python
def ccp_mem_check(ext: int, addr: int, size: int, for_write: bool) -> int:
    """Check that an access of `size` bytes starting at (ext, addr) is permitted.

    Parameters:
        ext (int): Address extension.
        addr (int): Start address.
        size (int): Number of bytes, >= 1.
        for_write (bool): True for DNLOAD (write), False for UPLOAD (read).

    Returns:
        int: ERR_ACK if allowed; ERR_OUT_OF_RANGE if addr is unmapped or
        [addr, addr+size) is not entirely inside one region; ERR_ACCESS_DENIED
        if the region exists but is not writable (for_write) / not readable
        (not for_write).

    Notes:
        Range failures take precedence over permission failures. No memory is modified.
    """
```
**Source:** CCP §16.1 (p.48): DNLOAD "Write attempt to ROM" → `0x33`; UPLOAD "Upload of classified data" → `0x33`; SET_MTA "Illegal … base address, address ext." → `0x32`.

### SW_SDD_33
**Type:** Python function
**Signature:** `def ccp_mem_read(ext: int, addr: int, size: int) -> List[int]`
```python
def ccp_mem_read(ext: int, addr: int, size: int) -> List[int]:
    """Read bytes from the ECU memory map.

    Parameters:
        ext (int): Address extension.
        addr (int): Start address.
        size (int): Number of bytes (1..CCP_MAX_DATA_BLOCK).

    Returns:
        List[int]: `size` bytes (0..255).

    Preconditions:
        ccp_mem_check(ext, addr, size, False) == ERR_ACK (otherwise behavior undefined).

    Notes:
        This function and ccp_mem_write are the only places that touch ECU
        memory; a hardware port replaces their bodies only (ASM-4).
    """
```

### SW_SDD_34
**Type:** Python function
**Signature:** `def ccp_mem_write(ext: int, addr: int, data: List[int]) -> None`
```python
def ccp_mem_write(ext: int, addr: int, data: List[int]) -> None:
    """Write bytes into the ECU memory map.

    Parameters:
        ext (int): Address extension.
        addr (int): Start address.
        data (List[int]): 1..CCP_MAX_DATA_BLOCK bytes, each 0..255.

    Returns:
        None.

    Preconditions:
        ccp_mem_check(ext, addr, len(data), True) == ERR_ACK (otherwise behavior undefined).
    """
```

### SW_SDD_35
**Type:** Python function
**Signature:** `def ccp_cmd_connect(cro: List[int]) -> Optional[List[int]]`
```python
def ccp_cmd_connect(cro: List[int]) -> Optional[List[int]]:
    """Handle CONNECT (0x01): establish the logical connection.

    CRO layout: [0x01, CTR, station_lo, station_hi, x, x, x, x]
    (station address is little-endian / Intel format; x = don't care).

    Parameters:
        cro (List[int]): Validated 8-byte CRO.

    Returns:
        Optional[List[int]]: ACK DTO [0xFF, 0x00, CTR, 0, 0, 0, 0, 0] if the
        station address equals CCP_STATION_ADDRESS; otherwise None (no response).

    Expected behavior:
        station = cro[2] | (cro[3] << 8).
        * station == CCP_STATION_ADDRESS:
            - DISCONNECTED   -> ccp_state = CONNECTED (MTAs remain None).
            - TEMP_DISCONNECTED -> ccp_state = CONNECTED; MTA values and other
              session data retained (resume).
            - CONNECTED      -> no state change (already connected).
            Return ACK DTO.
        * station != CCP_STATION_ADDRESS (CONNECT addressed to another station):
            - CONNECTED      -> ccp_state = TEMP_DISCONNECTED (ASM-10); return None.
            - otherwise      -> no change; return None.
          In all mismatch cases the ECU does not respond (ASM-11).

    Failure behavior:
        No error code is emitted in the baseline ("session currently not possible" 0x33 is never generated).
    """
```
**Source:** CCP §12.1 (p.15), §12.15 (p.30), §16.1 (p.48).

### SW_SDD_36
**Type:** Python function
**Signature:** `def ccp_cmd_get_ccp_version(cro: List[int]) -> Optional[List[int]]`
```python
def ccp_cmd_get_ccp_version(cro: List[int]) -> Optional[List[int]]:
    """Handle GET_CCP_VERSION (0x1B): report the implemented CCP version.

    CRO layout: [0x1B, CTR, desired_main, desired_release, x, x, x, x].

    Parameters:
        cro (List[int]): Validated 8-byte CRO (dispatched only when CONNECTED).

    Returns:
        Optional[List[int]]: [0xFF, 0x00, CTR, CCP_VERSION_MAJOR (2),
        CCP_VERSION_RELEASE (1), 0, 0, 0].

    Expected behavior:
        Always acknowledges with the implemented version. The desired version
        in cro[2], cro[3] is read but does not alter the response: the master
        decides about compatibility from the returned version (ASM-12). No state change.

    Failure behavior:
        No error code is emitted.
    """
```
**Source:** CCP §12.28 (p.43), §8–§9 (p.12).

### SW_SDD_37
**Type:** Python function
**Signature:** `def ccp_cmd_set_mta(cro: List[int]) -> Optional[List[int]]`
```python
def ccp_cmd_set_mta(cro: List[int]) -> Optional[List[int]]:
    """Handle SET_MTA (0x02): initialise a Memory Transfer Address pointer.

    CRO layout: [0x02, CTR, mta_number, address_extension, a0, a1, a2, a3]
    (a0..a3 = 32-bit address in CCP_BYTE_ORDER).

    Parameters:
        cro (List[int]): Validated 8-byte CRO (dispatched only when CONNECTED).

    Returns:
        Optional[List[int]]: ACK DTO [0xFF, 0x00, CTR, 0, 0, 0, 0, 0] or an error DTO
        [0xFF, err, CTR, 0, 0, 0, 0, 0].

    Expected behavior:
        1. mta_number = cro[2]; if not in (0, 1): return error 0x32 (ERR_OUT_OF_RANGE).
        2. ext = cro[3]; addr = ccp_decode_address(cro[4:8]).
        3. region = ccp_find_region(ext, addr); if None: return error 0x32.
        4. If region is neither readable nor writable (classified data):
           return error 0x33 (ERR_ACCESS_DENIED).
        5. ccp_mta[mta_number] = (ext, addr); return ACK.
        On any error, ccp_mta is left unchanged.
    """
```
**Source:** CCP §12.5 (p.20), §16.1 (p.48: "Attempted read of classified data" 0x33; "Illegal MTA#, base address, address ext." 0x32).

### SW_SDD_38
**Type:** Python function
**Signature:** `def ccp_cmd_dnload(cro: List[int]) -> Optional[List[int]]`
```python
def ccp_cmd_dnload(cro: List[int]) -> Optional[List[int]]:
    """Handle DNLOAD (0x03): write a data block at MTA0, then post-increment MTA0.

    CRO layout: [0x03, CTR, size, d0, d1, d2, d3, d4]
    (only the first `size` data bytes are used; the rest are don't care).

    Parameters:
        cro (List[int]): Validated 8-byte CRO (dispatched only when CONNECTED).

    Returns:
        Optional[List[int]]: on success [0xFF, 0x00, CTR, ext, a0, a1, a2, a3]
        where (ext, a0..a3) is the MTA0 extension and address AFTER the
        post-increment (CCP_BYTE_ORDER); on error [0xFF, err, CTR, 0, 0, 0, 0, 0].

    Expected behavior:
        1. size = cro[2]; if size < 1 or size > CCP_MAX_DATA_BLOCK (5): error 0x32 (ASM-13).
        2. If ccp_mta[0] is None: error 0x32 (MTA0 never set, ASM-13).
        3. (ext, addr) = ccp_mta[0]; err = ccp_mem_check(ext, addr, size, True);
           if err != ERR_ACK: return error err (0x32 out of range, 0x33 write to ROM).
        4. ccp_mem_write(ext, addr, cro[3:3+size]).
        5. ccp_mta[0] = (ext, (addr + size) & 0xFFFFFFFF).
        6. Return ACK DTO with ccp_encode_address(ext, new_addr).
        On any error neither memory nor MTA0 is modified.
    """
```
**Source:** CCP §12.6 (p.21 incl. example), §16.1 (p.48: "Write attempt to ROM" 0x33, "Data block size >5" 0x32), §14.2 (p.45).

### SW_SDD_39
**Type:** Python function
**Signature:** `def ccp_cmd_upload(cro: List[int]) -> Optional[List[int]]`
```python
def ccp_cmd_upload(cro: List[int]) -> Optional[List[int]]:
    """Handle UPLOAD (0x04): read a data block from MTA0, then post-increment MTA0.

    CRO layout: [0x04, CTR, size, x, x, x, x, x].

    Parameters:
        cro (List[int]): Validated 8-byte CRO (dispatched only when CONNECTED).

    Returns:
        Optional[List[int]]: on success [0xFF, 0x00, CTR, d0 ... d(size-1), pad]
        with 0x00 padding in unused positions (the new MTA0 is NOT reported);
        on error [0xFF, err, CTR, 0, 0, 0, 0, 0].

    Expected behavior:
        1. size = cro[2]; if size < 1 or size > CCP_MAX_DATA_BLOCK (5): error 0x32 (ASM-13).
        2. If ccp_mta[0] is None: error 0x32.
        3. (ext, addr) = ccp_mta[0]; err = ccp_mem_check(ext, addr, size, False);
           if err != ERR_ACK: return error err (0x32 out of range, 0x33 classified data).
        4. data = ccp_mem_read(ext, addr, size).
        5. ccp_mta[0] = (ext, (addr + size) & 0xFFFFFFFF).
        6. Return ccp_build_dto(ERR_ACK, CTR, data).
        On any error MTA0 is unchanged.
    """
```
**Source:** CCP §12.8 (p.23 incl. example), §16.1 (p.48), §14.3 (p.45).

### SW_SDD_40
**Type:** Python function
**Signature:** `def ccp_cmd_disconnect(cro: List[int]) -> Optional[List[int]]`
```python
def ccp_cmd_disconnect(cro: List[int]) -> Optional[List[int]]:
    """Handle DISCONNECT (0x07): temporarily disconnect or end the session.

    CRO layout: [0x07, CTR, mode, x, station_lo, station_hi, x, x]
    (mode 0x00 = temporary, 0x01 = end of session; station address little-endian).

    Parameters:
        cro (List[int]): Validated 8-byte CRO (dispatched only when CONNECTED).

    Returns:
        Optional[List[int]]: ACK DTO [0xFF, 0x00, CTR, 0, 0, 0, 0, 0] or an
        error DTO [0xFF, 0x32, CTR, 0, 0, 0, 0, 0].

    Expected behavior:
        1. mode = cro[2]; station = cro[4] | (cro[5] << 8).
        2. If mode not in (0x00, 0x01) or station != CCP_STATION_ADDRESS:
           return error 0x32 (state unchanged).
        3. mode == 0x00: ccp_state = TEMP_DISCONNECTED; MTAs and all other
           session data unchanged.
        4. mode == 0x01: ccp_reset_session() (ccp_state = DISCONNECTED,
           MTAs cleared).
        5. Return the ACK DTO (it is still transmitted after the state change).
    """
```
**Source:** CCP §12.15 (p.30), §16.1 (p.48: "Invalid station address, invalid temporary disconnect param." → 0x32).

---

## 6. Behavioral and non-functional design requirements

### SW_SDD_41
**Type:** Design rule
**Name:** CRO acceptance
**Description:** A frame is a CRO only if it is received with `can_id == CCP_CRO_CAN_ID`, has exactly 8 data bytes, and
every byte is in `0..255`. Frames with another identifier are ignored without effect. A frame with the CRO identifier
but a different length (or invalid byte value) is discarded without response and counted in `ccp_diag["rx_discarded"]`
(ASM-15).
**Source:** CCP §7.2.1 (p.7: "The data length code of the CRO must always be 8").

### SW_SDD_42
**Type:** Design rule
**Name:** Session gating
**Description:** The ECU answers a CRO only if it is `CONNECTED`, with one exception: `CONNECT` with a matching station
address, which is answered in every state. In `DISCONNECTED` and `TEMP_DISCONNECTED` all other CROs (including unknown
command codes) are silently ignored (no DTO, no state change) and counted in `ccp_diag["ignored_not_connected"]`.
**Source:** CCP §12.1 (p.15: "A slave device does not respond to any commands unless being addressed by a prior CONNECT
command with the correct station address"), §12.15 (p.30: "off line" state).

### SW_SDD_43
**Type:** Design rule
**Name:** Unknown / unsupported commands
**Description:** In state `CONNECTED`, a CRO whose command code has no entry in `CMD_HANDLERS` — including valid CCP
commands outside the six-command baseline — is answered with `ERR_UNKNOWN_COMMAND` (`0x30`) and the received CTR. The
connection state is not changed (SW_SDD_44).
**Source:** CCP §11 (p.14: `0x30` unknown command, C3); scope per guidelines. See ambiguity RA-3.

### SW_SDD_44
**Type:** Design rule
**Name:** Error response policy
**Description:**
1. Every handler error is reported as a CRM `[0xFF, err, CTR, 0, 0, 0, 0, 0]` (`ccp_build_dto`), with the CTR of the
   offending CRO.
2. Only the return codes of `SW_SDD_4` are emitted; error category semantics (C1 wait/retry, C3 terminate) are
   master-side actions (CCP §11, §13, p.14, p.44).
3. An error response does **not** change `ccp_state`, memory, or MTAs (all checks precede all side effects). In particular,
   after a C3 error the ECU stays `CONNECTED`; the master terminates the session with `DISCONNECT` (ASM-16).
4. Asynchronous Event Messages (PID `0xFE`) are not generated in the baseline.

The following table gives the complete error matrix of the baseline (derived from CCP §16.1, p.48):

| Command | Condition | Code |
|---|---|---|
| any (`CONNECTED`) | command code not supported | `0x30` |
| any (`CONNECTED`) | `cro_queue` full when the CRO arrives | `0x10` |
| `SET_MTA` | MTA number ∉ {0,1}; address/extension unmapped | `0x32` |
| `SET_MTA` | target region neither readable nor writable (classified) | `0x33` |
| `DNLOAD` | size ∉ 1..5; MTA0 unset; range outside one region | `0x32` |
| `DNLOAD` | target region not writable (ROM) | `0x33` |
| `UPLOAD` | size ∉ 1..5; MTA0 unset; range outside one region | `0x32` |
| `UPLOAD` | source region not readable (classified) | `0x33` |
| `DISCONNECT` | mode ∉ {0,1}; station address mismatch | `0x32` |
| `CONNECT` | station address mismatch | *(no response, RA-1)* |
| `GET_CCP_VERSION` | — | *(never fails)* |

### SW_SDD_45
**Type:** Design rule
**Name:** Response timing
**Description:** CCP requires the ACK within 25 ms of a command for the six commands (CCP §10, p.13). The design makes
each `ccp_background()` call O(1) and non-blocking (≤ 1 `hal_can_read`, ≤ 2 `hal_can_write`, 1 command). Therefore the
**platform shall call `ccp_background()` at least once per 5 ms** (ASM-17, an implementation requirement derived from
the 25 ms limit allowing for queueing and one transmit retry); the SDD does not otherwise measure time.
**Source:** CCP §10 (p.13), §11 (p.14 "timeout").

### SW_SDD_46
**Type:** Design rule
**Name:** HAL usage rules
**Description:**
1. The CCP module uses only `hal_can_read()` and `hal_can_write()` with the unchanged signatures of §2.3.
2. `buff == []` (and nothing else) means no frame; the associated `can_id` is unspecified and ignored.
3. DTOs are passed to `hal_can_write` as lists of exactly 8 integers; the list passed is a copy, so the HAL cannot alter
   CCP state.
4. A `False` result is handled by `ccp_send_dto` / `ccp_flush_pending_dto` (retry up to `CCP_TX_MAX_ATTEMPTS`, then drop).
**Source:** `guidelines/sdd_guidelines.md` (CAN receive/transmit interface, contract clarification).

---

## 7. Command message encodings

Positions are CRO/DTO byte indices. `x` = don't care (CRO: any value accepted; DTO: transmitted as `0x00`, ASM-6).
All DTOs below are CRMs: byte 0 = `0xFF`, byte 1 = return code, byte 2 = CTR.

| Command | CRO bytes 0..7 | Positive DTO bytes 3..7 | Spec |
|---|---|---|---|
| `CONNECT` | `01 CTR st_lo st_hi x x x x` | `x x x x x` | p.15 |
| `GET_CCP_VERSION` | `1B CTR main rel x x x x` | `2 1 x x x` (main=2, release=1) | p.43 |
| `SET_MTA` | `02 CTR mta# ext a0 a1 a2 a3` | `x x x x x` | p.20 |
| `DNLOAD` | `03 CTR size d0 d1 d2 d3 d4` | `ext a0 a1 a2 a3` (MTA0 after post-increment) | p.21 |
| `UPLOAD` | `04 CTR size x x x x x` | `d0 .. d(size-1)` then padding | p.23 |
| `DISCONNECT` | `07 CTR mode x st_lo st_hi x x` | `x x x x x` | p.30 |

**Worked examples** (from the CCP document, with this design's default configuration where noted):

* `CONNECT` station `0x0200`, CTR `0x45`: CRO `01 45 00 02 -- -- -- --` → DTO `FF 00 45 -- -- -- -- --` (CCP p.15).
  With `CCP_STATION_ADDRESS = 0x0200` the ECU responds `FF 00 45 00 00 00 00 00`.
* `GET_CCP_VERSION` CTR `0x27`, desired 2.1: CRO `1B 27 02 01 -- -- -- --` → DTO `FF 00 27 02 01 -- -- --` (p.43).
* `SET_MTA` CTR `0x23`, MTA0, ext `0x02`, address `0x34002000`: CRO `02 23 00 02 34 00 20 00` → DTO `FF 00 23 -- -- -- -- --`
  (p.20; big-endian address bytes, `CCP_BYTE_ORDER = "big"`, ASM-3).
* `DNLOAD` CTR `0x23`, size 5, data `10 11 12 13 14`, MTA0 before = `0x34002000` ext `0x02`: CRO
  `03 23 05 10 11 12 13 14` → DTO `FF 00 23 02 34 00 20 05` (p.21).
* `UPLOAD` CTR `0x23`, size 4, data at MTA0 `10 11 12 13`: CRO `04 23 04 -- -- -- -- --` → DTO `FF 00 23 10 11 12 13 --` (p.23).
* `DISCONNECT` CTR `0x23`, temporary, station `0x0208`: CRO `07 23 00 -- 08 02 -- --` → DTO `FF 00 23 -- -- -- -- --` (p.30).

(The examples use an address range that is not in the default memory map of `SW_SDD_7`; a test configuration may map
it.)

---

## 8. Flowcharts and state diagram

### 8.1 Background loop flowchart (`SW_SDD_20`)

#### 8.1.0 Top level — platform main loop and one `ccp_background()` iteration

```mermaid
flowchart TD
    S(["ECU startup"]) --> I["ccp_init()  [SW_SDD_18]"]
    I --> IOK{"returned True?"}
    IOK -- "False" --> DIS(["CCP disabled:<br/>configuration invalid"])
    IOK -- "True" --> L(["Main background loop:<br/>call ccp_background()  [SW_SDD_20]"])
    L --> FL["ccp_flush_pending_dto()  [SW_SDD_28]<br/>retry a rejected DTO; drop after CCP_TX_MAX_ATTEMPTS"]
    FL --> RX["ccp_poll_receive()  [SW_SDD_21]<br/>read at most one frame, enqueue valid CRO<br/>(flowchart 8.1.1)"]
    RX --> PD{"ccp_pending_dto is None?"}
    PD -- "no: wait for next iteration" --> END(["return to main loop"])
    PD -- "yes" --> PC["ccp_process_next_command()  [SW_SDD_24]<br/>(flowchart 8.1.2)"]
    PC --> END
    END --> L
```

#### 8.1.1 Receive path — `ccp_poll_receive()` (`SW_SDD_21`, `SW_SDD_22`, `SW_SDD_41`)

```mermaid
flowchart TD
    A["buff, can_id = hal_can_read()"] --> E{"buff == [] ?"}
    E -- "yes: no frame (can_id ignored)" --> R0(["return False"])
    E -- "no" --> ID{"can_id == CCP_CRO_CAN_ID?"}
    ID -- "no: not a CCP CRO, ignore" --> R0
    ID -- "yes" --> LEN{"len(buff) == 8 and<br/>all bytes in 0..255?"}
    LEN -- "no" --> DSC["ccp_diag.rx_discarded += 1"] --> R0
    LEN -- "yes" --> ENQ["ccp_cro_enqueue(buff)  [SW_SDD_22]"]
    ENQ --> QF{"queue accepted?"}
    QF -- "yes" --> R1(["return True"])
    QF -- "no: ccp_diag.queue_overflow += 1" --> ST{"ccp_state == CONNECTED and<br/>ccp_pending_dto is None?"}
    ST -- "no" --> R0
    ST -- "yes" --> BUSY["hal_can_write(BUSY DTO 0x10, CCP_DTO_CAN_ID)<br/>on False: ccp_diag.tx_dropped += 1"] --> R0
```

#### 8.1.2 Command path — `ccp_process_next_command()` (`SW_SDD_23`, `SW_SDD_24`, `SW_SDD_25`, `SW_SDD_27`)

```mermaid
flowchart TD
    A["cro = ccp_cro_dequeue()  [SW_SDD_23]"] --> EMP{"cro is None?"}
    EMP -- "yes: queue empty" --> RET(["return"])
    EMP -- "no" --> DSP["dto = ccp_dispatch_cro(cro)  [SW_SDD_25]<br/>(flowchart 8.2)"]
    DSP --> RSP{"dto is None?"}
    RSP -- "yes: no response required" --> RET
    RSP -- "no" --> TX["ccp_send_dto(dto)  [SW_SDD_27]<br/>hal_can_write(dto, CCP_DTO_CAN_ID)"]
    TX --> OK{"HAL accepted?"}
    OK -- "yes" --> RET
    OK -- "no" --> PEND["ccp_pending_dto = dto<br/>ccp_pending_dto_attempts = 1"] --> RET
```

### 8.2 Dispatch and command-handling flowcharts (`SW_SDD_25`, `SW_SDD_35` – `SW_SDD_40`)

#### 8.2.1 Dispatcher — `ccp_dispatch_cro()` (`SW_SDD_25`, `SW_SDD_42`, `SW_SDD_43`)

```mermaid
flowchart TD
    A["ccp_dispatch_cro(cro)<br/>cmd = cro[0], ctr = cro[1]"] --> G{"ccp_state == CONNECTED?"}
    G -- "no" --> GC{"cmd == CMD_CONNECT?"}
    GC -- "no" --> IGN["ccp_diag.ignored_not_connected += 1<br/>return None (no response)"]
    GC -- "yes" --> CN["return ccp_cmd_connect(cro)"]
    G -- "yes" --> K{"cmd in CMD_HANDLERS?"}
    K -- "no" --> UNK["return DTO with err 0x30<br/>(unknown command)"]
    K -- "yes" --> H["return CMD_HANDLERS[cmd](cro)<br/>0x01 ccp_cmd_connect<br/>0x1B ccp_cmd_get_ccp_version<br/>0x02 ccp_cmd_set_mta<br/>0x03 ccp_cmd_dnload<br/>0x04 ccp_cmd_upload<br/>0x07 ccp_cmd_disconnect"]
```

#### 8.2.2 Session commands — `CONNECT`, `GET_CCP_VERSION`, `DISCONNECT` (`SW_SDD_35`, `SW_SDD_36`, `SW_SDD_40`)

`ccp_cmd_connect`:

```mermaid
flowchart TD
    C0["station = cro[2] | cro[3] << 8"] --> C1{"station == CCP_STATION_ADDRESS?"}
    C1 -- "yes" --> C2["ccp_state = CONNECTED<br/>(MTAs kept if resuming)<br/>return ACK"]
    C1 -- "no" --> C3{"ccp_state == CONNECTED?"}
    C3 -- "yes" --> C4["ccp_state = TEMP_DISCONNECTED<br/>return None (no response)"]
    C3 -- "no" --> C5["return None (no response)"]
```

`ccp_cmd_get_ccp_version`:

```mermaid
flowchart TD
    V0["ctr = cro[1]"] --> V1["return ACK DTO with<br/>CCP_VERSION_MAJOR = 2, CCP_VERSION_RELEASE = 1"]
```

`ccp_cmd_disconnect`:

```mermaid
flowchart TD
    D0["mode = cro[2]<br/>station = cro[4] | cro[5] << 8"] --> D1{"mode in 0, 1 and<br/>station == CCP_STATION_ADDRESS?"}
    D1 -- "no" --> D2["return err 0x32"]
    D1 -- "yes" --> D3{"mode"}
    D3 -- "0 temporary" --> D4["ccp_state = TEMP_DISCONNECTED<br/>(MTAs kept)<br/>return ACK"]
    D3 -- "1 end of session" --> D5["ccp_reset_session()<br/>return ACK"]
```

#### 8.2.3 Memory commands — `SET_MTA`, `DNLOAD`, `UPLOAD` (`SW_SDD_37`, `SW_SDD_38`, `SW_SDD_39`)

`ccp_cmd_set_mta`:

```mermaid
flowchart TD
    M1{"mta# in 0, 1 and<br/>ccp_find_region(ext, addr) found?"}
    M1 -- "no" --> M32["return err 0x32"]
    M1 -- "yes" --> M2{"region readable or writable?"}
    M2 -- "no (classified)" --> M33["return err 0x33"]
    M2 -- "yes" --> M3["ccp_mta[mta#] = (ext, addr)<br/>return ACK"]
```

`ccp_cmd_dnload`:

```mermaid
flowchart TD
    D1{"size in 1..5 and<br/>ccp_mta[0] is set?"}
    D1 -- "no" --> D32["return err 0x32"]
    D1 -- "yes" --> D2{"ccp_mem_check(ext, addr, size, True)"}
    D2 -- "0x32 / 0x33" --> DERR["return that err"]
    D2 -- "ACK" --> D3["ccp_mem_write(ext, addr, data)<br/>ccp_mta[0] = (ext, addr + size)<br/>return ACK + new MTA0"]
```

`ccp_cmd_upload`:

```mermaid
flowchart TD
    U1{"size in 1..5 and<br/>ccp_mta[0] is set?"}
    U1 -- "no" --> U32["return err 0x32"]
    U1 -- "yes" --> U2{"ccp_mem_check(ext, addr, size, False)"}
    U2 -- "0x32 / 0x33" --> UERR["return that err"]
    U2 -- "ACK" --> U3["data = ccp_mem_read(ext, addr, size)<br/>ccp_mta[0] = (ext, addr + size)<br/>return ACK + data"]
```

### 8.3 Connection-state diagram (`SW_SDD_8`)

```mermaid
stateDiagram-v2
    [*] --> DISCONNECTED: ccp_init
    DISCONNECTED --> CONNECTED: CONNECT (station matches) / ACK
    CONNECTED --> CONNECTED: CONNECT (station matches) / ACK
    CONNECTED --> TEMP_DISCONNECTED: DISCONNECT mode 0 / ACK
    CONNECTED --> TEMP_DISCONNECTED: CONNECT to other station / no response
    CONNECTED --> DISCONNECTED: DISCONNECT mode 1 / ACK, session reset
    TEMP_DISCONNECTED --> CONNECTED: CONNECT (station matches) / ACK, MTAs kept
```

---

## 9. Assumptions

These are **implementation assumptions**, not normative CCP requirements. Normative statements always cite the CCP
document.

| ID | Assumption | Basis / impact |
|---|---|---|
| ASM-1 | Default `CCP_CRO_CAN_ID = 0x0210` and `CCP_DTO_CAN_ID = 0x0211` are placeholders. | CCP leaves identifier assignment to the slave description file (p.6). Replace per project. |
| ASM-2 | `CCP_STATION_ADDRESS = 0x0200` is a placeholder (value borrowed from the CCP p.15 example). | Station address is project-specific. |
| ASM-3 | Multi-byte memory addresses in CROs/DTOs use **big-endian** order by default (`CCP_BYTE_ORDER = "big"`). | CCP defines no byte order (p.6) except station addresses; every address example (p.20, 21, 22) is most-significant-byte first. Configurable. |
| ASM-4 | ECU memory is abstracted by a region table (`SW_SDD_7`, `SW_SDD_9`, `SW_SDD_12`) with all accesses through `ccp_mem_read`/`ccp_mem_write`. Default regions and sizes are placeholders. | The HAL (guidelines) provides CAN only; no memory-access interface may be added to the HAL without an approved CR. A hardware port replaces only these two functions and the map. |
| ASM-5 | `cro_queue` capacity is 16 CROs. | Taken from the guidelines' illustrative example. The master issues one command at a time (handshake, CCP p.5), so the queue is a robustness measure. |
| ASM-6 | Unused (don't-care) DTO bytes are transmitted as `0x00`. | CCP allows arbitrary values (p.8). |
| ASM-7 | `CCP_TX_MAX_ATTEMPTS = 3`. | Engineering choice; the master's own retry (CCP p.14) covers dropped responses. |
| ASM-8 | A command's side effects are not undone when its DTO is dropped after failed transmissions. | CCP defines no duplicate-command detection via CTR; a master retry of a dropped DNLOAD/UPLOAD response would re-execute the command (open issue OI-1). |
| ASM-9 | No resource protection (seed&key) exists, hence no resource is "protected" and `0x35` is never emitted; the reset of the protection status at end of session is a no-op. | `GET_SEED`/`UNLOCK`/`EXCHANGE_ID` are out of scope. |
| ASM-10 | A `CONNECT` addressed to a different station while `CONNECTED` moves this ECU to `TEMP_DISCONNECTED`. | CCP p.15: "A CONNECT command to another station temporary disconnects the active station". Only relevant on shared-CRO or broadcast topologies. |
| ASM-11 | A `CONNECT` whose station address does not match is not answered (no `0x32`). | See RA-1. |
| ASM-12 | `GET_CCP_VERSION` never rejects a desired version; compatibility is judged by the master. | CCP §9 (p.12) policies are stated for master/slave communication; §12.28 describes a "mutual identification" with no error code. |
| ASM-13 | `DNLOAD`/`UPLOAD` `size == 0` and use of an unset MTA0 are rejected with `0x32`. | CCP does not define either case; `0x32` is the closest code of the matrix (p.48). |
| ASM-14 | The design is realised in a single module `src/ccp_ecu.py`. | Allocation convenience only. |
| ASM-15 | Malformed CRO frames (DLC ≠ 8) are discarded silently. | CCP requires DLC 8 (p.7) but defines no response to violations. |
| ASM-16 | The ECU stays `CONNECTED` after sending a C3 error. | CCP's "FAULT/EXIT" transitions (p.14, p.44) describe the master's calibration-session state machine; no ECU action is specified. |
| ASM-17 | `ccp_background()` is invoked at least every 5 ms. | Derived from the 25 ms ACK timeout (p.13). |
| ASM-18 | The runtime is single-threaded; no function is re-entrant and there is no ISR access to the CCP globals. | Bare-metal polled architecture (guidelines). |
| ASM-19 | `PID 0xFE` Event Messages, DAQ messages, and error categories C0/C2 are never emitted. | Out of baseline scope. |

---

## 10. Specification ambiguities and their resolution

| ID | Ambiguity / conflict | Resolution in this design | Status |
|---|---|---|---|
| RA-1 | CCP p.15 says a slave "does not respond to any commands unless being addressed by a prior CONNECT command with the correct station address", whereas the matrix (p.48) lists "Invalid station address" under CONNECT with `0x32`. | Follow the normative text of §12.1: no response to a CONNECT for another station. `0x32` is used for the invalid station address of `DISCONNECT`, where the ECU is already connected. | Resolved by design; **confirm with CCP owner**. |
| RA-2 | `hal_can_read` no-frame case: previous prompt mentions `frame_available = False` that does not exist in the signature. | `buff == []` is the sole no-frame indicator; `can_id` unspecified in that case (guidelines). | Resolved. |
| RA-3 | Handling of valid-but-out-of-scope commands (e.g. `SHORT_UP`): `0x30` (unknown command) vs `0x36` (function not available). | `0x30` (the baseline ECU does not know them). Revisit when commands are added by UPDATE. | Resolved by design. |
| RA-4 | Byte order of 32-bit addresses is not defined by the protocol (p.6). | Configurable, default big-endian per examples (ASM-3). | Resolved by assumption. |
| RA-5 | `DNLOAD` carries "up to 5 bytes" (p.21) and the matrix lists "Data block size >5" → `0x32` (p.48), but a size of 0 is not addressed. | Valid sizes 1..5; size 0 → `0x32` (ASM-13). | Resolved by assumption. |
| RA-6 | Behavior for DNLOAD/UPLOAD without prior SET_MTA is undefined. | `0x32` (ASM-13). | Resolved by assumption. |
| RA-7 | The guidelines reference `steps/spec2sdd_ecu_python.md` (project instructions) which is not present in the repository; only `guidelines/sdd_guidelines.md` was available. | The guidelines file was used as the sole design-prompt input. | Reported. |

**Open issue OI-1:** CCP 2.1 contains no duplicate-command filtering rule for retried CROs with an identical CTR; the
design therefore executes every received CRO. Idempotence of retried `DNLOAD`/`UPLOAD` is the master's responsibility.

---

## 11. Traceability matrix

| SDD requirement | Design element | CCP source (section / printed page) |
|---|---|---|
| SW_SDD_1 | Version constants | §8–§9 p.12; §12.28 p.43 |
| SW_SDD_2 | Command codes | §10 p.13; §12.1/12.5/12.6/12.8/12.15/12.28 |
| SW_SDD_3 | Packet ID `0xFF` | §7.2.2 p.7–8 |
| SW_SDD_4 | Return codes | §11 p.14; §16.1 p.48 |
| SW_SDD_5 | Frame/block limits | §7.2.1 p.7; §7.2.2 p.8; §12.6 p.21; §12.8 p.23 |
| SW_SDD_6 | Identifiers, station address, byte order | §7.1 p.6; §12.1 p.15 |
| SW_SDD_7, 9, 12 | Memory map | §12.5 p.20; §16.1 p.48 |
| SW_SDD_8, 10 | Connection state | §6.1 p.5; §12.1 p.15; §12.15 p.30 |
| SW_SDD_11 | MTA0/MTA1 | §12.5 p.20 |
| SW_SDD_13, 21–24 | Receive/queue/process path | §6.1 p.5; §7.1–7.2.1 p.6–7 |
| SW_SDD_14, 15, 27, 28 | Response transmission and retry | §10 p.13; §11 p.14 |
| SW_SDD_16 | Diagnostics | (implementation) |
| SW_SDD_17, 25 | Dispatch | §7.2.1 p.7; §10 p.13 |
| SW_SDD_18, 19 | Init / session reset | §12.15 p.30 |
| SW_SDD_20 | Background loop | guidelines; §6.1 p.5 |
| SW_SDD_26 | DTO construction | §7.2.2 p.8 |
| SW_SDD_29, 30 | Address encoding | §7.1 p.6; §12.5 p.20; §12.6 p.21 |
| SW_SDD_31–34 | Memory access | §12.6 p.21; §12.8 p.23; §16.1 p.48 |
| SW_SDD_35 | CONNECT | §12.1 p.15; §12.15 p.30; §16.1 p.48 |
| SW_SDD_36 | GET_CCP_VERSION | §12.28 p.43; §8–§9 p.12 |
| SW_SDD_37 | SET_MTA | §12.5 p.20; §16.1 p.48 |
| SW_SDD_38 | DNLOAD | §12.6 p.21; §14.2 p.45; §16.1 p.48 |
| SW_SDD_39 | UPLOAD | §12.8 p.23; §14.3 p.45; §16.1 p.48 |
| SW_SDD_40 | DISCONNECT | §12.15 p.30; §16.1 p.48 |
| SW_SDD_41 | CRO acceptance | §7.2.1 p.7 |
| SW_SDD_42 | Session gating | §12.1 p.15; §12.15 p.30 |
| SW_SDD_43 | Unknown command | §11 p.14 |
| SW_SDD_44 | Error policy | §11 p.14; §13 p.44; §16.1 p.48 |
| SW_SDD_45 | Timing | §10 p.13; §11 p.14 |
| SW_SDD_46 | HAL usage | guidelines |

Command → requirement summary:

| Command | Design requirements |
|---|---|
| `CONNECT` | SW_SDD_2, 8, 10, 25, 35, 42 |
| `GET_CCP_VERSION` | SW_SDD_1, 2, 25, 36 |
| `SET_MTA` | SW_SDD_2, 7, 9, 11, 12, 30, 31, 37 |
| `DNLOAD` | SW_SDD_2, 5, 11, 29, 31–34, 38 |
| `UPLOAD` | SW_SDD_2, 5, 11, 31–33, 39 |
| `DISCONNECT` | SW_SDD_2, 8, 10, 19, 40 |

---

## 12. Review checklist and limitations

| Check | Result |
|---|---|
| All six baseline commands designed with CRO/DTO encodings, handlers, state, errors | Yes (§5, §7) |
| No out-of-scope command designed | Yes (§1.2; only dispatch rule `SW_SDD_43`) |
| HAL signatures unchanged; no third return value | Yes (§2.3, `SW_SDD_46`) |
| Flowchart consistent with function names/data structures | Yes (§8; names verified against §3–§6) |
| Every `SW_SDD_n` has a CCP or guidelines source / assumption | Yes (§11) |
| Requirement IDs unique and consecutive (1–46) | Yes |
| Markdown and PDF same revision | Verify via the History date (2026-12-04) |

**Limitations:** the SDD was produced without executing any code; no tests were run. Placeholders (CAN IDs, station
address, memory map) require project-specific values before integration. Behaviors listed in §10 need confirmation by
the protocol owner where marked.
