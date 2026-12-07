"""ECU-side CAN Calibration Protocol (CCP 2.1) component.

Implements the design in docs/sdd/CCP_sdd_ecu_python.md (SW_SDD_1 .. SW_SDD_29, SW_SDD_36, SW_SDD_37) for
the commands CONNECT, GET_CCP_VERSION, SET_MTA, DNLOAD, DNLOAD_6, UPLOAD, SHORT_UP and DISCONNECT.
The main program's background loop calls ccp_background() repeatedly.
"""
from typing import Callable, Dict, List, Optional, Tuple

from can_hal import hal_can_read, hal_can_write

# SW_SDD_1 -- protocol constants
CCP_CRO_CAN_ID = 0x210
CCP_DTO_CAN_ID = 0x211
CCP_STATION_ADDRESS = 0x0200
CCP_VERSION_MAJOR = 2
CCP_VERSION_MINOR = 1
CCP_FRAME_LENGTH = 8
CCP_PID_CRM = 0xFF

CCP_CMD_CONNECT = 0x01
CCP_CMD_SET_MTA = 0x02
CCP_CMD_DNLOAD = 0x03
CCP_CMD_DNLOAD_6 = 0x23
CCP_CMD_UPLOAD = 0x04
CCP_CMD_SHORT_UP = 0x0F
CCP_CMD_DISCONNECT = 0x07
CCP_CMD_GET_CCP_VERSION = 0x1B

CCP_CRC_OK = 0x00
CCP_CRC_UNKNOWN_COMMAND = 0x30
CCP_CRC_OUT_OF_RANGE = 0x32
CCP_CRC_ACCESS_DENIED = 0x33

CCP_CRO_QUEUE_SIZE = 16
CCP_RX_READ_MAX = 16
CCP_TX_RETRY_MAX = 3
CCP_MAX_BLOCK = 5
CCP_DNLOAD6_SIZE = 6
CCP_MEM_SIZE = 0x10000

# SW_SDD_4 -- (extension, start, end_exclusive, writable)
CCP_MEM_MAP: List[Tuple[int, int, int, bool]] = [
    (0, 0x00000000, 0x00000100, False),
    (0, 0x00000100, 0x00010000, True),
]

# SW_SDD_2..6 -- protocol state
ccp_connected: bool = False
ccp_mta: List[Optional[List[int]]] = [None, None]
ccp_memory: bytearray = bytearray(CCP_MEM_SIZE)
cro_queue: List[List[int]] = []
tx_pending: Optional[List[int]] = None
tx_retry_count: int = 0


def ccp_init() -> bool:
    """Initialize the CCP component at ECU start-up.

    Resets all protocol state: ccp_connected = False, ccp_mta = [None, None],
    cro_queue emptied, tx_pending = None, tx_retry_count = 0, and ccp_memory
    filled with zero bytes.

    Returns:
        bool: True on success (always, since no resource can fail to initialize).
    """
    global ccp_connected, ccp_mta, ccp_memory, cro_queue, tx_pending, tx_retry_count
    ccp_connected = False
    ccp_mta = [None, None]
    ccp_memory = bytearray(CCP_MEM_SIZE)
    cro_queue = []
    tx_pending = None
    tx_retry_count = 0
    return True


def ccp_pack_u32(value: int) -> List[int]:
    """Return the 4 bytes of value & 0xFFFFFFFF, most significant byte first."""
    value &= 0xFFFFFFFF
    return [(value >> 24) & 0xFF, (value >> 16) & 0xFF, (value >> 8) & 0xFF, value & 0xFF]


def ccp_unpack_u32(data: List[int]) -> int:
    """Convert 4 bytes (most significant first) to an unsigned integer."""
    return (data[0] << 24) | (data[1] << 16) | (data[2] << 8) | data[3]


def ccp_build_crm(err: int, ctr: int, payload: Optional[List[int]] = None) -> List[int]:
    """Build a command return message (DTO with PID 0xFF).

    Parameters:
        err (int): Command return code (byte 1).
        ctr (int): Command counter copied from the CRO (byte 2).
        payload (Optional[List[int]]): Up to 5 bytes for DTO bytes 3..7.

    Returns:
        List[int]: 8 integers: [0xFF, err, ctr, *payload, 0 ...] padded with 0x00.
    """
    dto = [CCP_PID_CRM, err & 0xFF, ctr & 0xFF] + list(payload or [])
    return (dto + [0] * CCP_FRAME_LENGTH)[:CCP_FRAME_LENGTH]


