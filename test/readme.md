# CCP ECU – unit tests (host)

Executable tests for the cases of [`docs/unittest_spec/ccp_unittests.md`](../docs/unittest_spec/ccp_unittests.md)
(`CCP_UT_001` – `CCP_UT_104`), written against the CCP 2.1 specification and the approved SDD
[`docs/sdd/CCP_sdd_ecu_python.md`](../docs/sdd/CCP_sdd_ecu_python.md). Python 3, standard library only
(the project's own runner is used, not pytest). Works on Windows and Linux.

| File | Role |
|---|---|
| `ccp_ut.py` | Test runner and step engine (IPC and in-process backends) |
| `ccp_unittests.json` | Test definitions: black-box (BB) cases as frame sequences, case metadata for all cases |
| `ccp_ut_wb.py` | White-box (WB) cases that need module state, scripted HAL or configuration changes |

## Run

From the repository root (works equally from any directory):

```
python test/ccp_ut.py test/ccp_unittests.json                 # all cases, mode auto
python test/ccp_ut.py test/ccp_unittests.json --only 6 CCP_UT_035 -v
python test/ccp_ut.py test/ccp_unittests.json --mode inproc   # everything in-process (fast, ~1 s)
python test/ccp_ut.py test/ccp_unittests.json --mode ipc      # separate ECU process; WB cases -> BLOCKED
python test/ccp_ut.py test/ccp_unittests.json --reverse       # order-independence check
python test/ccp_ut.py test/ccp_unittests.json --list
```

The ECU process is started by the runner (`python src/ccp_ecu.py --port <free port>`), so no second
terminal is needed. Options: `--response-timeout S`, `--no-response-window S` (defaults 1.0 s / 0.25 s,
also in the `config` block of the JSON file). Exit code 1 if any case FAILs.

Output: one line per case, `CCP_UT_nnn PASS|FAIL`, with diagnostics (step, CRO, expected, actual) below a
failure, and a summary. `BLOCKED` (cannot run with the chosen mode) and `NOT_TESTABLE` (`CCP_UT_102`) are
never counted as PASS.

## Modes

* **ipc** – `src/ccp_ecu.py` runs as a separate process, a fresh one (new port) for every case/variant; frames
  go through `src/ccp_ipc.py`; CROs of the six commands are encoded by `src/ccp_tester.py`
  (`CcpTester.build_cro`). Only BB cases can run.
* **inproc** – `ccp_ecu` is imported and reloaded for every case/variant and `hal_can_read`/`hal_can_write`
  are replaced by an in-memory loopback (the module resolves them at call time, SDD §2.3). Required for WB
  cases and for cases with configuration `overrides`.
* **auto** (default) – BB cases use ipc; BB/WB and WB cases use inproc.

Isolation: every case starts from a freshly started ECU (`INIT`); nothing is shared between cases or variants.

## Adding or changing a case

1. Add/modify the case in `docs/unittest_spec/ccp_unittests.md` first (ID, SDD and CCP references).
2. Encode it in `ccp_unittests.json` (step vocabulary: docstring of `ccp_ut.py`) or, if it needs internal
   state, as a function registered in `CASES` of `ccp_ut_wb.py`.
3. Expected values must come from the specification/SDD, never from observed output.

## Deviations from the project guidelines / known limitations

* The host transport in `src/ccp_ipc.py` is **TCP on the loopback interface**, not UDP datagrams as described in
  `guidelines/testgen_guidelines.md`; the runner uses the transport as implemented.
* `src/ccp_tester.py` can only send well-formed CROs of the six commands, so malformed or out-of-scope frames
  (other CAN IDs, short frames, unknown command codes) are sent as raw frames through `ccp_ipc` directly.
* `CCP_UT_102` (5 ms call period / 25 ms ACK time-out, `SW_SDD_45`) cannot be verified by a unit test.
* The address wrap-around of `SW_SDD_38`/`39` step 5 is unreachable with the default memory map and untested.
