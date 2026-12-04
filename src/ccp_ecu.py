"""CCP 2.1 ECU-side (slave) implementation.

Implements the six-command baseline of the approved SDD
``docs/sdd/CCP_sdd_ecu_python.md`` (CONNECT, GET_CCP_VERSION, SET_MTA, DNLOAD,
UPLOAD, DISCONNECT). Protocol authority: ``spec/ccp211_une.pdf``.

The module is a polled, non-blocking, single-threaded component: the platform's
main loop calls ``ccp_init()`` once and then ``ccp_background()`` at least every
5 ms (SW_SDD_20, SW_SDD_45). CAN access goes only through ``hal_can_read`` and
``hal_can_write`` (SW_SDD_46), resolved from this module's namespace at call time.

Running this file directly starts the ECU as a host-test process (see ``main``).
"""

from dataclasses import dataclass
from enum import IntEnum
from typing import Callable, Dict, List, Optional, Tuple

from can_hal import hal_can_read, hal_can_write

# --- SW_SDD_1: protocol version ------------------------------------------------
CCP_VERSION_MAJOR: int = 2
CCP_VERSION_RELEASE: int = 1

# --- SW_SDD_2: command codes ---------------------------------------------------
CMD_CONNECT: int = 0x01
CMD_SET_MTA: int = 0x02
CMD_DNLOAD: int = 0x03
CMD_UPLOAD: int = 0x04
CMD_DISCONNECT: int = 0x07
CMD_GET_CCP_VERSION: int = 0x1B

# --- SW_SDD_3: packet id of a Command Return Message ---------------------------
PID_CRM: int = 0xFF

# --- SW_SDD_4: return codes emitted by this design -----------------------------
ERR_ACK: int = 0x00
ERR_CMD_PROC_BUSY: int = 0x10
ERR_UNKNOWN_COMMAND: int = 0x30
ERR_OUT_OF_RANGE: int = 0x32
ERR_ACCESS_DENIED: int = 0x33

# --- SW_SDD_5: frame and block limits ------------------------------------------
CCP_FRAME_LEN: int = 8
CCP_MAX_CAN_ID: int = 0x7FF
CCP_MAX_DATA_BLOCK: int = 5
CCP_ADDRESS_MAX: int = 0xFFFFFFFF

# --- SW_SDD_6: project configuration (placeholders, ASM-1/2/3/5/7) --------------
CCP_CRO_CAN_ID: int = 0x0210
CCP_DTO_CAN_ID: int = 0x0211
CCP_STATION_ADDRESS: int = 0x0200
CCP_BYTE_ORDER: str = "big"
CCP_CRO_QUEUE_DEPTH: int = 16
CCP_TX_MAX_ATTEMPTS: int = 3

# --- SW_SDD_7: memory map (ext, base, size, readable, writable) (ASM-4) ---------
CCP_MEMORY_MAP_CONFIG: List[Tuple[int, int, int, bool, bool]] = [
    (0x00, 0x20000000, 0x1000, True, True),    # RAM
    (0x00, 0x08000000, 0x1000, True, False),   # ROM: write -> 0x33
    (0x00, 0x30000000, 0x0100, False, False),  # classified: access -> 0x33
]


# --- SW_SDD_8 ------------------------------------------------------------------
class CcpState(IntEnum):
    """Logical connection state of this ECU as seen by the CCP master.

    Members:
        DISCONNECTED (0): No active session; only CONNECT is answered.
        CONNECTED (1): Logical connection established; all supported commands answered.
        TEMP_DISCONNECTED (2): Temporary disconnect; session data (MTAs) retained;
            only CONNECT is answered.
    """

    DISCONNECTED = 0
    CONNECTED = 1
    TEMP_DISCONNECTED = 2


# --- SW_SDD_9 ------------------------------------------------------------------
@dataclass
class MemRegion:
    """One contiguous region of the ECU memory map.

    Attributes:
        ext: Address extension, 0..255.
        base: First address of the region, 0..0xFFFFFFFF.
        size: Region length in bytes, >= 1.
        readable: True if UPLOAD may read the region.
        writable: True if DNLOAD may write the region.
        data: Backing store, len(data) == size. Zero-filled by ccp_init.
    """

    ext: int
    base: int
    size: int
    readable: bool
    writable: bool
    data: bytearray