def ccp_check_memory_access(ext: int, addr: int, size: int, write: bool) -> int:
    """Validate access to size bytes starting at (ext, addr).

    Every byte address addr .. addr+size-1 is looked up in CCP_MEM_MAP.

    Returns:
        int: CCP_CRC_OUT_OF_RANGE (0x32) if any byte is not mapped;
        else CCP_CRC_ACCESS_DENIED (0x33) if write is True and any byte lies in
        a read-only region; else CCP_CRC_OK (0x00).
    """
    denied = False
    for address in range(addr, addr + size):
        region = None
        for entry in CCP_MEM_MAP:
            if entry[0] == ext and entry[1] <= address < entry[2]:
                region = entry
                break
        if region is None:
            return CCP_CRC_OUT_OF_RANGE
        if write and not region[3]:
            denied = True
    return CCP_CRC_ACCESS_DENIED if denied else CCP_CRC_OK


def ccp_cmd_connect(cro: List[int]) -> Optional[List[int]]:
    """Execute CONNECT (CCP 12.1, p.15).

    station = cro[2] | (cro[3] << 8)  (little-endian).
    * station == CCP_STATION_ADDRESS: ccp_connected = True; return CRM(0x00, CTR).
      A CONNECT while already connected is acknowledged and changes no other state.
    * station != CCP_STATION_ADDRESS: this ECU is not addressed; ccp_connected is
      set to False (temporary disconnect, state such as MTA is kept) and None is
      returned (no response).

    Returns:
        Optional[List[int]]: CRM or None.
    """
    global ccp_connected
    station = cro[2] | (cro[3] << 8)
    if station != CCP_STATION_ADDRESS:
        ccp_connected = False
        return None
    ccp_connected = True
    return ccp_build_crm(CCP_CRC_OK, cro[1])


def ccp_cmd_get_ccp_version(cro: List[int]) -> Optional[List[int]]:
    """Execute GET_CCP_VERSION (CCP 12.28, p.43).

    The desired version in cro[2], cro[3] is accepted but not evaluated; the CRM
    is always positive and reports the implemented version. No state is changed.

    Returns:
        Optional[List[int]]: CRM(0x00, CTR, [CCP_VERSION_MAJOR, CCP_VERSION_MINOR]).
    """
    return ccp_build_crm(CCP_CRC_OK, cro[1], [CCP_VERSION_MAJOR, CCP_VERSION_MINOR])


def ccp_cmd_set_mta(cro: List[int]) -> Optional[List[int]]:
    """Execute SET_MTA (CCP 12.5, p.20).

    mta_no = cro[2]; ext = cro[3]; addr = big-endian 32-bit value of cro[4..7].
    * mta_no not in (0, 1): CRM(CCP_CRC_OUT_OF_RANGE).
    * (ext, addr) not mapped in CCP_MEM_MAP: CRM(CCP_CRC_OUT_OF_RANGE).
    * Otherwise ccp_mta[mta_no] = [ext, addr]; CRM(CCP_CRC_OK).
    On any error the previous MTA values are unchanged. Writability is not tested.

    Returns:
        Optional[List[int]]: CRM.
    """
    mta_no, ext = cro[2], cro[3]
    addr = ccp_unpack_u32(cro[4:8])
    if mta_no not in (0, 1) or ccp_check_memory_access(ext, addr, 1, False) != CCP_CRC_OK:
        return ccp_build_crm(CCP_CRC_OUT_OF_RANGE, cro[1])
    ccp_mta[mta_no] = [ext, addr]
    return ccp_build_crm(CCP_CRC_OK, cro[1])


