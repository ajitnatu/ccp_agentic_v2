"""Unit-test runner for the CCP ECU component (SDD SW_SDD_34/35).

Usage (see test/readme.md):
    python test/ccp_ut.py test/ccp_unittests.json [--backend {ipc,inprocess}]
        [--cmds PATH] [--filter TEXT] [--ecu-port N] [--tester-port N] [--verbose]

Backends:
    ipc        (default) one separate ECU process (src/ccp_ecu.py) per test, UDP loopback.
    inprocess  ECU and tester share this process over in-memory endpoints.
"""
import argparse
import json
import os
import subprocess
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import ccp_ipc  # noqa: E402
import ccp_tester  # noqa: E402


def to_int(value):
    """Convert a JSON value (int or string accepted by int(x, 0)) to int."""
    return value if isinstance(value, int) else int(value, 0)


def hexs(data):
    return " ".join("--" if b is None else "%02X" % b for b in data)


class IpcBackend:
    """ECU as a separate process per test; tester endpoint stays bound."""

    def __init__(self, cmds, ecu_port, tester_port):
        self.cmds = cmds
        self.ecu_port = ecu_port
        self.tester_port = tester_port
        self.endpoint = ccp_ipc.UdpEndpoint(tester_port, ecu_port)
        self.proc = None
        self.log = []

    def start(self):
        while self.endpoint.recv(0.0) is not None:
            pass
        self.log = []
        self.proc = subprocess.Popen(
            [sys.executable, os.path.join(SRC, "ccp_ecu.py"),
             "--ecu-port", str(self.ecu_port), "--tester-port", str(self.tester_port)],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=ROOT)
        ready = threading.Event()

        def reader():
            for line in self.proc.stdout:
                self.log.append(line.rstrip())
                if "CCP_ECU_READY" in line:
                    ready.set()

        threading.Thread(target=reader, daemon=True).start()
        if not ready.wait(10.0):
            self.stop()
            raise RuntimeError("ECU process did not become ready: %s" % self.log)
        return ccp_tester.CcpTester(self.endpoint, self.cmds)

    def stop(self):
        if self.proc is not None:
            if self.proc.poll() is None:
                self.proc.terminate()
                try:
                    self.proc.wait(5)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
            self.proc.stdout.close()
            self.proc = None

    def close(self):
        self.stop()
        self.endpoint.close()


class InProcessBackend:
    """ECU and tester in one process; ccp_init() before every test."""

    def __init__(self, cmds):
        import can_hal
        import ccp_ecu
        self.can_hal = can_hal
        self.ccp_ecu = ccp_ecu
        self.cmds = cmds

    def start(self):
        ecu_side, tester_side = ccp_ipc.make_inprocess_pair()
        self.can_hal.configure(ecu_side)
        if not self.ccp_ecu.ccp_init():
            raise RuntimeError("ccp_init() failed")
        return ccp_tester.CcpTester(tester_side, self.cmds, pump=self.ccp_ecu.ccp_background)

    def stop(self):
        pass

    def close(self):
        pass


def resolve(expected, cro):
    """Turn an expectation list into ints/None ("ctr" becomes the CRO's CTR)."""
    resolved = []
    for item in expected:
        if item is None:
            resolved.append(None)
        elif item == "ctr":
            resolved.append(cro[1] if len(cro) > 1 else None)
        else:
            resolved.append(to_int(item))
    return resolved


def match_dto(expected, frame, cro, dto_can_id):
    """Return a list of mismatch descriptions (empty if the DTO matches)."""
    problems = []
    can_id, data = frame
    if can_id != dto_can_id:
        problems.append("DTO CAN ID 0x%03X, expected 0x%03X" % (can_id, dto_can_id))
    if len(data) != 8:
        problems.append("DTO length %d, expected 8" % len(data))
        return problems
    resolved = resolve(expected, cro)
    for index, want in enumerate(resolved):
        if want is not None and data[index] != want:
            problems.append("byte %d is %02X, expected %02X" % (index, data[index], want))
    if problems:
        problems.append("expected %s | actual %s" % (hexs(resolved), hexs(data)))
    return problems


