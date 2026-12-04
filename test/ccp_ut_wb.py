"""White-box test cases for ``ccp_ut.py`` (specification: docs/unittest_spec/ccp_unittests.md).

Each function receives an ``InProcBackend`` (see ccp_ut.py) that is not yet started; the
case starts it (optionally with configuration overrides) and inspects the SDD-defined
module state. The expected values come from the unit-test specification, not from the
implementation. Every case raises AssertionError on a mismatch.
"""

from typing import Any, Callable, Dict, List, Optional

CRO_ID = 0x0210
DTO_ID = 0x0211


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def check_eq(actual: Any, expected: Any, what: str) -> None:
    check(actual == expected, f"{what}: got {actual!r}, expected {expected!r}")


def ack(ctr: int) -> List[int]:
    return [0xFF, 0x00, ctr, 0, 0, 0, 0, 0]


def err(code: int, ctr: int) -> List[int]:
    return [0xFF, code, ctr, 0, 0, 0, 0, 0]


def connect(b: Any, ctr: int = 1) -> None:
    check_eq(b.dto([0x01, ctr, 0x00, 0x02, 0, 0, 0, 0]), ack(ctr), "CONNECT response")


def set_mta0(b: Any, address: int, ctr: int = 2) -> None:
    raw = [0x02, ctr, 0x00, 0x00, *address.to_bytes(4, "big")]
    check_eq(b.dto(raw), ack(ctr), "SET_MTA response")


def ram(b: Any) -> bytearray:
    return b.ecu.ccp_mem_map[0].data


def new_cro(first: int, ctr: int) -> List[int]:
    return [first, ctr, 0x02, 0x01, 0, 0, 0, 0]


# --- section 3: initialisation ----------------------------------------------------
def ut_001(b: Any) -> None:
    b.start()
    ecu = b.ecu
    check_eq(b.init_result, True, "ccp_init() result")
    check_eq(int(ecu.ccp_state), 0, "ccp_state")
    check_eq(list(ecu.ccp_mta), [None, None], "ccp_mta")
    check_eq(list(ecu.cro_queue), [], "cro_queue")
    check(ecu.ccp_pending_dto is None, "ccp_pending_dto is not None")
    check_eq(ecu.ccp_pending_dto_attempts, 0, "ccp_pending_dto_attempts")
    check_eq(dict(ecu.ccp_diag), {"rx_discarded": 0, "queue_overflow": 0, "tx_dropped": 0,
                                  "ignored_not_connected": 0}, "ccp_diag")
    regions = [(r.ext, r.base, r.size, r.readable, r.writable) for r in ecu.ccp_mem_map]
    check_eq(regions, [(0, 0x20000000, 0x1000, True, True), (0, 0x08000000, 0x1000, True, False),
                       (0, 0x30000000, 0x100, False, False)], "ccp_mem_map layout")
    for r in ecu.ccp_mem_map:
        check(len(r.data) == r.size and not any(r.data), "region data not zero-filled")
    check_eq(b.writes, [], "frames transmitted by ccp_init")


def ut_002(b: Any) -> None:
    ok_region = (0, 0x20000000, 0x1000, True, True)
    variants = {
        "a": {"CCP_DTO_CAN_ID": CRO_ID},
        "b": {"CCP_CRO_CAN_ID": 0x800},
        "c": {"CCP_DTO_CAN_ID": -1},
        "d": {"CCP_STATION_ADDRESS": 0x10000},
        "e": {"CCP_STATION_ADDRESS": -1},
        "f": {"CCP_BYTE_ORDER": "middle"},
        "g": {"CCP_CRO_QUEUE_DEPTH": 0},
        "h": {"CCP_TX_MAX_ATTEMPTS": 0},
        "i": {"CCP_MEMORY_MAP_CONFIG": [ok_region, (0, 0x20000800, 0x1000, True, True)]},
        "j": {"CCP_MEMORY_MAP_CONFIG": [(0, 0x20000000, 0, True, True)]},
        "k": {"CCP_MEMORY_MAP_CONFIG": [(0, 0xFFFFFFF0, 0x20, True, True)]},
        "l": {"CCP_MEMORY_MAP_CONFIG": [(256, 0x20000000, 0x100, True, True)]},
    }
    for name, overrides in variants.items():
        b.start(overrides)
        check_eq(b.init_result, False, f"variant ({name}) ccp_init() result")
        check_eq(int(b.ecu.ccp_state), 0, f"variant ({name}) ccp_state")
        check_eq(list(b.ecu.cro_queue), [], f"variant ({name}) cro_queue")