# --- SW_SDD_10 .. SW_SDD_16: global state --------------------------------------
ccp_state: CcpState = CcpState.DISCONNECTED
ccp_mta: List[Optional[Tuple[int, int]]] = [None, None]
ccp_mem_map: List[MemRegion] = []
cro_queue: List[List[int]] = []
ccp_pending_dto: Optional[List[int]] = None
ccp_pending_dto_attempts: int = 0
ccp_diag: Dict[str, int] = {
    "rx_discarded": 0,
    "queue_overflow": 0,
    "tx_dropped": 0,
    "ignored_not_connected": 0,
}


# --- SW_SDD_18, SW_SDD_19: initialisation --------------------------------------
def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _config_valid() -> bool:
    """Validate SW_SDD_6 / SW_SDD_7 configuration."""
    ids = (CCP_CRO_CAN_ID, CCP_DTO_CAN_ID)
    if not all(_is_int(i) and 0 <= i <= CCP_MAX_CAN_ID for i in ids):
        return False
    if CCP_CRO_CAN_ID == CCP_DTO_CAN_ID:
        return False
    if not (_is_int(CCP_STATION_ADDRESS) and 0 <= CCP_STATION_ADDRESS <= 0xFFFF):
        return False
    if CCP_BYTE_ORDER not in ("big", "little"):
        return False
    if not (_is_int(CCP_CRO_QUEUE_DEPTH) and CCP_CRO_QUEUE_DEPTH >= 1):
        return False
    if not (_is_int(CCP_TX_MAX_ATTEMPTS) and CCP_TX_MAX_ATTEMPTS >= 1):
        return False

    regions: List[Tuple[int, int, int]] = []
    try:
        for ext, base, size, readable, writable in CCP_MEMORY_MAP_CONFIG:
            if not all(_is_int(v) for v in (ext, base, size)):
                return False
            if not isinstance(readable, bool) or not isinstance(writable, bool):
                return False
            if not 0 <= ext <= 255 or base < 0 or size < 1:
                return False
            if base + size - 1 > CCP_ADDRESS_MAX:
                return False
            for other_ext, other_base, other_size in regions:
                if other_ext == ext and base < other_base + other_size and other_base < base + size:
                    return False
            regions.append((ext, base, size))
    except (TypeError, ValueError):
        return False
    return True


def ccp_init() -> bool:
    """Initialize the CCP component and all protocol state (SW_SDD_18).

    Returns:
        True on success. False if the configuration is invalid; CCP is then left
        disabled (DISCONNECTED, empty queue) and ccp_background() shall not be called.
        Never raises for configuration errors; transmits no CAN frame.
    """
    global ccp_mem_map, ccp_pending_dto, ccp_pending_dto_attempts

    ccp_mem_map = []
    del cro_queue[:]
    ccp_pending_dto = None
    ccp_pending_dto_attempts = 0
    for key in ccp_diag:
        ccp_diag[key] = 0
    ccp_reset_session()

    if not _config_valid():
        return False

    ccp_mem_map = [
        MemRegion(ext, base, size, readable, writable, bytearray(size))
        for ext, base, size, readable, writable in CCP_MEMORY_MAP_CONFIG
    ]
    return True


def ccp_reset_session() -> None:
    """Invalidate all session state (SW_SDD_19).

    Sets ccp_state = DISCONNECTED and both MTAs to None. The protection-status reset
    is a no-op in this baseline (ASM-9). Memory contents, queue, pending DTO and
    diagnostics are untouched.
    """
    global ccp_state, ccp_mta
    ccp_state = CcpState.DISCONNECTED
    ccp_mta = [None, None]


# --- SW_SDD_20 .. SW_SDD_28: receive / command / transmit path -----------------
def ccp_background() -> None:
    """Execute one iteration of CCP processing (SW_SDD_20).

    Order: retry a pending DTO, read at most one CAN frame, then process at most one
    queued CRO if no DTO is pending. Bounded and non-blocking.
    """
    ccp_flush_pending_dto()
    ccp_poll_receive()
    if ccp_pending_dto is None:
        ccp_process_next_command()


def ccp_poll_receive() -> bool:
    """Read at most one CAN frame and queue it if it is a valid CRO (SW_SDD_21, SW_SDD_41).

    Returns:
        True if a CRO was appended to cro_queue; False otherwise.
    """
    buff, can_id = hal_can_read()
    if not buff:
        return False  # no frame; can_id is unspecified and not evaluated (SW_SDD_46)
    if can_id != CCP_CRO_CAN_ID:
        return False
    if len(buff) != CCP_FRAME_LEN or not all(_is_int(b) and 0 <= b <= 255 for b in buff):
        ccp_diag["rx_discarded"] += 1
        return False
    if ccp_cro_enqueue(buff):
        return True
    if ccp_state == CcpState.CONNECTED and ccp_pending_dto is None:
        busy = ccp_build_dto(ERR_CMD_PROC_BUSY, buff[1])
        if not hal_can_write(busy, CCP_DTO_CAN_ID):
            ccp_diag["tx_dropped"] += 1
    return False


