"""CCP ECU unit-test runner.

Executes the cases of ``docs/unittest_spec/ccp_unittests.md`` that are encoded in a
JSON file (default ``test/ccp_unittests.json``; see ``test/readme.md``).

Usage:
    python test/ccp_ut.py <tests.json> [--mode auto|ipc|inproc] [--only ID ...]
                          [--reverse] [--list] [--verbose]
                          [--response-timeout S] [--no-response-window S]

Backends (the ECU code in ``src/`` is never modified):
    ipc     ``src/ccp_ecu.py`` runs as a separate process (fresh process and port for
            every test / variant); frames travel over ``src/ccp_ipc.py``. CROs of the six
            supported commands are encoded with ``src/ccp_tester.py``. Only black-box (BB)
            cases can run here.
    inproc  ``src/ccp_ecu.py`` is imported (and reloaded for every test / variant) and the
            HAL functions ``hal_can_read`` / ``hal_can_write`` are replaced by an in-memory
            loopback. Needed for white-box (WB) cases: state inspection, scripted HAL,
            configuration overrides.
    auto    (default) BB cases use ``ipc``; every case that is marked BB/WB or WB uses ``inproc``.

Each executed test prints ``<ID> PASS|FAIL`` (``BLOCKED`` / ``NOT_TESTABLE`` when it cannot
be run, never counted as PASS). Exit code: 0 if no test FAILed, 1 otherwise.

JSON step vocabulary (``$VAR`` placeholders are replaced from loops / foreach):
    "CONN"                           shorthand for {"m": "CONN"}
    {"m": "CONN"}                    CONNECT station 0x0200, expects ACK
    {"m": "DISC_T"|"DISC_E"}         DISCONNECT temporary / end of session, expects ACK
    {"m": "MTA0", "a": addr, "e": ext=0, "n": mta=0, "x": expect=ACK}
    {"m": "DN", "d": "hex bytes", "n": size, "next": addr, "x": expect}
    {"m": "UP", "n": size, "d": "expected hex bytes", "x": expect}
    {"m": "FILL", "a": addr, "d": "hex bytes"}        SET_MTA 0 + DNLOAD blocks, ACKs
    {"m": "ARMED"} / {"m": "EDGE_ROM"}                 macros of the specification (section 2.2)
    {"cmd": "<CCP command>", "p": {params}, "x": expect}   encoded by ccp_tester.py
    {"raw": "hex bytes", "id": can_id, "x": expect}        arbitrary frame ("cc" = CTR)
    {"loop": {"var"|"vars": ..., "values": [...], "steps": [...]}}
    {"wb_check": {"attr": ..., "key"|"len": ..., "eq": ...}}   inproc only
Expectations ("x"): "ACK", "NONE", "ERRnn" (hex return code) or 8 hex tokens where
lower-case "cc" is the CTR of the CRO (upper-case "CC" is the literal byte 0xCC) and
"??" is a wildcard. Raw frames use lower-case "cc" for the CTR as well.
"""

import argparse
import importlib
import json
import socket
import string
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

TEST_DIR = Path(__file__).resolve().parent
SRC_DIR = TEST_DIR.parent / "src"
sys.path.insert(0, str(SRC_DIR))
sys.path.insert(0, str(TEST_DIR))

import ccp_ipc  # noqa: E402
import ccp_tester  # noqa: E402

CRO_ID = 0x0210
DTO_ID = 0x0211
STATION = "0x0200"
STATUS_ORDER = ("PASS", "FAIL", "BLOCKED", "NOT_TESTABLE")


class StepError(AssertionError):
    """A test expectation was not met."""


class Blocked(Exception):
    """The test cannot run with the selected backend / environment."""


# --- helpers ---------------------------------------------------------------------
def hexbytes(value: Any) -> List[int]:
    if isinstance(value, list):
        return [ccp_tester.to_int(v) for v in value]
    return [int(token, 16) for token in str(value).split()]


def fmt(data: List[int]) -> str:
    return " ".join(f"{b:02X}" for b in data)


def subst(obj: Any, variables: Dict[str, str]) -> Any:
    if isinstance(obj, str):
        return string.Template(obj).safe_substitute(variables)
    if isinstance(obj, list):
        return [subst(o, variables) for o in obj]
    if isinstance(obj, dict):
        return {k: subst(v, variables) for k, v in obj.items()}
    return obj