def ut_003(b: Any) -> None:
    variants = {
        "a": {"CCP_CRO_CAN_ID": 0x000, "CCP_DTO_CAN_ID": 0x7FF},
        "b1": {"CCP_STATION_ADDRESS": 0x0000},
        "b2": {"CCP_STATION_ADDRESS": 0xFFFF},
        "c": {"CCP_BYTE_ORDER": "little"},
        "d": {"CCP_CRO_QUEUE_DEPTH": 1},
        "e": {"CCP_TX_MAX_ATTEMPTS": 1},
        "f": {"CCP_MEMORY_MAP_CONFIG": [(0, 0x1000, 0x10, True, True), (1, 0x1000, 0x10, True, True)]},
        "g": {"CCP_MEMORY_MAP_CONFIG": [(0, 0xFFFFFF00, 0x100, True, True)]},
    }
    for name, overrides in variants.items():
        b.start(overrides)
        check_eq(b.init_result, True, f"variant ({name}) ccp_init() result")


def ut_004(b: Any) -> None:
    b.start()
    ecu = b.ecu
    connect(b)
    set_mta0(b, 0x20000010)
    check_eq(b.dto([0x03, 3, 2, 0xAA, 0xBB, 0, 0, 0]), [0xFF, 0, 3, 0, 0x20, 0, 0, 0x12], "DNLOAD response")
    check_eq(list(ram(b)[0x10:0x12]), [0xAA, 0xBB], "RAM after DNLOAD")
    ecu.ccp_diag["rx_discarded"] = 1
    ecu.ccp_diag["queue_overflow"] = 1
    ecu.ccp_pending_dto = [0xFF] * 8
    check_eq(ecu.ccp_init(), True, "second ccp_init() result")
    check_eq(int(ecu.ccp_state), 0, "ccp_state")
    check_eq(list(ecu.ccp_mta), [None, None], "ccp_mta")
    check_eq(list(ecu.cro_queue), [], "cro_queue")
    check(ecu.ccp_pending_dto is None, "ccp_pending_dto not cleared")
    check_eq(ecu.ccp_pending_dto_attempts, 0, "ccp_pending_dto_attempts")
    check(all(v == 0 for v in ecu.ccp_diag.values()), f"ccp_diag not cleared: {ecu.ccp_diag}")
    check_eq(list(ecu.ccp_mem_map[0].data[0x10:0x12]), [0, 0], "RAM after re-init")


def ut_005(b: Any) -> None:
    b.start()
    ecu = b.ecu
    connect(b)
    set_mta0(b, 0x20000020)
    b.dto([0x03, 3, 1, 0x5A, 0, 0, 0, 0])
    ecu.cro_queue.append(new_cro(0x1B, 9))
    dummy = [0xFF, 0, 0, 0, 0, 0, 0, 0]
    ecu.ccp_pending_dto = dummy
    ecu.ccp_diag["tx_dropped"] = 2
    ecu.ccp_reset_session()
    check_eq(int(ecu.ccp_state), 0, "ccp_state")
    check_eq(list(ecu.ccp_mta), [None, None], "ccp_mta")
    check_eq(ram(b)[0x20], 0x5A, "memory byte")
    check_eq(len(ecu.cro_queue), 1, "cro_queue length")
    check(ecu.ccp_pending_dto is dummy, "ccp_pending_dto changed")
    check_eq(ecu.ccp_diag["tx_dropped"], 2, "ccp_diag['tx_dropped']")


