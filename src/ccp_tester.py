"""CCP master (tester) simulator for host testing of ``ccp_ecu``.

Implements only the six commands of the approved SDD: CONNECT, GET_CCP_VERSION,
SET_MTA, DNLOAD, UPLOAD, DISCONNECT. Commands and parameters come from a JSON file
(see ``cmds.json`` and ``readme.md`` for the structure). The tester connects to a
running ECU process through ``can_hal``/``ccp_ipc`` and offers a minimal shell:

    list                          list the commands defined in the JSON file
    send <name|id> [key=value...] send one command (the "send" keyword is optional)
    run                           send all commands in file order
    help | quit

Examples:  ``send SET_MTA address=0x20000010``   ``4``   ``DNLOAD data=1,2,3``
"""

import argparse
import json
import shlex
import sys
import time
from typing import Any, Callable, Dict, List, Optional

import can_hal
import ccp_ipc

RETURN_CODE_NAMES: Dict[int, str] = {
    0x00: "ACK",
    0x10: "CMD_PROC_BUSY",
    0x30: "UNKNOWN_COMMAND",
    0x32: "OUT_OF_RANGE",
    0x33: "ACCESS_DENIED",
}

DEFAULT_CONFIG: Dict[str, Any] = {
    "cro_can_id": "0x0210",
    "dto_can_id": "0x0211",
    "byte_order": "big",
    "response_timeout_s": 0.5,
}


class TesterError(Exception):
    """Invalid command definition, parameter, or configuration."""


def to_int(value: Any) -> int:
    """Convert an int or a string such as "0x10" / "16" to int."""
    if isinstance(value, bool):
        raise TesterError(f"not a number: {value!r}")
    if isinstance(value, int):
        return value
    try:
        return int(str(value).strip(), 0)
    except ValueError:
        raise TesterError(f"not a number: {value!r}") from None


def to_byte_list(value: Any) -> List[int]:
    """Convert a JSON list or a "1,2,3" / "0x10 0x11" string to a list of ints."""
    if isinstance(value, str):
        value = [t for t in value.replace(",", " ").split() if t]
    if not isinstance(value, list):
        raise TesterError(f"expected a list of bytes: {value!r}")
    return [to_int(v) for v in value]


def check_byte(name: str, value: int) -> int:
    if not 0 <= value <= 255:
        raise TesterError(f"{name} out of range 0..255: {value}")
    return value


