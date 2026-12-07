"""CCP tester (master) simulator for host testing (SDD SW_SDD_32, 33).

Implements only the commands supported by the ECU design: CONNECT,
GET_CCP_VERSION, SET_MTA, DNLOAD, DNLOAD_6, UPLOAD, SHORT_UP and DISCONNECT. Command encodings are
read from a JSON file (see src/cmds.json and src/readme.md).

Usage:
    python src/ccp_tester.py src/cmds.json [--ecu-port N] [--tester-port N]
                             [--script "NAME k=v ...; NAME ..."]
Without --script a minimal shell is started (type "help").
"""
import argparse
import json
import shlex
import sys
import time
from typing import Callable, Dict, List, Optional, Tuple

import ccp_ipc

ERROR_NAMES = {
    0x00: "ACK", 0x01: "DAQ_OVERLOAD", 0x10: "CMD_PROCESSOR_BUSY", 0x11: "DAQ_PROCESSOR_BUSY",
    0x12: "INTERNAL_TIMEOUT", 0x18: "KEY_REQUEST", 0x19: "SESSION_STATUS_REQUEST",
    0x20: "COLD_START_REQUEST", 0x21: "CAL_DATA_INIT_REQUEST", 0x22: "DAQ_LIST_INIT_REQUEST",
    0x23: "CODE_UPDATE_REQUEST", 0x30: "UNKNOWN_COMMAND", 0x31: "COMMAND_SYNTAX",
    0x32: "PARAMETER_OUT_OF_RANGE", 0x33: "ACCESS_DENIED", 0x34: "OVERLOAD",
    0x35: "ACCESS_LOCKED", 0x36: "RESOURCE_NOT_AVAILABLE",
}


def _to_int(value) -> int:
    return value if isinstance(value, int) else int(str(value), 0)


def load_commands(path: str) -> dict:
    """Load and normalize the JSON command definition (SW_SDD_33).

    Returns a dict with int `cro_can_id`, `dto_can_id`, `commands` (NAME -> {code,
    params:[{name, offset, size, endian, default}]}) and `sequences`.
    Raises ValueError for an inconsistent definition.
    """
    with open(path, encoding="utf-8") as handle:
        raw = json.load(handle)
    commands = {}
    for name, definition in raw["commands"].items():
        params = []
        for param in definition.get("params", []):
            item = {
                "name": param["name"],
                "offset": _to_int(param["offset"]),
                "size": _to_int(param.get("size", 1)),
                "endian": param.get("endian", "big"),
                "default": _to_int(param.get("default", 0)),
            }
            if item["endian"] not in ("little", "big"):
                raise ValueError("%s.%s: bad endian" % (name, item["name"]))
            if item["offset"] < 2 or item["offset"] + item["size"] > 8:
                raise ValueError("%s.%s: bytes outside CRO parameter area" % (name, item["name"]))
            params.append(item)
        commands[name.upper()] = {"code": _to_int(definition["code"]), "params": params}
    return {
        "cro_can_id": _to_int(raw.get("cro_can_id", 0x210)),
        "dto_can_id": _to_int(raw.get("dto_can_id", 0x211)),
        "commands": commands,
        "sequences": raw.get("sequences", {}),
    }