# --- section 7/8: forced MTA0 -----------------------------------------------------
def forced_mta(b: Any, cro: List[int], address: int, code: int) -> None:
    b.start()
    connect(b)
    b.ecu.ccp_mta[0] = (0, address)
    check_eq(b.dto(cro), err(code, cro[1]), "response")
    check_eq(tuple(b.ecu.ccp_mta[0]), (0, address), "ccp_mta[0]")
    check(not any(b.ecu.ccp_mem_map[2].data), "classified data modified")


def ut_043(b: Any) -> None:
    forced_mta(b, [0x03, 5, 1, 0x99, 0, 0, 0, 0], 0x30000000, 0x33)


def ut_044(b: Any) -> None:
    forced_mta(b, [0x03, 5, 1, 0x99, 0, 0, 0, 0], 0x50000000, 0x32)


def ut_054(b: Any) -> None:
    forced_mta(b, [0x04, 5, 1, 0, 0, 0, 0, 0], 0x30000000, 0x33)


def ut_055(b: Any) -> None:
    forced_mta(b, [0x04, 5, 1, 0, 0, 0, 0, 0], 0x50000000, 0x32)


# --- section 10: dispatch ---------------------------------------------------------
def ut_075(b: Any) -> None:
    b.start()
    e = b.ecu
    check_eq(set(e.CMD_HANDLERS), {0x01, 0x02, 0x03, 0x04, 0x07, 0x1B}, "CMD_HANDLERS keys")
    check(all(callable(h) for h in e.CMD_HANDLERS.values()), "non-callable handler")
    constants = {"CMD_CONNECT": 1, "CMD_SET_MTA": 2, "CMD_DNLOAD": 3, "CMD_UPLOAD": 4, "CMD_DISCONNECT": 7,
                 "CMD_GET_CCP_VERSION": 0x1B, "PID_CRM": 0xFF, "ERR_ACK": 0, "ERR_CMD_PROC_BUSY": 0x10,
                 "ERR_UNKNOWN_COMMAND": 0x30, "ERR_OUT_OF_RANGE": 0x32, "ERR_ACCESS_DENIED": 0x33,
                 "CCP_VERSION_MAJOR": 2, "CCP_VERSION_RELEASE": 1, "CCP_MAX_DATA_BLOCK": 5}
    for name, value in constants.items():
        check_eq(getattr(e, name), value, name)


def ut_076(b: Any) -> None:
    b.start()
    e = b.ecu
    check(e.ccp_dispatch_cro([0x01, 1, 0x01, 0x02, 0, 0, 0, 0]) is None, "CONNECT mismatch not ignored")
    check(e.ccp_dispatch_cro([0x1B, 2, 2, 1, 0, 0, 0, 0]) is None, "GET_CCP_VERSION answered while DISCONNECTED")
    check_eq(e.ccp_diag["ignored_not_connected"], 1, "ignored_not_connected")
    check_eq(e.ccp_dispatch_cro([0x01, 3, 0x00, 0x02, 0, 0, 0, 0]), ack(3), "CONNECT match")
    check_eq(e.ccp_dispatch_cro([0x77, 4, 0, 0, 0, 0, 0, 0]), err(0x30, 4), "unknown command")


# --- section 11: receive path, queue, transmit path --------------------------------
def ut_079(b: Any) -> None:
    """Bytes outside 0..255 (CCP_UT_079) and the 9-byte list of CCP_UT_078 (WB add-on)."""
    b.start()
    e = b.ecu
    frames = [[1, 1, 0, 2, 0, 0, 0, 256], [1, 1, 0, 2, 0, 0, 0, -1], [1, 1, 0, 2, 0, 0, 0, 0, 0]]
    for count, frame in enumerate(frames, 1):
        b.rx.append((frame, CRO_ID))
        check_eq(e.ccp_poll_receive(), False, f"ccp_poll_receive() for {frame}")
        check_eq(e.ccp_diag["rx_discarded"], count, "rx_discarded")
    check_eq(list(e.cro_queue), [], "cro_queue")
    check_eq(b.writes, [], "frames written")


