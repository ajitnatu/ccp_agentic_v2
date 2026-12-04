"""Host-test implementation of the platform CAN HAL (SW_SDD §2.3, SW_SDD_46).

The signatures and semantics of ``hal_can_read`` / ``hal_can_write`` are those fixed
by the approved SDD. Frames are carried over ``ccp_ipc`` so that the ECU and the
tester simulator run as separate processes. A production ECU replaces this whole
module with its real CAN driver; ``ccp_ecu`` depends only on the two functions.

Call ``configure()`` once per process before the first HAL call.
"""

from typing import List, Optional, Tuple

import ccp_ipc

_link: Optional[ccp_ipc.FrameLink] = None


def configure(
    role: str,
    host: str = ccp_ipc.DEFAULT_HOST,
    port: int = ccp_ipc.DEFAULT_PORT,
    connect_timeout: float = 5.0,
) -> None:
    """Open the simulated bus. role is "ecu" (listens) or "tester" (connects)."""
    global _link
    close()
    link = ccp_ipc.FrameLink(role, host, port)
    link.open(connect_timeout)
    _link = link


def close() -> None:
    """Close the simulated bus (host-test helper, not part of the HAL contract)."""
    global _link
    if _link is not None:
        _link.close()
        _link = None


def hal_can_read() -> Tuple[List[int], int]:
    """Read the next available CAN frame from the (simulated) CAN driver.

    Returns:
        (buff, can_id). ``buff`` is empty if no frame is pending, in which case
        ``can_id`` is unspecified (0 is returned). Non-blocking; consumes at most one frame.
    """
    if _link is None:
        return [], 0
    frame = _link.recv()
    if frame is None:
        return [], 0
    can_id, data = frame
    return data, can_id


def hal_can_write(buff: List[int], can_id: int) -> bool:
    """Pass a CAN frame to the (simulated) CAN driver.

    Returns:
        True if accepted for transmission; False if rejected (no peer connected,
        link congested, or invalid frame). Non-blocking; ``buff`` is not modified.
    """
    if _link is None:
        return False
    return _link.send(can_id, list(buff))
