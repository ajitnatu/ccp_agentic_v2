"""Host-test implementation of the CAN HAL (SDD SW_SDD_7, 8, 31).

This module simulates the platform CAN driver on a PC by forwarding frames
through a ccp_ipc endpoint. On the target it is replaced by the real driver.
"""
from typing import List, Optional, Tuple

import ccp_ipc

_endpoint = None


def configure(endpoint) -> None:
    """Select the ccp_ipc endpoint used by the HAL (host test only)."""
    global _endpoint
    _endpoint = endpoint


def _get_endpoint():
    global _endpoint
    if _endpoint is None:
        _endpoint = ccp_ipc.UdpEndpoint(ccp_ipc.DEFAULT_ECU_PORT, ccp_ipc.DEFAULT_TESTER_PORT)
    return _endpoint


def hal_can_read() -> Tuple[List[int], int]:
    """Read the next available CAN frame from the low-level CAN driver.

    Parameters:
        None.

    Returns:
        Tuple[List[int], int]: (buff, can_id)

        buff (List[int]): At most 8 integers in the range 0..255.
            The list is empty if no CAN frame is pending; otherwise it
            contains only the received frame's data bytes.
        can_id (int): 11-bit CAN identifier in 0x000..0x7FF (0 if no frame).

    Notes:
        - Non-blocking; each call consumes at most one frame.
        - Intended to be called repeatedly from the main background loop.
    """
    frame: Optional[Tuple[int, List[int]]] = _get_endpoint().recv(0.0)
    if frame is None:
        return [], 0
    can_id, data = frame
    return list(data), can_id


def hal_can_write(buff: List[int], can_id: int) -> bool:
    """Pass a CAN frame to the low-level CAN driver for transmission.

    Parameters:
        buff (List[int]): At most 8 integer bytes (0..255); not modified.
        can_id (int): 11-bit CAN identifier (0x000..0x7FF).

    Returns:
        bool: True if accepted for transmission; False if rejected
        (invalid frame or transmit failure). On False, no frame was queued.

    Notes:
        - Non-blocking.
        - True indicates driver acceptance, not completed bus delivery.
    """
    if len(buff) > 8 or any(not isinstance(b, int) or not 0 <= b <= 255 for b in buff):
        return False
    if not isinstance(can_id, int) or not 0 <= can_id <= 0x7FF:
        return False
    return _get_endpoint().send(can_id, list(buff))