def ccp_cmd_dnload(cro: List[int]) -> Optional[List[int]]:
    """Execute DNLOAD (CCP 12.6, p.21).

    size = cro[2]. Checks, in order (no state change on error):
    1. size not in 1..CCP_MAX_BLOCK: CRM(CCP_CRC_OUT_OF_RANGE).
    2. ccp_mta[0] is None: CRM(CCP_CRC_OUT_OF_RANGE).
    3. ccp_check_memory_access(ext, addr, size, True) != 0: CRM(that code).
    On success cro[3:3+size] is copied to ccp_memory[addr:addr+size], the MTA0
    address is post-incremented by size (modulo 2**32) and the CRM carries the
    MTA0 extension and the new address (big-endian) in DTO bytes 3..7.

    Returns:
        Optional[List[int]]: CRM.
    """
    size = cro[2]
    if not 1 <= size <= CCP_MAX_BLOCK:
        return ccp_build_crm(CCP_CRC_OUT_OF_RANGE, cro[1])
    mta = ccp_mta[0]
    if mta is None:
        return ccp_build_crm(CCP_CRC_OUT_OF_RANGE, cro[1])
    ext, addr = mta
    err = ccp_check_memory_access(ext, addr, size, True)
    if err != CCP_CRC_OK:
        return ccp_build_crm(err, cro[1])
    ccp_memory[addr:addr + size] = bytes(cro[3:3 + size])
    new_addr = (addr + size) & 0xFFFFFFFF
    ccp_mta[0] = [ext, new_addr]
    return ccp_build_crm(CCP_CRC_OK, cro[1], [ext] + ccp_pack_u32(new_addr))


def ccp_cmd_dnload_6(cro: List[int]) -> Optional[List[int]]:
    """Execute DNLOAD_6 (CCP 12.7, p.22).

    There is no size field: data = cro[2:8], exactly CCP_DNLOAD6_SIZE (6) bytes.
    Checks, in order (no state change on error):
    1. ccp_mta[0] is None: CRM(CCP_CRC_OUT_OF_RANGE).
    2. ccp_check_memory_access(ext, addr, 6, True) != 0: CRM(that code); all 6
       bytes are checked before any byte is written.
    On success cro[2:8] is copied to ccp_memory[addr:addr+6], the MTA0 address is
    post-incremented by 6 (modulo 2**32) and the CRM carries the MTA0 extension
    and the new address (big-endian) in DTO bytes 3..7. MTA1 is not used.

    Returns:
        Optional[List[int]]: CRM.
    """
    mta = ccp_mta[0]
    if mta is None:
        return ccp_build_crm(CCP_CRC_OUT_OF_RANGE, cro[1])
    ext, addr = mta
    err = ccp_check_memory_access(ext, addr, CCP_DNLOAD6_SIZE, True)
    if err != CCP_CRC_OK:
        return ccp_build_crm(err, cro[1])
    ccp_memory[addr:addr + CCP_DNLOAD6_SIZE] = bytes(cro[2:2 + CCP_DNLOAD6_SIZE])
    new_addr = (addr + CCP_DNLOAD6_SIZE) & 0xFFFFFFFF
    ccp_mta[0] = [ext, new_addr]
    return ccp_build_crm(CCP_CRC_OK, cro[1], [ext] + ccp_pack_u32(new_addr))


def ccp_cmd_upload(cro: List[int]) -> Optional[List[int]]:
    """Execute UPLOAD (CCP 12.8, p.23).

    size = cro[2]. Checks, in order (no state change on error):
    1. size not in 1..CCP_MAX_BLOCK: CRM(CCP_CRC_OUT_OF_RANGE).
    2. ccp_mta[0] is None: CRM(CCP_CRC_OUT_OF_RANGE).
    3. ccp_check_memory_access(ext, addr, size, False) != 0: CRM(CCP_CRC_OUT_OF_RANGE).
    On success the CRM carries ccp_memory[addr:addr+size] in DTO bytes 3.. and the
    MTA0 address is post-incremented by size. The new MTA0 is not reported.

    Returns:
        Optional[List[int]]: CRM.
    """
    size = cro[2]
    if not 1 <= size <= CCP_MAX_BLOCK:
        return ccp_build_crm(CCP_CRC_OUT_OF_RANGE, cro[1])
    mta = ccp_mta[0]
    if mta is None:
        return ccp_build_crm(CCP_CRC_OUT_OF_RANGE, cro[1])
    ext, addr = mta
    if ccp_check_memory_access(ext, addr, size, False) != CCP_CRC_OK:
        return ccp_build_crm(CCP_CRC_OUT_OF_RANGE, cro[1])
    data = list(ccp_memory[addr:addr + size])
    ccp_mta[0] = [ext, (addr + size) & 0xFFFFFFFF]
    return ccp_build_crm(CCP_CRC_OK, cro[1], data)