class CcpTester:
    """Builds CROs, exchanges them with the ECU over the HAL and decodes the replies."""

    def __init__(self, definition: Dict[str, Any]) -> None:
        config = dict(DEFAULT_CONFIG)
        config.update(definition.get("config", {}))
        self.cro_id = to_int(config["cro_can_id"])
        self.dto_id = to_int(config["dto_can_id"])
        self.byte_order = str(config["byte_order"])
        if self.byte_order not in ("big", "little"):
            raise TesterError("config.byte_order must be 'big' or 'little'")
        self.timeout = float(config["response_timeout_s"])
        self.ctr = 0
        self.entries: List[Dict[str, Any]] = definition.get("commands", [])
        if not self.entries:
            raise TesterError("JSON file defines no commands")
        self._validate_entries()
        self._encoders: Dict[str, Callable[[int, Dict[str, Any]], List[int]]] = {
            "CONNECT": self._enc_connect,
            "GET_CCP_VERSION": self._enc_get_ccp_version,
            "SET_MTA": self._enc_set_mta,
            "DNLOAD": self._enc_dnload,
            "UPLOAD": self._enc_upload,
            "DISCONNECT": self._enc_disconnect,
        }

    # --- command definitions -------------------------------------------------
    def _validate_entries(self) -> None:
        names, ids = set(), set()
        for entry in self.entries:
            if "name" not in entry or "id" not in entry:
                raise TesterError(f"command entry needs 'name' and 'id': {entry}")
            name, ident = str(entry["name"]).upper(), to_int(entry["id"])
            if name in names or ident in ids:
                raise TesterError(f"duplicate command name or id: {entry['name']} / {ident}")
            names.add(name)
            ids.add(ident)

    def find(self, selector: str) -> Dict[str, Any]:
        """Select a command entry by name (case-insensitive), numeric id, or CCP command name."""
        for entry in self.entries:
            if str(entry["name"]).upper() == selector.upper():
                return entry
        for entry in self.entries:
            if self.command_of(entry) == selector.upper():
                return entry
        try:
            ident = to_int(selector)
        except TesterError:
            raise TesterError(f"unknown command '{selector}' (try 'list')") from None
        for entry in self.entries:
            if to_int(entry["id"]) == ident:
                return entry
        raise TesterError(f"unknown command id {ident} (try 'list')")

    @staticmethod
    def command_of(entry: Dict[str, Any]) -> str:
        return str(entry.get("command", entry["name"])).upper()

    def list_commands(self) -> str:
        lines = [f"{'id':>3}  {'name':<24} {'command':<16} parameters / description"]
        for entry in self.entries:
            params = json.dumps(entry.get("params", {}))
            lines.append(
                f"{to_int(entry['id']):>3}  {entry['name']:<24} {self.command_of(entry):<16} "
                f"{params}  {entry.get('description', '')}"
            )
        return "\n".join(lines)

    # --- CRO encoders (SDD §7) ------------------------------------------------
    def _address(self, params: Dict[str, Any]) -> List[int]:
        addr = to_int(params["address"])
        if not 0 <= addr <= 0xFFFFFFFF:
            raise TesterError(f"address out of range: {addr:#x}")
        return list(addr.to_bytes(4, self.byte_order))

    @staticmethod
    def _station(params: Dict[str, Any]) -> List[int]:
        station = to_int(params["station_address"])
        if not 0 <= station <= 0xFFFF:
            raise TesterError(f"station_address out of range: {station:#x}")
        return [station & 0xFF, station >> 8]  # little-endian (CCP §12.1)

    def _enc_connect(self, ctr: int, p: Dict[str, Any]) -> List[int]:
        return [0x01, ctr, *self._station(p), 0, 0, 0, 0]

    def _enc_get_ccp_version(self, ctr: int, p: Dict[str, Any]) -> List[int]:
        return [0x1B, ctr, check_byte("main", to_int(p.get("main", 2))),
                check_byte("release", to_int(p.get("release", 1))), 0, 0, 0, 0]

    def _enc_set_mta(self, ctr: int, p: Dict[str, Any]) -> List[int]:
        return [0x02, ctr, check_byte("mta", to_int(p.get("mta", 0))),
                check_byte("extension", to_int(p.get("extension", 0))), *self._address(p)]

    def _enc_dnload(self, ctr: int, p: Dict[str, Any]) -> List[int]:
        data = to_byte_list(p.get("data", []))
        size = to_int(p["size"]) if "size" in p else len(data)  # explicit size allows negative tests
        block = [check_byte("data", d) for d in data[:5]]
        return [0x03, ctr, check_byte("size", size), *block, *([0] * (5 - len(block)))]

    def _enc_upload(self, ctr: int, p: Dict[str, Any]) -> List[int]:
        return [0x04, ctr, check_byte("size", to_int(p["size"])), 0, 0, 0, 0, 0]

    def _enc_disconnect(self, ctr: int, p: Dict[str, Any]) -> List[int]:
        mode = p.get("mode", "temporary")
        mode = {"temporary": 0, "end": 1}.get(str(mode).lower(), mode)
        return [0x07, ctr, check_byte("mode", to_int(mode)), 0, *self._station(p), 0, 0]

    def build_cro(self, entry: Dict[str, Any], overrides: Dict[str, Any]) -> List[int]:
        command = self.command_of(entry)
        encoder = self._encoders.get(command)
        if encoder is None:
            raise TesterError(f"unsupported CCP command '{command}' (supported: {', '.join(self._encoders)})")
        params = dict(entry.get("params", {}))
        params.update(overrides)
        ctr = check_byte("ctr", to_int(params.pop("ctr"))) if "ctr" in params else self.ctr
        try:
            cro = encoder(ctr, params)
        except KeyError as exc:
            raise TesterError(f"{command}: missing parameter {exc}") from None
        self.ctr = (ctr + 1) & 0xFF
        return cro

    # --- bus exchange ---------------------------------------------------------
    def exchange(self, cro: List[int]) -> Optional[List[int]]:
        """Send a CRO and wait for the DTO; returns None on timeout."""
        while can_hal.hal_can_read()[0]:  # discard stale frames
            pass
        if not can_hal.hal_can_write(cro, self.cro_id):
            raise TesterError("hal_can_write rejected the CRO (ECU not connected?)")
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            buff, can_id = can_hal.hal_can_read()
            if buff and can_id == self.dto_id:
                return buff
            time.sleep(0.001)
        return None

    @staticmethod
    def hex_bytes(data: List[int]) -> str:
        return " ".join(f"{b:02X}" for b in data)

    def decode(self, cro: List[int], dto: Optional[List[int]]) -> str:
        if dto is None:
            return "  <- no response (timeout)"
        if len(dto) != 8 or dto[0] != 0xFF:
            return f"  <- unexpected frame: {self.hex_bytes(dto)}"
        err = dto[1]
        name = RETURN_CODE_NAMES.get(err, "?")
        text = f"  <- DTO {self.hex_bytes(dto)}  [CRM err=0x{err:02X} {name}, ctr=0x{dto[2]:02X}"
        if dto[2] != cro[1]:
            text += f", CTR MISMATCH (expected 0x{cro[1]:02X})"
        return text + f", data={self.hex_bytes(dto[3:])}]"

    def run_command(self, selector: str, overrides: Optional[Dict[str, Any]] = None) -> str:
        entry = self.find(selector)
        cro = self.build_cro(entry, overrides or {})
        header = f"{entry['name']} ({self.command_of(entry)})  -> CRO {self.hex_bytes(cro)}"
        return header + "\n" + self.decode(cro, self.exchange(cro))