class CcpTester:
    """Tester endpoint: builds CROs, sends them and receives DTOs."""

    def __init__(self, endpoint, commands: dict, pump: Optional[Callable[[], None]] = None) -> None:
        self.endpoint = endpoint
        self.commands = commands
        self.pump = pump
        self._ctr = 0

    def find_command(self, key: str) -> Tuple[str, dict]:
        """Select a command by name (case-insensitive) or by command code."""
        name = str(key).upper()
        if name in self.commands["commands"]:
            return name, self.commands["commands"][name]
        try:
            code = _to_int(key)
        except ValueError:
            code = None
        for cname, definition in self.commands["commands"].items():
            if definition["code"] == code:
                return cname, definition
        raise ValueError("unknown command %r" % (key,))

    def encode_command(self, name: str, params: Optional[dict] = None, ctr: Optional[int] = None) -> List[int]:
        """Build the 8-byte CRO for a command; CTR auto-increments (mod 256) if omitted."""
        cname, definition = self.find_command(name)
        params = dict(params or {})
        known = {p["name"] for p in definition["params"]}
        unknown = set(params) - known
        if unknown:
            raise ValueError("%s: unknown parameter(s) %s" % (cname, sorted(unknown)))
        if ctr is None:
            self._ctr = (self._ctr + 1) & 0xFF
            ctr = self._ctr
        cro = [0] * 8
        cro[0] = definition["code"]
        cro[1] = ctr & 0xFF
        for param in definition["params"]:
            value = _to_int(params.get(param["name"], param["default"]))
            if not 0 <= value < (1 << (8 * param["size"])):
                raise ValueError("%s.%s: value %d out of range" % (cname, param["name"], value))
            data = value.to_bytes(param["size"], param["endian"])
            cro[param["offset"]:param["offset"] + param["size"]] = list(data)
        return cro

    def send_frame(self, data: List[int], can_id: Optional[int] = None) -> bool:
        """Send a raw frame (default CAN ID: the CRO ID)."""
        return self.endpoint.send(self.commands["cro_can_id"] if can_id is None else can_id, list(data))

    def receive_dto(self, timeout: float = 0.3) -> Optional[Tuple[int, List[int]]]:
        """Wait up to timeout seconds for a frame; the ECU pump (if any) is run while waiting."""
        end = time.monotonic() + timeout
        while True:
            if self.pump is not None:
                self.pump()
                frame = self.endpoint.recv(0.0)
            else:
                frame = self.endpoint.recv(max(0.0, min(0.01, end - time.monotonic())))
            if frame is not None:
                return frame
            if time.monotonic() >= end:
                return None
            if self.pump is not None:
                time.sleep(0.0005)

    def execute(self, name: str, params: Optional[dict] = None, timeout: float = 0.3):
        """Encode, send and wait for the response; returns (cro, frame_or_None)."""
        cro = self.encode_command(name, params)
        if not self.send_frame(cro):
            raise RuntimeError("could not send CRO")
        return cro, self.receive_dto(timeout)

    @staticmethod
    def decode_dto(frame: Optional[Tuple[int, List[int]]]) -> str:
        """Human-readable description of a received frame."""
        if frame is None:
            return "no response (timeout)"
        can_id, data = frame
        hexdata = " ".join("%02X" % b for b in data)
        if len(data) == 8 and data[0] == 0xFF:
            err = data[1]
            return "CAN 0x%03X: %s | CRM %s (0x%02X) CTR=0x%02X data=%s" % (
                can_id, hexdata, ERROR_NAMES.get(err, "UNKNOWN"), err, data[2],
                " ".join("%02X" % b for b in data[3:]))
        return "CAN 0x%03X: %s | unexpected DTO" % (can_id, hexdata)


def parse_command_line(text: str) -> Tuple[str, Dict[str, int]]:
    """Split 'NAME k=v k=v' into the command name and an int parameter dict."""
    tokens = shlex.split(text)
    params = {}
    for token in tokens[1:]:
        if "=" not in token:
            raise ValueError("parameter %r must be key=value" % token)
        key, value = token.split("=", 1)
        params[key] = _to_int(value)
    return tokens[0], params


def run_line(tester: CcpTester, text: str, out=print) -> None:
    """Execute one 'NAME k=v ...' line and print CRO and response."""
    name, params = parse_command_line(text)
    cro, frame = tester.execute(name, params)
    out("TX CAN 0x%03X: %s" % (tester.commands["cro_can_id"], " ".join("%02X" % b for b in cro)))
    out("RX " + tester.decode_dto(frame))


def shell(tester: CcpTester) -> None:
    """Minimal interactive shell."""
    print('CCP tester shell. Commands: help, list, send NAME [k=v ...], seq NAME, quit')
    while True:
        try:
            line = input("ccp> ").strip()
        except EOFError:
            return
        if not line:
            continue
        verb, _, rest = line.partition(" ")
        try:
            if verb in ("quit", "exit"):
                return
            if verb == "help":
                print("list | send NAME|CODE [k=v ...] | seq NAME | quit  (values via int(x, 0), e.g. address=0x1000)")
            elif verb == "list":
                for cname, definition in tester.commands["commands"].items():
                    names = ", ".join(p["name"] for p in definition["params"])
                    print("  %-16s 0x%02X  params: %s" % (cname, definition["code"], names or "-"))
                print("  sequences: " + ", ".join(tester.commands["sequences"]))
            elif verb == "send":
                run_line(tester, rest)
            elif verb == "seq":
                for item in tester.commands["sequences"][rest.strip()]:
                    print("> " + item)
                    run_line(tester, item)
            else:
                print("unknown shell command; type help")
        except (ValueError, KeyError, RuntimeError) as exc:
            print("error: %s" % exc)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="CCP tester (master) simulator")
    parser.add_argument("cmds", help="JSON command definition, e.g. src/cmds.json")
    parser.add_argument("--ecu-port", type=int, default=ccp_ipc.DEFAULT_ECU_PORT)
    parser.add_argument("--tester-port", type=int, default=ccp_ipc.DEFAULT_TESTER_PORT)
    parser.add_argument("--script", help='non-interactive: "NAME k=v ...; NAME ..."')
    args = parser.parse_args(argv)
    commands = load_commands(args.cmds)
    endpoint = ccp_ipc.UdpEndpoint(args.tester_port, args.ecu_port)
    tester = CcpTester(endpoint, commands)
    try:
        if args.script:
            for part in args.script.split(";"):
                if part.strip():
                    run_line(tester, part)
        else:
            shell(tester)
    except (ValueError, RuntimeError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 1
    finally:
        endpoint.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