def ccp_cro_enqueue(cro: List[int]) -> bool:
    """Append a copy of a CRO to cro_queue (SW_SDD_22). False (and overflow count) if full."""
    if len(cro_queue) >= CCP_CRO_QUEUE_DEPTH:
        ccp_diag["queue_overflow"] += 1
        return False
    cro_queue.append(list(cro))
    return True


def ccp_cro_dequeue() -> Optional[List[int]]:
    """Remove and return the oldest queued CRO, or None if the queue is empty (SW_SDD_23)."""
    if not cro_queue:
        return None
    return cro_queue.pop(0)


def ccp_process_next_command() -> None:
    """Process at most one queued CRO and transmit the resulting DTO (SW_SDD_24)."""
    if ccp_pending_dto is not None:
        return
    cro = ccp_cro_dequeue()
    if cro is None:
        return
    dto = ccp_dispatch_cro(cro)
    if dto is not None:
        ccp_send_dto(dto)


def ccp_dispatch_cro(cro: List[int]) -> Optional[List[int]]:
    """Parse a validated 8-byte CRO and route it to its handler (SW_SDD_25, SW_SDD_42, SW_SDD_43).

    Returns:
        The 8-byte DTO to transmit, or None when the ECU must not respond.
    """
    cmd = cro[0]
    ctr = cro[1]
    if ccp_state != CcpState.CONNECTED and cmd != CMD_CONNECT:
        ccp_diag["ignored_not_connected"] += 1
        return None
    handler = CMD_HANDLERS.get(cmd)
    if handler is None:
        return ccp_build_dto(ERR_UNKNOWN_COMMAND, ctr)
    return handler(cro)


def ccp_build_dto(err: int, ctr: int, data: Optional[List[int]] = None) -> List[int]:
    """Construct an 8-byte Command Return Message DTO (SW_SDD_26).

    Returns:
        [PID_CRM, err, ctr, d3..d7] padded with 0x00 (ASM-6).

    Raises:
        ValueError: if len(data) > 5 or any argument is outside 0..255.
    """
    payload = [] if data is None else list(data)
    if len(payload) > CCP_MAX_DATA_BLOCK:
        raise ValueError("DTO data longer than 5 bytes")
    for value in (err, ctr, *payload):
        if not _is_int(value) or not 0 <= value <= 255:
            raise ValueError(f"DTO field out of range 0..255: {value!r}")
    dto = [PID_CRM, err, ctr] + payload
    return dto + [0x00] * (CCP_FRAME_LEN - len(dto))


def ccp_send_dto(dto: List[int]) -> bool:
    """Transmit a DTO on CCP_DTO_CAN_ID; keep it for retry if the HAL rejects it (SW_SDD_27)."""
    global ccp_pending_dto, ccp_pending_dto_attempts
    if hal_can_write(list(dto), CCP_DTO_CAN_ID):
        return True
    ccp_pending_dto = list(dto)
    ccp_pending_dto_attempts = 1
    return False


def ccp_flush_pending_dto() -> bool:
    """Retry transmission of the pending DTO; drop it after CCP_TX_MAX_ATTEMPTS (SW_SDD_28)."""
    global ccp_pending_dto, ccp_pending_dto_attempts
    if ccp_pending_dto is None:
        return False
    if hal_can_write(list(ccp_pending_dto), CCP_DTO_CAN_ID):
        ccp_pending_dto = None
        ccp_pending_dto_attempts = 0
        return True
    ccp_pending_dto_attempts += 1
    if ccp_pending_dto_attempts >= CCP_TX_MAX_ATTEMPTS:
        # Recovery is left to the master's timeout/retry (CCP §11); effects are not undone (ASM-8).
        ccp_pending_dto = None
        ccp_pending_dto_attempts = 0
        ccp_diag["tx_dropped"] += 1
    return False


# --- SW_SDD_29 .. SW_SDD_34: addresses and memory ------------------------------
def ccp_encode_address(ext: int, addr: int) -> List[int]:
    """Encode extension + 32-bit address as 5 bytes [ext, a0..a3] in CCP_BYTE_ORDER (SW_SDD_29)."""
    return [ext] + list(addr.to_bytes(4, CCP_BYTE_ORDER))


