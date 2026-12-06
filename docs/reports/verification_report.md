# Verification Report — CCP ECU (Python), updated for CR-001 (SHORT_UP)

**Overall status: PASS for the executed scope** (all 90 executed test cases passed on the CR-001 revision: 78 black-box × 2 backends and 12 white-box; see §6 for requirements/limits not demonstrated). Passing this suite does **not** demonstrate full CCP 2.1 compliance. History: the first-version report (62 + 11 cases, six commands, 2026-12-06) was replaced by this CR-001 update; its commands remain valid and were re-run.

## 1. Environment

| Item | Value |
| --- | --- |
| Date | 2026-12-06 |
| OS / shell | Windows, PowerShell |
| Python | 3.14.2 (standard library only; `pytest` not installed, not used) |
| Repository revision | Base `0cad8d49a5465811a374710d0a60c11df4c46f18` on branch `cr/CR-001` plus the uncommitted CR-001 working-tree changes (see `changes/CR-001/change-summary.md`). Nothing was committed. |
| Inputs | `spec/ccp211_une.pdf`, `docs/sdd/CCP_sdd_ecu_python.md`, `docs/unittest_spec/ccp_unittests.md`, `guidelines/*.md` |

## 2. Commands executed (repository root) and results

| # | Command | Mode / backend | Exit | Result |
| --- | --- | --- | --- | --- |
| 1 | `python -m compileall -q src test` | syntax | 0 | OK (generated `__pycache__` files were removed / the tracked `.pyc` restored afterwards) |
| 2 | `python test/ccp_ut.py test/ccp_unittests.json` | black-box, `ipc` (separate ECU process per test, UDP 127.0.0.1:45010/45011) | 0 | total 78, PASS 78, FAIL 0, SKIP 0, NOT_TESTABLE 0 |
| 3 | `python test/ccp_ut.py test/ccp_unittests.json --backend inprocess` | black-box, in-process | 0 | total 78, PASS 78, FAIL 0 |
| 4 | `python test/ccp_ut_wb.py` | white-box, `unittest` | 0 | Ran 12, OK |
| 5 | `python test/ccp_ut.py test/ccp_unittests.json --filter CCP_UT_06` (ipc) / `--backend inprocess --filter CCP_UT_07` / `--filter CCP_UT_055` | targeted CR-001 acceptance | 0 | 10/10, 9/9, 1/1 PASS (SHORT_UP cases `CCP_UT_063`–`078`, changed `CCP_UT_055`) |
| 6 | `python src/ccp_ecu.py --ecu-port 45210 --tester-port 45211` (background) + `python src/ccp_tester.py src/cmds.json --ecu-port 45210 --tester-port 45211 --script "CONNECT; SET_MTA mta=0 ext=0 address=0x1000; DNLOAD size=2 d0=0xAA d1=0xBB; SHORT_UP size=2 ext=0 address=0x1000; SHORT_UP size=6 …; SHORT_UP size=1 ext=0 address=0x20000"` | manual two-process run | 0 | CONNECT/SET_MTA/DNLOAD ACK; `SHORT_UP size=2` → `FF 00 04 AA BB`; size 6 and address `0x20000` → `0x32`. Only the ECU process started for this check was stopped. |
| 7 | In-memory mutation check (SHORT_UP patched to post-increment MTA0 like UPLOAD; `--backend inprocess --filter CCP_UT_0`) | negative check | 1 | `CCP_UT_069` FAILed as intended (77/78 PASS); no file modified. |

Per-case results (ID, PASS/FAIL, title) are printed by the runner; all `CCP_UT_001` … `CCP_UT_078` reported PASS in runs 2 and 3, and the white-box cases `CCP_UT_W01` … `CCP_UT_W12` passed in run 4. Baseline before the change (same revision, no CR-001 edits): 62/62 (both backends) and 11/11.

## 3. Failures, diagnoses, repairs

None. No test failed, so no repair attempts (0 of 3) were made and no file was changed during verification. The expectation of `CCP_UT_055` was changed deliberately (code `0x0F` is now SHORT_UP, CCP §10 p.13 / §12.9 p.24, CR-001 AC-008) — not to hide a failure.
## 4. Test specification ↔ SDD ↔ code consistency checks

* Every test ID in `docs/unittest_spec/ccp_unittests.md` (78 black-box + 12 white-box) exists in `test/ccp_unittests.json` / `test/ccp_ut_wb.py` and vice versa; every `SW_SDD_n` referenced by a test exists in the SDD (checked by script, 2026-12-06).
* All SDD functions `SW_SDD_9`–`SW_SDD_23`, `SW_SDD_24` (command table), `SW_SDD_29` and the new `SW_SDD_36` (`ccp_cmd_short_up`) exist in `src/ccp_ecu.py` with the specified signatures; constants and state variables follow `SW_SDD_1`–`SW_SDD_6`.
* `docs/sdd/CCP_sdd_ecu_python.pdf` was regenerated after the last SDD edit (13 pages) and contains `SHORT_UP`, `SW_SDD_36` and `AS-25` (checked by text extraction).

## 5. Test design notes

Expected values were derived from the CCP specification and SDD before the executable tests and sources were written. Where CCP leaves behavior open, the SDD assumption was tested and is labelled as design-defined in the test specification (§5 there).

## 6. Requirements without demonstrated coverage / limitations

| Item | Reason |
| --- | --- |
| SW_SDD_28 – 25 ms acknowledge timeout (CCP §10 p.13) | Depends on the target's loop period; not measurable in host tests. |
| SW_SDD_7/8 on a real CAN driver | Only the host simulation (`can_hal` over UDP / in-process) and test doubles were exercised. |
| Python versions other than 3.14.2; Linux | Not executed. Code avoids syntax newer than 3.8 but this is unverified. |
| Statement/branch coverage numbers | No coverage tool installed; coverage is by the traceability matrix in the test specification only. |
| Commands outside the seven-command scope (e.g. EXCHANGE_ID, DAQ, seed&key) | Out of scope by design; only rejection with `0x30` is tested. The component is **not** a fully conformant CCP 2.1 slave (SDD AS-10). |
| SHORT_UP return code `0x33` (classified data, CCP §16.1 p.48) | Not generated: the ECU memory map has no protected region (SDD AS-25); therefore not tested. |
| Behavior in CCP-undefined situations (SDD AS-4, AS-6…AS-9, AS-16, AS-18, AS-19) | Verified against the SDD decision only, not against a normative CCP statement. |

## 7. Status

* PASS: 78/78 black-box (both backends) and 12/12 white-box cases executed.
* FAIL / SKIP / NOT_TESTABLE: 0 / 0 / 0.