def ut_080(b: Any) -> None:
    b.start()
    for can_id in (0x0210, 0x0000, 0x07FF, 12345):
        b.rx.append(([], can_id))
        check_eq(b.ecu.ccp_poll_receive(), False, f"ccp_poll_receive() with can_id {can_id}")
    check_eq(list(b.ecu.cro_queue), [], "cro_queue")
    check(all(v == 0 for v in b.ecu.ccp_diag.values()), "counters changed")


def ut_081(b: Any) -> None:
    b.start()
    frame = [1, 1, 0, 2, 0, 0, 0, 0]
    b.rx.append((frame, CRO_ID))
    check_eq(b.ecu.ccp_poll_receive(), True, "ccp_poll_receive()")
    check_eq(list(b.ecu.cro_queue), [[1, 1, 0, 2, 0, 0, 0, 0]], "cro_queue")
    frame[0] = 0x99
    check_eq(list(b.ecu.cro_queue), [[1, 1, 0, 2, 0, 0, 0, 0]], "cro_queue after caller mutation")


def ut_082(b: Any) -> None:
    b.start()
    e = b.ecu
    check(e.ccp_cro_dequeue() is None, "dequeue on empty queue")
    a, c, d = new_cro(1, 1), new_cro(2, 2), new_cro(3, 3)
    for cro in (a, c, d):
        check_eq(e.ccp_cro_enqueue(cro), True, "enqueue")
    check_eq([e.ccp_cro_dequeue() for _ in range(3)], [a, c, d], "FIFO order")
    check(e.ccp_cro_dequeue() is None, "dequeue after drain")


def ut_083(b: Any) -> None:
    b.start()
    e = b.ecu
    connect(b)
    for cro in (new_cro(0x1B, 1), [0x02, 2, 0, 0, 0x20, 0, 0, 0x10], new_cro(0x1B, 3)):
        e.ccp_cro_enqueue(cro)
    del b.writes[:]
    for step, remaining in enumerate((2, 1, 0), 1):
        b.background()
        check_eq(len(e.cro_queue), remaining, f"queue length after call {step}")
        check_eq(len(b.writes), step, f"DTOs written after call {step}")
    check_eq([w[0][2] for w in b.writes], [1, 2, 3], "CTR order of DTOs")
    check_eq({w[1] for w in b.writes}, {DTO_ID}, "DTO CAN ids")


def ut_084(b: Any) -> None:
    b.start()
    connect(b)
    del b.writes[:]
    reads_before = b.read_calls
    b.rx.append((new_cro(0x1B, 5), CRO_ID))
    b.background()
    check_eq(b.read_calls - reads_before, 1, "hal_can_read calls")
    check(len(b.writes) <= 2, f"hal_can_write calls: {len(b.writes)} > 2")
    check_eq(len(b.writes), 1, "DTOs for one CRO")


def fill_queue(e: Any, count: int = 16) -> None:
    for i in range(count):
        check(e.ccp_cro_enqueue(new_cro(0x1B, i)), "could not fill the queue")


def overflow_setup(b: Any, connected: bool) -> None:
    b.start()
    if connected:
        connect(b)
    fill_queue(b.ecu)
    del b.writes[:]
    b.rx.append((new_cro(0x1B, 0x42), CRO_ID))


def ut_085(b: Any) -> None:
    overflow_setup(b, True)
    check_eq(b.ecu.ccp_poll_receive(), False, "ccp_poll_receive()")
    check_eq(len(b.ecu.cro_queue), 16, "cro_queue length")
    check_eq(b.ecu.ccp_diag["queue_overflow"], 1, "queue_overflow")
    check_eq([(list(d), c) for d, c in b.writes], [([0xFF, 0x10, 0x42, 0, 0, 0, 0, 0], DTO_ID)], "BUSY DTO")


def ut_086(b: Any) -> None:
    overflow_setup(b, False)
    check_eq(b.ecu.ccp_poll_receive(), False, "ccp_poll_receive()")
    check_eq(b.ecu.ccp_diag["queue_overflow"], 1, "queue_overflow")
    check_eq(b.writes, [], "frames written")