def ccp_decode_address(raw: List[int]) -> int:
    """Decode four address bytes (CCP_BYTE_ORDER) into a 32-bit integer (SW_SDD_30)."""
    return int.from_bytes(bytes(raw), CCP_BYTE_ORDER)


def ccp_find_region(ext: int, addr: int) -> Optional[MemRegion]:
    """Return the region containing (ext, addr), or None if unmapped (SW_SDD_31)."""
    for region in ccp_mem_map:
        if region.ext == ext and region.base <= addr < region.base + region.size:
            return region
    return None


def ccp_mem_check(ext: int, addr: int, size: int, for_write: bool) -> int:
    """Check that an access of `size` bytes at (ext, addr) is permitted (SW_SDD_32).

    Returns:
        ERR_ACK, ERR_OUT_OF_RANGE (unmapped or not inside one region), or
        ERR_ACCESS_DENIED (region not writable / not readable). Range failures
        take precedence over permission failures.
    """
    region = ccp_find_region(ext, addr)
    if region is None or size < 1 or addr + size > region.base + region.size:
        return ERR_OUT_OF_RANGE
    if for_write and not region.writable:
        return ERR_ACCESS_DENIED
    if not for_write and not region.readable:
        return ERR_ACCESS_DENIED
    return ERR_ACK


def ccp_mem_read(ext: int, addr: int, size: int) -> List[int]:
    """Read `size` bytes from the ECU memory map (SW_SDD_33). Precondition: ccp_mem_check passed."""
    region = ccp_find_region(ext, addr)
    assert region is not None
    offset = addr - region.base
    return list(region.data[offset:offset + size])


def ccp_mem_write(ext: int, addr: int, data: List[int]) -> None:
    """Write bytes into the ECU memory map (SW_SDD_34). Precondition: ccp_mem_check passed."""
    region = ccp_find_region(ext, addr)
    assert region is not None
    offset = addr - region.base
    region.data[offset:offset + len(data)] = bytes(data)


# --- SW_SDD_35 .. SW_SDD_40: command handlers ----------------------------------
def ccp_cmd_connect(cro: List[int]) -> Optional[List[int]]:
    """Handle CONNECT (SW_SDD_35). CRO: [0x01, CTR, station_lo, station_hi, x, x, x, x].

    Returns the ACK DTO if the station address matches; otherwise None (RA-1, ASM-11).
    """
    global ccp_state
    ctr = cro[1]
    station = cro[2] | (cro[3] << 8)
    if station == CCP_STATION_ADDRESS:
        ccp_state = CcpState.CONNECTED  # MTAs are kept when resuming from TEMP_DISCONNECTED
        return ccp_build_dto(ERR_ACK, ctr)
    if ccp_state == CcpState.CONNECTED:
        ccp_state = CcpState.TEMP_DISCONNECTED  # ASM-10
    return None


def ccp_cmd_get_ccp_version(cro: List[int]) -> Optional[List[int]]:
    """Handle GET_CCP_VERSION (SW_SDD_36). Always reports the implemented version 2.1 (ASM-12)."""
    return ccp_build_dto(ERR_ACK, cro[1], [CCP_VERSION_MAJOR, CCP_VERSION_RELEASE])


def ccp_cmd_set_mta(cro: List[int]) -> Optional[List[int]]:
    """Handle SET_MTA (SW_SDD_37). CRO: [0x02, CTR, mta#, ext, a0, a1, a2, a3]."""
    ctr = cro[1]
    mta_number = cro[2]
    if mta_number not in (0, 1):
        return ccp_build_dto(ERR_OUT_OF_RANGE, ctr)
    ext = cro[3]
    addr = ccp_decode_address(cro[4:8])
    region = ccp_find_region(ext, addr)
    if region is None:
        return ccp_build_dto(ERR_OUT_OF_RANGE, ctr)
    if not region.readable and not region.writable:
        return ccp_build_dto(ERR_ACCESS_DENIED, ctr)
    ccp_mta[mta_number] = (ext, addr)
    return ccp_build_dto(ERR_ACK, ctr)


