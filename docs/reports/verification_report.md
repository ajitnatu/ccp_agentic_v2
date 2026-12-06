# Verification Report — CCP ECU (Python), first version

**Overall status: PASS for the executed scope** (all 73 executed test cases passed; see §6 for requirements/limits not demonstrated). Passing this suite does **not** demonstrate full CCP 2.1 compliance.

## 1. Environment

| Item | Value |
| --- | --- |
| Date | 2026-12-06 |
| OS / shell | Windows, PowerShell |
| Python | 3.14.2 (standard library only; `pytest` not installed, not used) |
| Repository revision | Not recorded: the `git` executable is not available in the shell. All files under `src/`, `test/`, `docs/` are newly created (no pre-existing implementation or tests were overwritten). |
| Inputs | `spec/ccp211_une.pdf`, `docs/sdd/CCP_sdd_ecu_python.md`, `docs/unittest_spec/ccp_unittests.md`, `guidelines/*.md` |

## 2. Commands executed (repository root) and results

| # | Command | Mode / backend | Exit | Result |
| --- | --- | --- | --- | --- |
| 1 | `python -m compileall -q src test` | syntax | 0 | OK |
| 2 | `python test/ccp_ut.py test/ccp_unittests.json` | black-box, `ipc` (separate ECU process per test, UDP 127.0.0.1:45010/45011) | 0 | total 62, PASS 62, FAIL 0, SKIP 0, NOT_TESTABLE 0 (≈ 9 s) |
| 3 | `python test/ccp_ut.py test/ccp_unittests.json --backend inprocess` | black-box, in-process | 0 | total 62, PASS 62, FAIL 0 |
| 4 | `python test/ccp_ut_wb.py` | white-box, `unittest` | 0 | Ran 11, OK |
| 5 | `python test/ccp_ut.py` run from `test/` as `python ccp_ut.py ccp_unittests.json --backend inprocess` | relative-path invocation | 0 | 62/62 PASS |
| 6 | `python src/ccp_ecu.py` (background) + `python src/ccp_tester.py src/cmds.json --script "CONNECT; GET_CCP_VERSION; SET_MTA …; DNLOAD …; SET_MTA …; UPLOAD …; DISCONNECT mode=1"` | manual two-process run | 0 | All 7 responses ACK; UPLOAD returned the downloaded `AA BB`. ECU process stopped afterwards (only the process started for this check). |
| 7 | Runner sensitivity check: temp copy of the tests with three deliberately wrong expectations, `--backend inprocess` | negative check | 1 | 3/3 reported FAIL as intended (runner can detect mismatches and missing DTOs). Temp file deleted. |

Per-case results (ID, PASS/FAIL, title) are printed by the runner; all `CCP_UT_001` … `CCP_UT_062` reported PASS in runs 2 and 3, and the white-box cases `CCP_UT_W01` … `CCP_UT_W11` (`test_w01_…` … `test_w11_…`) passed in run 4.

## 3. Failures, diagnoses, repairs

None. No test failed, so no repair attempts (0 of 3) were made and no file was changed during verification.

## 4. Test specification ↔ SDD ↔ code consistency checks

* Every test ID in `docs/unittest_spec/ccp_unittests.md` (62 black-box + 11 white-box) exists in `test/ccp_unittests.json` / `test/ccp_ut_wb.py` and vice versa (checked by script).
* All SDD functions `SW_SDD_9`–`SW_SDD_23`, `SW_SDD_24` (command table) and `SW_SDD_29` exist in `src/ccp_ecu.py` with the specified signatures; constants and state variables follow `SW_SDD_1`–`SW_SDD_6`.
* `docs/sdd/CCP_sdd_ecu_python.pdf` was regenerated after the last SDD edit and contains its final content (checked by text extraction).

## 5. Test design notes

Expected values were derived from the CCP specification and SDD before the executable tests and sources were written. Where CCP leaves behavior open, the SDD assumption was tested and is labelled as design-defined in the test specification (§5 there).

## 6. Requirements without demonstrated coverage / limitations

| Item | Reason |
| --- | --- |
| SW_SDD_28 – 25 ms acknowledge timeout (CCP §10 p.13) | Depends on the target's loop period; not measurable in host tests. |
| SW_SDD_7/8 on a real CAN driver | Only the host simulation (`can_hal` over UDP / in-process) and test doubles were exercised. |
| Python versions other than 3.14.2; Linux | Not executed. Code avoids syntax newer than 3.8 but this is unverified. |
| Statement/branch coverage numbers | No coverage tool installed; coverage is by the traceability matrix in the test specification only. |
| Commands outside the six-command baseline (e.g. EXCHANGE_ID, DAQ, seed&key) | Out of scope by design; only rejection with `0x30` is tested. The component is **not** a fully conformant CCP 2.1 slave (SDD AS-10). |
| Behavior in CCP-undefined situations (SDD AS-4, AS-6…AS-9, AS-16, AS-18, AS-19) | Verified against the SDD decision only, not against a normative CCP statement. |

## 7. Status

* PASS: 62/62 black-box (both backends) and 11/11 white-box cases executed.
* FAIL / SKIP / NOT_TESTABLE: 0 / 0 / 0.