def ut_087(b: Any) -> None:
    overflow_setup(b, True)
    b.write_default = False
    check_eq(b.ecu.ccp_poll_receive(), False, "ccp_poll_receive()")
    check_eq(b.ecu.ccp_diag["tx_dropped"], 1, "tx_dropped")
    check(b.ecu.ccp_pending_dto is None, "BUSY DTO was kept for retry")


def ut_088(b: Any) -> None:
    overflow_setup(b, True)
    b.ecu.ccp_pending_dto = [0xFF, 0, 0, 0, 0, 0, 0, 0]
    check_eq(b.ecu.ccp_poll_receive(), False, "ccp_poll_receive()")
    check_eq(b.ecu.ccp_diag["queue_overflow"], 1, "queue_overflow")
    check_eq(b.writes, [], "frames written")


def ut_089(b: Any) -> None:
    for depth, overrides in ((16, None), (1, {"CCP_CRO_QUEUE_DEPTH": 1})):
        b.start(overrides)
        for i in range(depth):
            check_eq(b.ecu.ccp_cro_enqueue(new_cro(0x1B, i)), True, f"enqueue #{i + 1} (depth {depth})")
        before = [list(c) for c in b.ecu.cro_queue]
        check_eq(b.ecu.ccp_cro_enqueue(new_cro(0x1B, 0xEE)), False, f"enqueue beyond depth {depth}")
        check_eq(list(b.ecu.cro_queue), before, "queue changed by rejected enqueue")
        check_eq(b.ecu.ccp_diag["queue_overflow"], 1, "queue_overflow")


def ut_090(b: Any) -> None:
    b.start()
    dto = [0xFF, 0, 1, 0, 0, 0, 0, 0]
    check_eq(b.ecu.ccp_send_dto(dto), True, "ccp_send_dto()")
    dto[2] = 0x77
    check_eq(len(b.writes), 1, "hal_can_write calls")
    buff, can_id = b.writes[0]
    check_eq((list(buff), can_id), ([0xFF, 0, 1, 0, 0, 0, 0, 0], DTO_ID), "written frame")
    check(buff is not dto, "the caller's list was passed to the HAL (no copy)")
    check(b.ecu.ccp_pending_dto is None, "pending DTO set")


def ut_091(b: Any) -> None:
    b.start()
    b.write_default = False
    dto = [0xFF, 0, 1, 0, 0, 0, 0, 0]
    check_eq(b.ecu.ccp_send_dto(dto), False, "ccp_send_dto()")
    check_eq(b.ecu.ccp_pending_dto, dto, "ccp_pending_dto")
    check_eq(b.ecu.ccp_pending_dto_attempts, 1, "ccp_pending_dto_attempts")


def ut_092(b: Any) -> None:
    b.start()
    connect(b)
    del b.writes[:]
    b.write_results = [False, True]
    b.rx.append((new_cro(0x1B, 4), CRO_ID))
    b.background()
    check(b.ecu.ccp_pending_dto is not None, "DTO not pending after rejected write")
    check_eq(b.ecu.ccp_pending_dto_attempts, 1, "attempts after first call")
    b.background()
    check_eq(len(b.writes), 2, "hal_can_write calls")
    check_eq(list(b.writes[0][0]), list(b.writes[1][0]), "retransmitted DTO")
    check(b.ecu.ccp_pending_dto is None, "DTO still pending after accepted retry")
    check_eq(b.ecu.ccp_pending_dto_attempts, 0, "attempts after retry")
    check_eq(b.ecu.ccp_diag["tx_dropped"], 0, "tx_dropped")


def ut_093(b: Any) -> None:
    b.start()
    connect(b)
    b.ecu.ccp_mta[0] = (0, 0x20000010)
    del b.writes[:]
    b.write_default = False
    b.rx.append(([0x03, 9, 1, 0x5A, 0, 0, 0, 0], CRO_ID))
    b.background()
    check(b.ecu.ccp_pending_dto is not None, "DTO not pending after call 1")
    b.background()
    check(b.ecu.ccp_pending_dto is not None, "DTO dropped too early (after call 2)")
    b.background()
    check_eq(len(b.writes), 3, "total write attempts")
    check(b.ecu.ccp_pending_dto is None, "DTO not dropped after 3 attempts")
    check_eq(b.ecu.ccp_pending_dto_attempts, 0, "attempts after drop")
    check_eq(b.ecu.ccp_diag["tx_dropped"], 1, "tx_dropped")
    check_eq(ram(b)[0x10], 0x5A, "DNLOAD side effect (ASM-8)")


