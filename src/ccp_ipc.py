"""IPC layer between the host-side CCP tester and the ECU process (SDD SW_SDD_30).

Rationale for the mechanism: localhost UDP datagrams. One datagram carries one
CAN frame, so message boundaries are preserved like on a CAN bus; the standard
library is sufficient; sockets are non-blocking and behave the same on Windows
and Linux; tester and ECU can run as independent processes.

Datagram schema: bytes 0..1 = CAN ID (big-endian, 0..0x7FF), bytes 2..9 = 0..8
data bytes. Datagrams that violate this are dropped.

An in-memory endpoint pair is also provided for single-process tests.
"""
import select
import socket
import struct
import time
from collections import deque
from typing import Deque, List, Optional, Tuple

LOOPBACK = "127.0.0.1"
DEFAULT_ECU_PORT = 45010
DEFAULT_TESTER_PORT = 45011

Frame = Tuple[int, List[int]]


def _valid(can_id: int, data: List[int]) -> bool:
    return (
        isinstance(can_id, int) and 0 <= can_id <= 0x7FF
        and len(data) <= 8
        and all(isinstance(b, int) and 0 <= b <= 255 for b in data)
    )


def encode_frame(can_id: int, data: List[int]) -> bytes:
    """Encode a CAN frame as a datagram; raises ValueError for an invalid frame."""
    if not _valid(can_id, data):
        raise ValueError("invalid CAN frame")
    return struct.pack("!H", can_id) + bytes(data)


def decode_frame(datagram: bytes) -> Optional[Frame]:
    """Decode a datagram; returns (can_id, data) or None if it is malformed."""
    if len(datagram) < 2 or len(datagram) > 10:
        return None
    can_id = struct.unpack("!H", datagram[:2])[0]
    if can_id > 0x7FF:
        return None
    return can_id, list(datagram[2:])


class UdpEndpoint:
    """One side of the UDP link: binds local_port, sends to peer_port on loopback."""

    def __init__(self, local_port: int, peer_port: int) -> None:
        self._peer = (LOOPBACK, peer_port)
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        if hasattr(socket, "SIO_UDP_CONNRESET"):
            # Windows reports ICMP "port unreachable" as a recv error; disable that.
            self._sock.ioctl(socket.SIO_UDP_CONNRESET, False)
        self._sock.bind((LOOPBACK, local_port))
        self._sock.setblocking(False)

    def send(self, can_id: int, data: List[int]) -> bool:
        """Send one frame; False if the frame is invalid or the socket fails."""
        try:
            self._sock.sendto(encode_frame(can_id, data), self._peer)
            return True
        except (ValueError, OSError):
            return False

    def recv(self, timeout: float = 0.0) -> Optional[Frame]:
        """Return the next frame or None if none arrives within timeout seconds."""
        deadline = time.monotonic() + timeout
        while True:
            remaining = max(0.0, deadline - time.monotonic())
            try:
                ready, _, _ = select.select([self._sock], [], [], remaining)
                if ready:
                    frame = decode_frame(self._sock.recvfrom(64)[0])
                    if frame is not None:
                        return frame
            except (BlockingIOError, ConnectionResetError, OSError):
                pass
            if time.monotonic() >= deadline:
                return None

    def close(self) -> None:
        self._sock.close()


class InProcessEndpoint:
    """In-memory endpoint with the same interface as UdpEndpoint."""

    def __init__(self, rx: Deque[Frame], tx: Deque[Frame]) -> None:
        self._rx = rx
        self._tx = tx

    def send(self, can_id: int, data: List[int]) -> bool:
        if not _valid(can_id, data):
            return False
        self._tx.append((can_id, list(data)))
        return True

    def recv(self, timeout: float = 0.0) -> Optional[Frame]:
        return self._rx.popleft() if self._rx else None

    def close(self) -> None:
        pass


def make_inprocess_pair() -> Tuple[InProcessEndpoint, InProcessEndpoint]:
    """Return (ecu_side, tester_side) endpoints connected to each other."""
    to_ecu: Deque[Frame] = deque()
    to_tester: Deque[Frame] = deque()
    return InProcessEndpoint(to_ecu, to_tester), InProcessEndpoint(to_tester, to_ecu)