def ccp_cmd_short_up(cro: List[int]) -> Optional[List[int]]:
    """Execute SHORT_UP (CCP 12.9, p.24).

    size = cro[2]; ext = cro[3]; addr = big-endian 32-bit value of cro[4..7].
    Checks, in order (no state change on error):
    1. size not in 1..CCP_MAX_BLOCK: CRM(CCP_CRC_OUT_OF_RANGE).
    2. ccp_check_memory_access(ext, addr, size, False) != 0: CRM(CCP_CRC_OUT_OF_RANGE).
    On success the CRM carries ccp_memory[addr:addr+size] in DTO bytes 3.. .
    ccp_mta (MTA0/MTA1) and ccp_memory are neither used nor modified.

    Returns:
        Optional[List[int]]: CRM.
    """
    size, ext = cro[2], cro[3]
    addr = ccp_unpack_u32(cro[4:8])
    if not 1 <= size <= CCP_MAX_BLOCK:
        return ccp_build_crm(CCP_CRC_OUT_OF_RANGE, cro[1])
    if ccp_check_memory_access(ext, addr, size, False) != CCP_CRC_OK:
        return ccp_build_crm(CCP_CRC_OUT_OF_RANGE, cro[1])
    return ccp_build_crm(CCP_CRC_OK, cro[1], list(ccp_memory[addr:addr + size]))


def ccp_cmd_disconnect(cro: List[int]) -> Optional[List[int]]:
    """Execute DISCONNECT (CCP 12.15, p.30).

    mode = cro[2]; station = cro[4] | (cro[5] << 8) (little-endian). Checks in order:
    1. mode not in (0x00, 0x01): CRM(CCP_CRC_OUT_OF_RANGE).
    2. station != CCP_STATION_ADDRESS: CRM(CCP_CRC_OUT_OF_RANGE).
    On error the ECU stays connected. On success the positive CRM is built, then
    * mode 0x00 (temporary): ccp_connected = False; MTA values are retained.
    * mode 0x01 (end of session): ccp_connected = False and ccp_mta = [None, None].

    Returns:
        Optional[List[int]]: CRM.
    """
    global ccp_connected, ccp_mta
    mode = cro[2]
    station = cro[4] | (cro[5] << 8)
    if mode not in (0x00, 0x01) or station != CCP_STATION_ADDRESS:
        return ccp_build_crm(CCP_CRC_OUT_OF_RANGE, cro[1])
    dto = ccp_build_crm(CCP_CRC_OK, cro[1])
    ccp_connected = False
    if mode == 0x01:
        ccp_mta = [None, None]
    return dto


# SW_SDD_24 -- exactly the eight supported commands
CCP_COMMAND_TABLE: Dict[int, Callable[[List[int]], Optional[List[int]]]] = {
    CCP_CMD_CONNECT: ccp_cmd_connect,
    CCP_CMD_SET_MTA: ccp_cmd_set_mta,
    CCP_CMD_DNLOAD: ccp_cmd_dnload,
    CCP_CMD_DNLOAD_6: ccp_cmd_dnload_6,
    CCP_CMD_UPLOAD: ccp_cmd_upload,
    CCP_CMD_SHORT_UP: ccp_cmd_short_up,
    CCP_CMD_DISCONNECT: ccp_cmd_disconnect,
    CCP_CMD_GET_CCP_VERSION: ccp_cmd_get_ccp_version,
}


def ccp_dispatch(cro: List[int]) -> Optional[List[int]]:
    """Decode a CRO and execute the addressed command.

    Rules (in order):
    1. If len(cro) != 8: return None.
    2. If cro[0] == CCP_CMD_CONNECT: execute ccp_cmd_connect (works in any state).
    3. Else if not ccp_connected: return None (no response, CCP 12.1).
    4. Else look up cro[0] in CCP_COMMAND_TABLE and execute the handler.
    5. Unknown / unsupported command code: CRM with CCP_CRC_UNKNOWN_COMMAND (0x30).

    Parameters:
        cro (List[int]): 8 bytes (0..255).

    Returns:
        Optional[List[int]]: The 8-byte DTO to transmit, or None if no response
        shall be sent.
    """
    if len(cro) != CCP_FRAME_LENGTH:
        return None
    if cro[0] == CCP_CMD_CONNECT:
        return ccp_cmd_connect(cro)
    if not ccp_connected:
        return None
    handler = CCP_COMMAND_TABLE.get(cro[0])
    if handler is None:
        return ccp_build_crm(CCP_CRC_UNKNOWN_COMMAND, cro[1])
    return handler(cro)