def ut_094(b: Any) -> None:
    b.start()
    connect(b)
    del b.writes[:]
    dummy = [0xFF, 0, 0, 0, 0, 0, 0, 0]
    b.ecu.ccp_pending_dto = dummy
    b.ecu.ccp_pending_dto_attempts = 1
    b.write_default = False
    b.ecu.ccp_cro_enqueue(new_cro(0x1B, 7))
    b.background()
    check_eq(len(b.ecu.cro_queue), 1, "queued CRO was processed while a DTO was pending")
    check_eq([list(d) for d, _ in b.writes], [dummy], "frames written while pending")
    b.write_default = True
    b.background()
    check(b.ecu.ccp_pending_dto is None, "pending DTO not delivered")
    check_eq(len(b.ecu.cro_queue), 0, "queued CRO not processed after delivery")
    check_eq(list(b.writes[-1][0]), [0xFF, 0, 7, 2, 1, 0, 0, 0], "version DTO")


def ut_095(b: Any) -> None:
    b.start()
    check_eq(b.ecu.ccp_flush_pending_dto(), False, "ccp_flush_pending_dto()")
    check_eq(b.writes, [], "frames written")


def ut_096(b: Any) -> None:
    b.start()
    b.ecu.ccp_process_next_command()
    check_eq(b.writes, [], "frames written for an empty queue")
    b.ecu.ccp_cro_enqueue([0x01, 1, 0x01, 0x02, 0, 0, 0, 0])
    b.ecu.ccp_process_next_command()
    check_eq(len(b.ecu.cro_queue), 0, "CRO not consumed")
    check_eq(b.writes, [], "frames written for a mismatching CONNECT")


# --- section 12: utility functions ------------------------------------------------
def ut_098(b: Any) -> None:
    b.start()
    f = b.ecu.ccp_build_dto
    check_eq(f(0, 0x45), [0xFF, 0, 0x45, 0, 0, 0, 0, 0], "build_dto(0,0x45)")
    check_eq(f(0x32, 1, None), [0xFF, 0x32, 1, 0, 0, 0, 0, 0], "build_dto with None data")
    check_eq(f(0, 7, [1]), [0xFF, 0, 7, 1, 0, 0, 0, 0], "build_dto 1 data byte")
    check_eq(f(0, 7, [1, 2, 3, 4, 5]), [0xFF, 0, 7, 1, 2, 3, 4, 5], "build_dto 5 data bytes")
    check_eq(f(0xFF, 0xFF, [0xFF] * 5), [0xFF] * 8, "build_dto maxima")


def ut_099(b: Any) -> None:
    b.start()
    f = b.ecu.ccp_build_dto
    bad = {"6 data bytes": (0, 0, [0] * 6), "err 256": (256, 0, None), "err -1": (-1, 0, None),
           "ctr 256": (0, 256, None), "ctr -1": (0, -1, None), "data 256": (0, 0, [256]),
           "data -1": (0, 0, [-1])}
    for name, args in bad.items():
        try:
            f(*args)
        except ValueError:
            continue
        raise AssertionError(f"ccp_build_dto with {name} did not raise ValueError")