def norm(value: Any) -> Any:
    """Normalise JSON expectations: numeric strings -> int, lists recursively."""
    if isinstance(value, list):
        return [norm(v) for v in value]
    if isinstance(value, str):
        return ccp_tester.to_int(value)
    return value


def expand_expect(expect: Optional[str]) -> Optional[List[str]]:
    """Return the 8 expected tokens, or None for 'no response'."""
    if expect is None or expect == "NONE":
        return None
    if expect == "ACK":
        return "FF 00 cc 00 00 00 00 00".split()
    if expect.upper().startswith("ERR") and len(expect) == 5:
        return ["FF", expect[3:].upper(), "cc", "00", "00", "00", "00", "00"]
    tokens = expect.split()
    if len(tokens) != 8:
        raise StepError(f"malformed expectation (need 8 tokens): {expect!r}")
    return tokens


def matches(tokens: List[str], ctr: int, data: List[int]) -> bool:
    if len(data) != 8:
        return False
    for token, byte in zip(tokens, data):
        if token == "??":
            continue
        want = ctr if token == "cc" else int(token, 16)
        if want != byte:
            return False
    return True


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((ccp_ipc.DEFAULT_HOST, 0))
        return sock.getsockname()[1]


# --- backends --------------------------------------------------------------------
class IpcBackend:
    """ECU in a separate process, reached through src/ccp_ipc.py."""

    supports_wb = False

    def __init__(self, response_timeout: float, no_response_window: float) -> None:
        self.response_timeout = response_timeout
        self.no_response_window = no_response_window
        self.proc: Optional[subprocess.Popen] = None
        self.link: Optional[ccp_ipc.FrameLink] = None

    def start(self, overrides: Optional[Dict[str, Any]] = None) -> None:
        if overrides:
            raise Blocked("configuration overrides need the in-process backend")
        port = free_port()
        self.proc = subprocess.Popen(
            [sys.executable, str(SRC_DIR / "ccp_ecu.py"), "--port", str(port)],
            cwd=str(SRC_DIR), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        self.link = ccp_ipc.FrameLink("tester", port=port)
        try:
            self.link.open(connect_timeout=5.0)
        except ConnectionError as exc:
            self.stop()
            raise StepError(f"cannot start ECU process: {exc}") from None

    def stop(self) -> None:
        if self.link is not None:
            self.link.close()
            self.link = None
        if self.proc is not None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
            self.proc = None

    def exchange(self, can_id: int, data: List[int], want_response: bool) -> List[Tuple[int, List[int]]]:
        assert self.link is not None and self.proc is not None
        while self.link.recv() is not None:  # discard stale frames
            pass
        if not self.link.send(can_id, data):
            raise StepError("link rejected the frame (ECU process not reachable)")
        deadline = time.monotonic() + (self.response_timeout if want_response else self.no_response_window)
        frames: List[Tuple[int, List[int]]] = []
        while time.monotonic() < deadline:
            frame = self.link.recv()
            if frame is not None:
                frames.append(frame)
                if want_response:
                    break
                continue
            if self.proc.poll() is not None:
                raise StepError("ECU process terminated unexpectedly")
            time.sleep(0.001)
        return frames


class InProcBackend:
    """ccp_ecu imported in this process with an in-memory HAL (white-box access)."""

    supports_wb = True

    def __init__(self, *_: Any) -> None:
        self.ecu: Any = None
        self.rx: List[Tuple[Any, int]] = []       # frames hal_can_read will return, oldest first
        self.writes: List[Tuple[Any, int]] = []   # every hal_can_write call: (buff object, can_id)
        self.write_results: List[bool] = []       # scripted results, consumed first
        self.write_default = True
        self.read_calls = 0
        self.init_result: Optional[bool] = None

    def start(self, overrides: Optional[Dict[str, Any]] = None, init: bool = True) -> None:
        import ccp_ecu
        self.ecu = importlib.reload(ccp_ecu)
        self.rx, self.writes, self.write_results = [], [], []
        self.write_default, self.read_calls = True, 0
        self.ecu.hal_can_read = self._read
        self.ecu.hal_can_write = self._write
        for name, value in (overrides or {}).items():
            setattr(self.ecu, name, self._convert(value))
        self.init_result = self.ecu.ccp_init() if init else None

    @staticmethod
    def _convert(value: Any) -> Any:
        if isinstance(value, list) and value and all(isinstance(v, list) for v in value):
            return [tuple(v) for v in value]
        return value

    def stop(self) -> None:
        pass

    def _read(self) -> Tuple[Any, int]:
        self.read_calls += 1
        if self.rx:
            return self.rx.pop(0)
        return [], 0

    def _write(self, buff: Any, can_id: int) -> bool:
        self.writes.append((buff, can_id))
        if self.write_results:
            return self.write_results.pop(0)
        return self.write_default

    def background(self, count: int = 1) -> None:
        for _ in range(count):
            self.ecu.ccp_background()

    def exchange(self, can_id: int, data: List[int], want_response: bool) -> List[Tuple[int, List[int]]]:
        first = len(self.writes)
        self.rx.append((list(data), can_id))
        for _ in range(6):
            self.ecu.ccp_background()
            if want_response and len(self.writes) > first:
                break
        return [(cid, list(buff)) for buff, cid in self.writes[first:]]

    def dto(self, data: List[int], can_id: int = CRO_ID) -> Optional[List[int]]:
        """Send one CRO and return the first DTO data (or None)."""
        frames = self.exchange(can_id, data, True)
        return frames[0][1] if frames else None


# --- step engine -----------------------------------------------------------------
class CaseRun:
    def __init__(self, backend: Any) -> None:
        self.b = backend
        self.ctr = 0x10
        self.encoder = ccp_tester.CcpTester({"commands": [{"id": 0, "name": "X"}]})

    def take_ctr(self, explicit: Any = None) -> int:
        ctr = ccp_tester.to_int(explicit) if explicit is not None else self.ctr
        self.ctr = (ctr + 1) & 0xFF
        return ctr

    def transmit(self, can_id: int, data: List[int], ctr: int, expect: Optional[str], desc: str) -> None:
        want = expand_expect(expect)
        frames = self.b.exchange(can_id, data, want is not None)
        label = f"{desc}: CRO {fmt(data)}"
        if want is None:
            if frames:
                raise StepError(f"{label}: expected no response, got " + "; ".join(
                    f"id 0x{c:03X} [{fmt(d)}]" for c, d in frames))
            return
        if not frames:
            raise StepError(f"{label}: no response, expected [{' '.join(want)}] (cc=0x{ctr:02X})")
        can, dto = frames[0]
        if can != DTO_ID:
            raise StepError(f"{label}: DTO on CAN id 0x{can:03X}, expected 0x{DTO_ID:03X}")
        if not matches(want, ctr, dto):
            raise StepError(f"{label}: got [{fmt(dto)}], expected [{' '.join(want)}] (cc=0x{ctr:02X})")

    def command(self, cmd: str, params: Dict[str, Any], ctr: int, expect: Optional[str], desc: str) -> None:
        cro = self.encoder.build_cro({"name": cmd, "id": 0, "params": params}, {"ctr": ctr})
        self.transmit(CRO_ID, cro, ctr, expect, desc)

    def run_steps(self, steps: List[Any], variables: Dict[str, str]) -> None:
        for index, step in enumerate(steps, 1):
            if isinstance(step, str):
                step = {"m": step}
            step = subst(step, variables)
            try:
                self.run_step(step, variables)
            except StepError as exc:
                raise StepError(f"step {index} {json.dumps(step)}: {exc}") from None

    def run_step(self, step: Dict[str, Any], variables: Dict[str, str]) -> None:
        if "loop" in step:
            loop = step["loop"]
            names = loop.get("vars") or [loop["var"]]
            for values in loop["values"]:
                values = values if isinstance(values, list) else [values]
                self.run_steps(loop["steps"], {**variables, **dict(zip(names, values))})
        elif "wb_check" in step:
            if self.b.supports_wb:
                self.wb_check(step["wb_check"])
        elif "raw" in step:
            ctr = self.take_ctr(step.get("c"))
            data = [ctr if t == "cc" else int(t, 16) for t in step["raw"].split()]
            can_id = ccp_tester.to_int(step.get("id", CRO_ID))
            self.transmit(can_id, data, ctr, step.get("x", "NONE"), "raw")
        elif "cmd" in step:
            self.command(step["cmd"], step.get("p", {}), self.take_ctr(step.get("c")), step.get("x", "ACK"), step["cmd"])
        else:
            self.macro(step)

    def macro(self, s: Dict[str, Any]) -> None:
        name = s["m"]
        ctr_of = lambda: self.take_ctr(s.get("c"))  # noqa: E731
        if name == "CONN":
            self.command("CONNECT", {"station_address": STATION}, ctr_of(), s.get("x", "ACK"), "CONN")
        elif name in ("DISC_T", "DISC_E"):
            params = {"mode": 0 if name == "DISC_T" else 1, "station_address": STATION}
            self.command("DISCONNECT", params, ctr_of(), s.get("x", "ACK"), name)
        elif name == "MTA0":
            params = {"mta": s.get("n", 0), "extension": s.get("e", 0), "address": s["a"]}
            self.command("SET_MTA", params, ctr_of(), s.get("x", "ACK"), "MTA")
        elif name == "FILL":
            self.macro({"m": "MTA0", "a": s["a"]})
            data = hexbytes(s["d"])
            for pos in range(0, len(data), 5):
                self.macro({"m": "DN", "d": data[pos:pos + 5]})
        elif name == "ARMED":
            self.macro({"m": "FILL", "a": "0x20000600", "d": list(range(1, 16))})
            self.macro({"m": "MTA0", "a": "0x20000600"})
        elif name == "EDGE_ROM":
            self.macro({"m": "MTA0", "a": "0x08000FFE"})
        elif name == "DN":
            data = hexbytes(s["d"])
            params: Dict[str, Any] = {"data": data}
            if "n" in s:
                params["size"] = s["n"]
            if "x" in s:
                expect = s["x"]
            elif "next" in s:
                expect = "FF 00 cc 00 " + fmt(list(ccp_tester.to_int(s["next"]).to_bytes(4, "big")))
            else:
                expect = "FF 00 cc ?? ?? ?? ?? ??"
            self.command("DNLOAD", params, ctr_of(), expect, "DN")
        elif name == "UP":
            if "x" in s:
                expect = s["x"]
            elif "d" in s:
                data = hexbytes(s["d"])
                expect = "FF 00 cc " + fmt(data + [0] * (5 - len(data)))
            else:
                expect = "FF 00 cc ?? ?? ?? ?? ??"
            self.command("UPLOAD", {"size": s["n"]}, ctr_of(), expect, "UP")
        else:
            raise StepError(f"unknown macro {name!r}")

    def wb_check(self, spec: Dict[str, Any]) -> None:
        value = getattr(self.b.ecu, spec["attr"])
        if "key" in spec:
            value = value[spec["key"]]
        if "len" in spec:
            actual, expected = len(value), spec["len"]
        else:
            if spec["attr"] == "ccp_mta":
                value = [None if v is None else list(v) for v in value]
            actual, expected = int(value) if spec["attr"] == "ccp_state" else value, norm(spec["eq"])
        if actual != expected:
            raise StepError(f"wb_check {spec['attr']}: got {actual!r}, expected {expected!r}")


# --- case execution --------------------------------------------------------------
def select_backend(case: Dict[str, Any], mode: str) -> str:
    needs_wb = case.get("level", "BB") != "BB" or "overrides" in case
    if mode == "auto":
        return "inproc" if needs_wb else "ipc"
    return mode


def expand_variants(case: Dict[str, Any]) -> List[Tuple[str, List[Any], Dict[str, str]]]:
    if "variants" in case:
        return [(v.get("label", f"v{i}"), v["steps"], {}) for i, v in enumerate(case["variants"], 1)]
    if "foreach" in case:
        spec = case["foreach"]
        names = spec.get("vars") or [spec["var"]]
        out = []
        for values in spec["values"]:
            values = values if isinstance(values, list) else [values]
            variables = dict(zip(names, values))
            out.append((",".join(f"{k}={v}" for k, v in variables.items()), case["steps"], variables))
        return out
    return [("", case["steps"], {})]


def run_case(case: Dict[str, Any], mode: str, cfg: Dict[str, float]) -> Tuple[str, List[str]]:
    """Run one case; returns (status, diagnostic lines)."""
    if case.get("status") == "NOT_TESTABLE":
        return "NOT_TESTABLE", [case.get("reason", "")]
    backend_name = select_backend(case, mode)
    if backend_name == "ipc" and (case.get("level", "BB") == "WB" or "overrides" in case):
        return "BLOCKED", ["white-box case needs --mode inproc (or auto)"]

    wb_handler = None
    if "steps" not in case and "variants" not in case:
        import ccp_ut_wb
        wb_handler = ccp_ut_wb.CASES.get(case["id"])
        if wb_handler is None:
            return "BLOCKED", ["no executable implementation registered for this case"]
        if backend_name != "inproc":
            return "BLOCKED", ["white-box case needs --mode inproc (or auto)"]

    backend_cls = IpcBackend if backend_name == "ipc" else InProcBackend
    failures: List[str] = []
    variants = [("", [], {})] if wb_handler else expand_variants(case)
    for label, steps, variables in variants:
        backend = backend_cls(cfg["response_timeout_s"], cfg["no_response_window_s"])
        try:
            if wb_handler:
                wb_handler(backend)
            else:
                backend.start(case.get("overrides"))
                if getattr(backend, "init_result", True) is False:
                    raise StepError("ccp_init() returned False for the test configuration")
                CaseRun(backend).run_steps(steps, variables)
        except Blocked as exc:
            return "BLOCKED", [str(exc)]
        except AssertionError as exc:
            failures.append(f"[{label}] {exc}" if label else str(exc))
        except Exception as exc:  # noqa: BLE001 - report harness / ECU exceptions as failures
            failures.append(f"[{label}] unexpected {type(exc).__name__}: {exc}")
        finally:
            backend.stop()
    return ("FAIL", failures) if failures else ("PASS", [])


def run_order_independence(cases: List[Dict[str, Any]], cfg: Dict[str, float]) -> Tuple[str, List[str]]:
    """CCP_UT_104: a fixed subset yields identical results forward, reversed and one by one."""
    ids = ["CCP_UT_006", "CCP_UT_009", "CCP_UT_035", "CCP_UT_038", "CCP_UT_066"]
    subset = [c for c in cases if c["id"] in ids]
    if len(subset) != len(ids):
        return "BLOCKED", ["reference cases missing from the JSON file"]
    runs = {
        "forward": [run_case(c, "inproc", cfg)[0] for c in subset],
        "reversed": [run_case(c, "inproc", cfg)[0] for c in reversed(subset)][::-1],
        "alone": [run_case(c, "inproc", cfg)[0] for c in subset],
    }
    problems = [f"{k}: {v}" for k, v in runs.items() if v != runs["forward"]]
    if runs["forward"] != ["PASS"] * len(ids):
        problems.append(f"reference cases did not all pass: {runs['forward']}")
    return ("FAIL", problems) if problems else ("PASS", [])


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="CCP ECU unit-test runner")
    parser.add_argument("tests", help="JSON file with the test definitions (test/ccp_unittests.json)")
    parser.add_argument("--mode", choices=("auto", "ipc", "inproc"), default="auto")
    parser.add_argument("--only", nargs="+", metavar="ID", help="run only these case IDs (CCP_UT_006 or 6)")
    parser.add_argument("--reverse", action="store_true", help="run the cases in reverse order")
    parser.add_argument("--list", action="store_true", help="list the cases and exit")
    parser.add_argument("--verbose", "-v", action="store_true", help="print titles and traceability")
    parser.add_argument("--response-timeout", type=float, help="seconds to wait for a DTO (ipc)")
    parser.add_argument("--no-response-window", type=float, help="seconds to observe 'no response' (ipc)")
    args = parser.parse_args(argv)

    with open(args.tests, "r", encoding="utf-8") as handle:
        definition = json.load(handle)
    cfg = {"response_timeout_s": 1.0, "no_response_window_s": 0.25}
    cfg.update(definition.get("config", {}))
    if args.response_timeout is not None:
        cfg["response_timeout_s"] = args.response_timeout
    if args.no_response_window is not None:
        cfg["no_response_window_s"] = args.no_response_window

    cases: List[Dict[str, Any]] = definition["tests"]
    selected = cases
    if args.only:
        wanted = {f"CCP_UT_{int(i.split('_')[-1]):03d}" for i in args.only}
        selected = [c for c in cases if c["id"] in wanted]
    if args.reverse:
        selected = list(reversed(selected))
    if args.list:
        for case in selected:
            print(f"{case['id']}  {case.get('level', 'BB'):<6} {case['title']}")
        return 0

    counts = {name: 0 for name in STATUS_ORDER}
    started = time.monotonic()
    for case in selected:
        if case.get("handler") == "order_independence":
            status, details = run_order_independence(cases, cfg)
        else:
            status, details = run_case(case, args.mode, cfg)
        counts[status] += 1
        suffix = f"  {case['title']}" if args.verbose or status != "PASS" else ""
        print(f"{case['id']} {status}{suffix}", flush=True)
        if args.verbose and case.get("sdd"):
            print(f"    SDD: {case['sdd']}  CCP: {case.get('ccp', '-')}")
        for line in details:
            print(f"    {line}")
    print("-" * 60)
    print("  ".join(f"{name}: {counts[name]}" for name in STATUS_ORDER)
          + f"  total: {sum(counts.values())}  ({time.monotonic() - started:.1f} s)")
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
