# CCP ECU unit tests

Specification: [docs/unittest_spec/ccp_unittests.md](../docs/unittest_spec/ccp_unittests.md). Test framework: the project's own JSON-driven runner (`ccp_ut.py`), not pytest (pytest is not installed in the reference environment; `guidelines/testgen_guidelines.md` requires the existing runner). Python 3, standard library only.

| File | Purpose |
| --- | --- |
| `ccp_ut.py` | Black-box runner for the CAN-level cases `CCP_UT_001`–`CCP_UT_062` |
| `ccp_unittests.json` | Test data (CRO/DTO bytes, traceability to SDD and CCP sections) |
| `ccp_ut_wb.py` | White-box cases `CCP_UT_W01`–`CCP_UT_W11` (`unittest`, HAL test doubles) |

## Commands (from the repository root; Windows PowerShell or Linux)

```
python test/ccp_ut.py test/ccp_unittests.json                      # backend ipc (default)
python test/ccp_ut.py test/ccp_unittests.json --backend inprocess
python test/ccp_ut_wb.py
```

The runner also works from inside `test/` (`python ccp_ut.py ccp_unittests.json`).

Options of `ccp_ut.py`:

| Option | Meaning |
| --- | --- |
| `tests` (positional) | test JSON file |
| `--backend {ipc,inprocess}` | `ipc`: starts `src/ccp_ecu.py` as a separate process for **each** test and talks UDP on 127.0.0.1 (default ports 45010/45011); do not start an ECU yourself. `inprocess`: ECU and tester in the runner process, `ccp_init()` before each test |
| `--cmds PATH` | tester command definitions (default `src/cmds.json`) |
| `--filter TEXT` | run only test IDs containing TEXT |
| `--ecu-port N`, `--tester-port N` | override UDP ports (ipc backend) |
| `--verbose` | print every frame |

Output: one line `<id> PASS|FAIL - <title>` per test (details on failures), a summary line, and exit code 0 only if every test passed.

## Test JSON schema

Per test: `id`, `title`, `sdd`, `spec`, `steps`. A step is `{"cmd": NAME, "params": {...}, "ctr": n}` (encoded by the tester) or `{"raw": [bytes], "can_id": n}` (sent unchanged), plus `"expect": [8 values] | "none"`. Values are integers or hex strings; `null` = don't care, `"ctr"` = the CRO's command counter. `"expect_cro"` asserts the encoded CRO before it is sent. `{"burst": [steps]}` sends all CROs before reading the DTOs in order. Every DTO is also checked for CAN ID `0x211` and length 8.

Each test gets a fresh ECU, so tests are independent and can be run in any order or individually (`--filter`).