def ut_100(b: Any) -> None:
    b.start()
    e = b.ecu
    e.CCP_BYTE_ORDER = "big"
    check_eq(e.ccp_encode_address(2, 0x34002000), [2, 0x34, 0, 0x20, 0], "encode big")
    check_eq(e.ccp_encode_address(0, 0), [0] * 5, "encode 0")
    check_eq(e.ccp_encode_address(255, 0xFFFFFFFF), [255] * 5, "encode max")
    check_eq(e.ccp_decode_address([0x34, 0, 0x20, 0]), 0x34002000, "decode big")
    e.CCP_BYTE_ORDER = "little"
    check_eq(e.ccp_encode_address(2, 0x34002000), [2, 0, 0x20, 0, 0x34], "encode little")
    check_eq(e.ccp_decode_address([0, 0x20, 0, 0x34]), 0x34002000, "decode little")
    for order in ("big", "little"):
        e.CCP_BYTE_ORDER = order
        for addr in (0, 0x12345678, 0xFFFFFFFF):
            check_eq(e.ccp_decode_address(e.ccp_encode_address(0, addr)[1:]), addr, f"round trip {order}")


def ut_101(b: Any) -> None:
    b.start()
    e = b.ecu
    names = {id(r): n for r, n in zip(e.ccp_mem_map, ("RAM", "ROM", "CLASSIFIED"))}

    def region(ext: int, addr: int) -> Optional[str]:
        r = e.ccp_find_region(ext, addr)
        return None if r is None else names[id(r)]

    expected_regions = [((0, 0x20000000), "RAM"), ((0, 0x20000FFF), "RAM"), ((0, 0x20001000), None),
                        ((0, 0x1FFFFFFF), None), ((1, 0x20000000), None), ((0, 0x08000000), "ROM"),
                        ((0, 0x300000FF), "CLASSIFIED")]
    for args, name in expected_regions:
        check_eq(region(*args), name, f"ccp_find_region{args}")
    # (ext, addr, size, expected for read, expected for write)
    checks = [(0, 0x20000000, 5, 0x00, 0x00), (0, 0x20000FFC, 5, 0x32, 0x32), (0, 0x20000FFB, 5, 0x00, 0x00),
              (0, 0x08000000, 1, 0x00, 0x33), (0, 0x08000FFF, 2, 0x32, 0x32), (0, 0x30000000, 1, 0x33, 0x33),
              (0, 0x300000FF, 2, 0x32, 0x32), (0, 0x50000000, 1, 0x32, 0x32), (1, 0x20000000, 1, 0x32, 0x32)]
    for ext, addr, size, want_read, want_write in checks:
        check_eq(e.ccp_mem_check(ext, addr, size, False), want_read, f"mem_check read {ext},{addr:#x},{size}")
        check_eq(e.ccp_mem_check(ext, addr, size, True), want_write, f"mem_check write {ext},{addr:#x},{size}")
    e.ccp_mem_write(0, 0x20000010, [1, 2, 3])
    check_eq(list(e.ccp_mem_read(0, 0x2000000F, 5)), [0, 1, 2, 3, 0], "read-back")
    check_eq(sum(ram(b)), 6, "bytes outside the written range changed")


CASES: Dict[str, Callable[[Any], None]] = {
    "CCP_UT_001": ut_001, "CCP_UT_002": ut_002, "CCP_UT_003": ut_003, "CCP_UT_004": ut_004,
    "CCP_UT_005": ut_005, "CCP_UT_043": ut_043, "CCP_UT_044": ut_044, "CCP_UT_054": ut_054,
    "CCP_UT_055": ut_055, "CCP_UT_075": ut_075, "CCP_UT_076": ut_076, "CCP_UT_079": ut_079,
    "CCP_UT_080": ut_080, "CCP_UT_081": ut_081, "CCP_UT_082": ut_082, "CCP_UT_083": ut_083,
    "CCP_UT_084": ut_084, "CCP_UT_085": ut_085, "CCP_UT_086": ut_086, "CCP_UT_087": ut_087,
    "CCP_UT_088": ut_088, "CCP_UT_089": ut_089, "CCP_UT_090": ut_090, "CCP_UT_091": ut_091,
    "CCP_UT_092": ut_092, "CCP_UT_093": ut_093, "CCP_UT_094": ut_094, "CCP_UT_095": ut_095,
    "CCP_UT_096": ut_096, "CCP_UT_098": ut_098, "CCP_UT_099": ut_099, "CCP_UT_100": ut_100,
    "CCP_UT_101": ut_101,
}