class StepRunner:
    def __init__(self, tester, defaults, verbose):
        self.tester = tester
        self.dto_can_id = to_int(defaults["dto_can_id"])
        self.timeout = defaults["response_timeout_ms"] / 1000.0
        self.window = defaults["no_response_window_ms"] / 1000.0
        self.verbose = verbose
        self.auto_ctr = 0

    def build(self, step):
        """Encode a step; returns (cro_bytes, can_id)."""
        if "cmd" in step:
            if "ctr" in step:
                ctr = to_int(step["ctr"])
            else:
                self.auto_ctr += 1
                ctr = self.auto_ctr
            params = {k: to_int(v) for k, v in step.get("params", {}).items()}
            cro = self.tester.encode_command(step["cmd"], params, ctr)
        else:
            cro = [to_int(b) for b in step["raw"]]
        can_id = to_int(step["can_id"]) if "can_id" in step else None
        return cro, can_id

    def send(self, step):
        cro, can_id = self.build(step)
        problems = []
        if "expect_cro" in step:
            want = [to_int(b) for b in step["expect_cro"]]
            if cro != want:
                problems.append("encoded CRO %s, expected %s" % (hexs(cro), hexs(want)))
        if self.verbose:
            print("    TX %s%s" % (hexs(cro), "" if can_id is None else " (CAN ID 0x%03X)" % can_id))
        if not self.tester.send_frame(cro, can_id):
            problems.append("tester could not send the frame")
        return cro, problems

    def check(self, step, cro):
        expect = step["expect"]
        if expect == "none":
            frame = self.tester.receive_dto(self.window)
            if frame is not None:
                return ["unexpected DTO %s" % hexs(frame[1])]
            return []
        frame = self.tester.receive_dto(self.timeout)
        if frame is None:
            return ["no DTO received (expected %s)" % hexs(resolve(expect, cro))]
        if self.verbose:
            print("    RX %s" % hexs(frame[1]))
        return match_dto(expect, frame, cro, self.dto_can_id)

    def run(self, step):
        if "burst" in step:
            sent = []
            problems = []
            for sub in step["burst"]:
                cro, errs = self.send(sub)
                problems += errs
                sent.append((sub, cro))
            for sub, cro in sent:
                problems += self.check(sub, cro)
            return problems
        cro, problems = self.send(step)
        return problems + self.check(step, cro)


def run_suite(args):
    with open(args.tests, encoding="utf-8") as handle:
        suite = json.load(handle)
    cmds = ccp_tester.load_commands(args.cmds)
    defaults = suite["defaults"]
    ecu_port = args.ecu_port or ccp_ipc.DEFAULT_ECU_PORT
    tester_port = args.tester_port or ccp_ipc.DEFAULT_TESTER_PORT
    backend = IpcBackend(cmds, ecu_port, tester_port) if args.backend == "ipc" else InProcessBackend(cmds)
    counts = {"PASS": 0, "FAIL": 0}
    failed = []
    try:
        for test in suite["tests"]:
            if args.filter and args.filter not in test["id"]:
                continue
            problems = []
            try:
                tester = backend.start()
                runner = StepRunner(tester, defaults, args.verbose)
                if args.verbose:
                    print("  %s: %s" % (test["id"], test["title"]))
                for number, step in enumerate(test["steps"], 1):
                    errs = runner.run(step)
                    problems += ["step %d: %s" % (number, e) for e in errs]
                    if errs:
                        break
            except Exception as exc:  # runner/infrastructure error is reported as FAIL
                problems.append("exception: %r" % (exc,))
            finally:
                backend.stop()
            result = "FAIL" if problems else "PASS"
            counts[result] += 1
            print("%s %s - %s" % (test["id"], result, test["title"]))
            for problem in problems:
                print("    " + problem)
            if problems:
                failed.append(test["id"])
    finally:
        backend.close()
    total = counts["PASS"] + counts["FAIL"]
    print("-" * 60)
    print("backend=%s total=%d PASS=%d FAIL=%d" % (args.backend, total, counts["PASS"], counts["FAIL"]))
    if failed:
        print("failed: " + ", ".join(failed))
    return 0 if counts["FAIL"] == 0 and total > 0 else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description="CCP ECU unit-test runner")
    parser.add_argument("tests", help="test definition JSON (e.g. test/ccp_unittests.json)")
    parser.add_argument("--backend", choices=["ipc", "inprocess"], default="ipc")
    parser.add_argument("--cmds", default=os.path.join(SRC, "cmds.json"), help="tester command definitions")
    parser.add_argument("--filter", default="", help="run only tests whose ID contains this text")
    parser.add_argument("--ecu-port", type=int, default=0)
    parser.add_argument("--tester-port", type=int, default=0)
    parser.add_argument("--verbose", action="store_true")
    return run_suite(parser.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
