"""Host-test IPC between the simulated CCP tester and the CCP ECU process.

Rationale for the chosen mechanism (the project guidelines leave it open):
    A TCP connection on the loopback interface is used because it
      * works identically on Windows and Linux with the standard library only,
      * connects two independent Python processes without shared files,
      * is reliable and ordered, like a lossless CAN bus segment would appear
        to the CCP layer (CCP itself handles timeouts/retries on top),
      * allows non-blocking operation, which the polled ECU background loop
        (SW_SDD_20, SW_SDD_45) requires.

Roles:
    "ecu"    - listens; accepts one tester connection (re-accepts after it closes).
    "tester" - connects to the listening ECU process.

Wire format (one CAN frame per message, 11 bytes, network byte order):
    can_id : uint16   11-bit CAN identifier (0..0x7FF)
    dlc    : uint8    number of valid data bytes (0..8)
    data   : 8 bytes  frame data, padded with 0x00 beyond dlc

This module is host-simulation only and is not part of the production ECU.
"""

import socket
import struct
import time
from typing import List, Optional, Tuple

DEFAULT_HOST: str = "127.0.0.1"
DEFAULT_PORT: int = 52110

_FRAME_STRUCT = struct.Struct(">HB8s")
FRAME_SIZE: int = _FRAME_STRUCT.size
MAX_CAN_ID: int = 0x7FF
MAX_DLC: int = 8


def encode_frame(can_id: int, data: List[int]) -> bytes:
    """Serialize one CAN frame; raises ValueError for invalid id/length/bytes."""
    if not 0 <= can_id <= MAX_CAN_ID:
        raise ValueError(f"CAN id out of range: {can_id}")
    if len(data) > MAX_DLC:
        raise ValueError(f"CAN data too long: {len(data)}")
    payload = bytes(data)  # raises ValueError for bytes outside 0..255
    return _FRAME_STRUCT.pack(can_id, len(payload), payload.ljust(MAX_DLC, b"\x00"))


def decode_frame(raw: bytes) -> Optional[Tuple[int, List[int]]]:
    """Deserialize one frame; returns None if the frame header is invalid."""
    can_id, dlc, payload = _FRAME_STRUCT.unpack(raw)
    if can_id > MAX_CAN_ID or dlc > MAX_DLC:
        return None
    return can_id, list(payload[:dlc])


class FrameLink:
    """Non-blocking, frame-oriented link between the tester and the ECU."""

    def __init__(self, role: str, host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> None:
        if role not in ("ecu", "tester"):
            raise ValueError("role must be 'ecu' or 'tester'")
        self.role = role
        self.host = host
        self.port = port
        self._listener: Optional[socket.socket] = None
        self._conn: Optional[socket.socket] = None
        self._rx_buffer = bytearray()

    @property
    def connected(self) -> bool:
        return self._conn is not None

    def open(self, connect_timeout: float = 5.0) -> None:
        """Start listening (ECU) or connect to the ECU (tester).

        Raises:
            ConnectionError: tester could not reach the ECU within connect_timeout.
            OSError: ECU could not bind its port.
        """
        if self.role == "ecu":
            listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind((self.host, self.port))
            listener.listen(1)
            listener.setblocking(False)
            self._listener = listener
            return

        deadline = time.monotonic() + connect_timeout
        last_error: Optional[OSError] = None
        while time.monotonic() < deadline:
            try:
                conn = socket.create_connection((self.host, self.port), timeout=1.0)
            except OSError as exc:
                last_error = exc
                time.sleep(0.1)
                continue
            self._attach(conn)
            return
        raise ConnectionError(
            f"cannot connect to ECU at {self.host}:{self.port} ({last_error}); is the ECU running?"
        )

    def close(self) -> None:
        self._drop_connection()
        if self._listener is not None:
            self._listener.close()
            self._listener = None

    def send(self, can_id: int, data: List[int]) -> bool:
        """Send one frame. Returns False if no peer is connected or the link is congested."""
        try:
            raw = encode_frame(can_id, data)
        except (ValueError, TypeError):
            return False
        self._try_accept()
        if self._conn is None:
            return False
        try:
            sent = self._conn.send(raw)
            if sent < len(raw):
                # A partial frame is already on the wire; finish it to keep framing intact.
                self._conn.settimeout(1.0)
                self._conn.sendall(raw[sent:])
                self._conn.setblocking(False)
            return True
        except BlockingIOError:
            return False
        except OSError:
            self._drop_connection()
            return False

    def recv(self) -> Optional[Tuple[int, List[int]]]:
        """Return the next pending frame as (can_id, data), or None if none is available."""
        self._try_accept()
        if self._conn is not None:
            try:
                chunk = self._conn.recv(4096)
                if chunk:
                    self._rx_buffer.extend(chunk)
                else:
                    self._drop_connection()
            except BlockingIOError:
                pass
            except OSError:
                self._drop_connection()
        while len(self._rx_buffer) >= FRAME_SIZE:
            raw = bytes(self._rx_buffer[:FRAME_SIZE])
            del self._rx_buffer[:FRAME_SIZE]
            frame = decode_frame(raw)
            if frame is not None:
                return frame
        return None

    def _try_accept(self) -> None:
        if self._listener is None or self._conn is not None:
            return
        try:
            conn, _ = self._listener.accept()
        except (BlockingIOError, InterruptedError):
            return
        except OSError:
            return
        self._attach(conn)

    def _attach(self, conn: socket.socket) -> None:
        conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        conn.setblocking(False)
        self._conn = conn
        self._rx_buffer.clear()

    def _drop_connection(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            except OSError:
                pass
            self._conn = None
        self._rx_buffer.clear()