def ccp_cmd_dnload(cro: List[int]) -> Optional[List[int]]:
    """Handle DNLOAD (SW_SDD_38). CRO: [0x03, CTR, size, d0..d4].

    Writes `size` bytes at MTA0, post-increments MTA0 and returns the new MTA0
    (ext + address) in the ACK DTO. Errors leave memory and MTA0 unchanged.
    """
    ctr = cro[1]
    size = cro[2]
    mta = ccp_mta[0]
    if size < 1 or size > CCP_MAX_DATA_BLOCK or mta is None:  # ASM-13
        return ccp_build_dto(ERR_OUT_OF_RANGE, ctr)
    ext, addr = mta
    err = ccp_mem_check(ext, addr, size, True)
    if err != ERR_ACK:
        return ccp_build_dto(err, ctr)
    ccp_mem_write(ext, addr, cro[3:3 + size])
    new_addr = (addr + size) & CCP_ADDRESS_MAX
    ccp_mta[0] = (ext, new_addr)
    return ccp_build_dto(ERR_ACK, ctr, ccp_encode_address(ext, new_addr))


def ccp_cmd_upload(cro: List[int]) -> Optional[List[int]]:
    """Handle UPLOAD (SW_SDD_39). CRO: [0x04, CTR, size, x, x, x, x, x].

    Reads `size` bytes at MTA0 and post-increments MTA0; the new MTA0 is not reported.
    """
    ctr = cro[1]
    size = cro[2]
    mta = ccp_mta[0]
    if size < 1 or size > CCP_MAX_DATA_BLOCK or mta is None:  # ASM-13
        return ccp_build_dto(ERR_OUT_OF_RANGE, ctr)
    ext, addr = mta
    err = ccp_mem_check(ext, addr, size, False)
    if err != ERR_ACK:
        return ccp_build_dto(err, ctr)
    data = ccp_mem_read(ext, addr, size)
    ccp_mta[0] = (ext, (addr + size) & CCP_ADDRESS_MAX)
    return ccp_build_dto(ERR_ACK, ctr, data)


def ccp_cmd_disconnect(cro: List[int]) -> Optional[List[int]]:
    """Handle DISCONNECT (SW_SDD_40). CRO: [0x07, CTR, mode, x, station_lo, station_hi, x, x].

    mode 0x00 = temporary disconnect (session data kept), 0x01 = end of session.
    """
    global ccp_state
    ctr = cro[1]
    mode = cro[2]
    station = cro[4] | (cro[5] << 8)
    if mode not in (0x00, 0x01) or station != CCP_STATION_ADDRESS:
        return ccp_build_dto(ERR_OUT_OF_RANGE, ctr)
    if mode == 0x00:
        ccp_state = CcpState.TEMP_DISCONNECTED
    else:
        ccp_reset_session()
    return ccp_build_dto(ERR_ACK, ctr)


# --- SW_SDD_17: dispatch table -------------------------------------------------
CMD_HANDLERS: Dict[int, Callable[[List[int]], Optional[List[int]]]] = {
    CMD_CONNECT: ccp_cmd_connect,
    CMD_GET_CCP_VERSION: ccp_cmd_get_ccp_version,
    CMD_SET_MTA: ccp_cmd_set_mta,
    CMD_DNLOAD: ccp_cmd_dnload,
    CMD_UPLOAD: ccp_cmd_upload,
    CMD_DISCONNECT: ccp_cmd_disconnect,
}


# --- Host-test entry point (not used on the production ECU) --------------------
def main(argv: Optional[List[str]] = None) -> int:
    """Run the ECU as a host-test process: ccp_init() and a polled ccp_background() loop."""
    import argparse
    import time

    import can_hal
    import ccp_ipc

    parser = argparse.ArgumentParser(description="CCP ECU host-test process")
    parser.add_argument("--host", default=ccp_ipc.DEFAULT_HOST, help="IPC listen address")
    parser.add_argument("--port", type=int, default=ccp_ipc.DEFAULT_PORT, help="IPC listen port")
    args = parser.parse_args(argv)

    if not ccp_init():
        print("ccp_init() failed: invalid CCP configuration")
        return 1
    can_hal.configure("ecu", args.host, args.port)
    print(
        f"CCP ECU running (CRO id 0x{CCP_CRO_CAN_ID:03X}, DTO id 0x{CCP_DTO_CAN_ID:03X}, "
        f"station 0x{CCP_STATION_ADDRESS:04X}); listening on {args.host}:{args.port}. Ctrl+C to stop."
    )
    try:
        while True:
            ccp_background()
            time.sleep(0.001)  # keeps the loop period well under 5 ms (SW_SDD_45)
    except KeyboardInterrupt:
        print("\nCCP ECU stopped.")
    finally:
        can_hal.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