def ccp_receive() -> int:
    """Read pending CAN frames and enqueue valid CROs.

    Calls hal_can_read() at most CCP_RX_READ_MAX times, stopping early when it
    returns an empty buff or when cro_queue holds CCP_CRO_QUEUE_SIZE entries
    (remaining frames stay in the driver). A frame is enqueued only if
    can_id == CCP_CRO_CAN_ID and len(buff) == 8; every other frame is discarded.

    Returns:
        int: Number of CROs appended to cro_queue by this call.
    """
    accepted = 0
    for _ in range(CCP_RX_READ_MAX):
        if len(cro_queue) >= CCP_CRO_QUEUE_SIZE:
            break
        buff, can_id = hal_can_read()
        if not buff:
            break
        if can_id == CCP_CRO_CAN_ID and len(buff) == CCP_FRAME_LENGTH:
            cro_queue.append(list(buff))
            accepted += 1
    return accepted


def ccp_send_pending() -> bool:
    """Try to transmit the DTO held in tx_pending.

    If tx_pending is None, returns True. Otherwise calls
    hal_can_write(tx_pending, CCP_DTO_CAN_ID). On True the slot is cleared and
    tx_retry_count reset. On False tx_retry_count is incremented; once it reaches
    CCP_TX_RETRY_MAX the DTO is dropped (slot cleared, counter reset).

    Returns:
        bool: True if no DTO remains pending after the call, False if the DTO
        stays pending for a later retry.
    """
    global tx_pending, tx_retry_count
    if tx_pending is None:
        return True
    if hal_can_write(tx_pending, CCP_DTO_CAN_ID):
        tx_pending = None
        tx_retry_count = 0
        return True
    tx_retry_count += 1
    if tx_retry_count >= CCP_TX_RETRY_MAX:
        tx_pending = None
        tx_retry_count = 0
        return True
    return False


def ccp_process() -> bool:
    """Process at most one queued CRO.

    Pops the oldest CRO from cro_queue, passes it to ccp_dispatch(), and if a DTO
    is returned stores it in tx_pending and calls ccp_send_pending().
    Precondition: tx_pending is None (guaranteed by ccp_background()).

    Returns:
        bool: True if a CRO was taken from the queue, False if the queue was empty.
    """
    global tx_pending
    if not cro_queue:
        return False
    dto = ccp_dispatch(cro_queue.pop(0))
    if dto is not None:
        tx_pending = dto
        ccp_send_pending()
    return True


def ccp_background() -> None:
    """Run one pass of CCP processing; call repeatedly from the background loop.

    Steps: (1) ccp_receive(); (2) ccp_send_pending(); (3) only if no DTO remains
    pending, ccp_process() (at most one CRO is handled per call).
    """
    ccp_receive()
    if ccp_send_pending():
        ccp_process()


def main(argv: Optional[List[str]] = None) -> int:
    """Host launcher: run the ECU background loop with the UDP CAN simulation.

    Options: --ecu-port (default 45010) and --tester-port (default 45011).
    Prints CCP_ECU_READY once initialized and loops until interrupted (Ctrl-C).

    Returns:
        int: 0 on normal termination.
    """
    import argparse
    import sys
    import time

    import can_hal
    import ccp_ipc

    parser = argparse.ArgumentParser(description="CCP ECU (host simulation)")
    parser.add_argument("--ecu-port", type=int, default=ccp_ipc.DEFAULT_ECU_PORT)
    parser.add_argument("--tester-port", type=int, default=ccp_ipc.DEFAULT_TESTER_PORT)
    args = parser.parse_args(argv)
    can_hal.configure(ccp_ipc.UdpEndpoint(args.ecu_port, args.tester_port))
    if not ccp_init():
        return 1
    print("CCP_ECU_READY", flush=True)
    try:
        while True:
            ccp_background()
            time.sleep(0.0005)
    except KeyboardInterrupt:
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