def parse_overrides(tokens: List[str]) -> Dict[str, Any]:
    overrides: Dict[str, Any] = {}
    for token in tokens:
        key, sep, value = token.partition("=")
        if not sep or not key:
            raise TesterError(f"parameter must be key=value: {token!r}")
        overrides[key] = value
    return overrides


def run_all(tester: CcpTester) -> None:
    for entry in tester.entries:
        print(tester.run_command(str(entry["name"])))


def shell(tester: CcpTester) -> None:
    print("CCP tester shell. Type 'help' for commands.")
    while True:
        try:
            line = input("ccp> ")
        except (EOFError, KeyboardInterrupt):
            print()
            return
        try:
            tokens = shlex.split(line)
        except ValueError as exc:
            print(f"error: {exc}")
            continue
        if not tokens:
            continue
        word = tokens[0].lower()
        try:
            if word in ("quit", "exit", "q"):
                return
            if word in ("help", "?"):
                print(__doc__)
            elif word == "list":
                print(tester.list_commands())
            elif word == "run":
                run_all(tester)
            else:
                if word == "send":
                    tokens = tokens[1:]
                if not tokens:
                    raise TesterError("usage: send <name|id> [key=value ...]")
                print(tester.run_command(tokens[0], parse_overrides(tokens[1:])))
        except TesterError as exc:
            print(f"error: {exc}")


def load_definition(path: str) -> Dict[str, Any]:
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise TesterError(f"cannot read {path}: {exc}") from None


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="CCP tester (master) simulator")
    parser.add_argument("cmds", help="JSON file with command definitions (see cmds.json)")
    parser.add_argument("--host", default=ccp_ipc.DEFAULT_HOST, help="ECU IPC address")
    parser.add_argument("--port", type=int, default=ccp_ipc.DEFAULT_PORT, help="ECU IPC port")
    parser.add_argument("--run", action="store_true", help="send all commands once, then exit")
    args = parser.parse_args(argv)

    try:
        tester = CcpTester(load_definition(args.cmds))
        can_hal.configure("tester", args.host, args.port)
    except (TesterError, ConnectionError) as exc:
        print(f"error: {exc}")
        return 1
    try:
        if args.run:
            run_all(tester)
        else:
            print(tester.list_commands())
            shell(tester)
    except TesterError as exc:
        print(f"error: {exc}")
        return 1
    finally:
        can_hal.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
