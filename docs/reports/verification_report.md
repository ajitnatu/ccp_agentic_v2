# Verification Report — CCP ECU (Python), updated for CR-002 (DNLOAD_6)

**Overall status: PASS for the executed scope** (all 106 executed test cases passed on the CR-002 revision: 92 black-box × 2 backends and 14 white-box; see §6 for requirements/limits not demonstrated). Passing this suite does **not** demonstrate full CCP 2.1 compliance. History: the CR-001 report (78 + 12 cases, seven commands, 2026-12-06) was replaced by this CR-002 update; its commands remain valid and were re-run as regression.

## 1. Environment

| Item | Value |
| --- | --- |
| Date | 2026-12-07 |
| OS / shell | Windows, PowerShell |
| Python | 3.14.2 (standard library only; `pytest` not installed, not used) |
| Repository revision | Base `54f30a6a28f174a12f8774dafbc7c2fdb47c6639` on branch `cr/CR-002` plus the uncommitted CR-002 working-tree changes (see `changes/CR-002/change-summary.md`). Nothing was committed. |
| Inputs | `spec/ccp211_une.pdf`, `docs/sdd/CCP_sdd_ecu_python.md`, `docs/unittest_spec/ccp_unittests.md`, `guidelines/*.md` |

## 2. Commands executed (repository root) and results

| # | Command | Mode / backend | Exit | Result |
| --- | --- | --- | --- | --- |
| 1 | `ast.parse` of every `src/*.py` and `test/*.py` (no `.pyc` written) | syntax | 0 | OK |
| 2 | `python test/ccp_ut.py test/ccp_unittests.json --cmds src/cmds.json` | black-box, `ipc` (separate ECU process per test, UDP 127.0.0.1:45010/45011) | 0 | total 92, PASS 92, FAIL 0, SKIP 0, NOT_TESTABLE 0 |
| 3 | `python test/ccp_ut.py test/ccp_unittests.json --backend inprocess --cmds src/cmds.json` | black-box, in-process | 0 | total 92, PASS 92, FAIL 0 |
| 4 | `python test/ccp_ut_wb.py` | white-box, `unittest` | 0 | Ran 14, OK |
| 5 | `--filter CCP_UT_08` (ipc), `--backend inprocess --filter CCP_UT_09`, `--filter CCP_UT_079`, `--filter CCP_UT_055` | targeted CR-002 acceptance | 0 | 10/10, 3/3, 1/1, 1/1 PASS (`CCP_UT_079`–`092`, changed `CCP_UT_055`) |
| 6 | `python src/ccp_ecu.py --ecu-port 45310 --tester-port 45311` (background) + `python src/ccp_tester.py src/cmds.json --ecu-port 45310 --tester-port 45311 --script "CONNECT; SET_MTA …0x1000; DNLOAD_6 d0=0x10 … d5=0x15; SET_MTA …0x1000; UPLOAD size=5; DNLOAD_6 …; SET_MTA …0x10; DNLOAD_6 …; DISCONNECT mode=1"` | manual two-process run | 0 | `DNLOAD_6` → `FF 00 03 00 00 00 10 06` (CRO `23 03 10 11 12 13 14 15`); UPLOAD returns `10 11 12 13 14`; second `DNLOAD_6` after the UPLOAD → MTA0 `0x100B`; `DNLOAD_6` at `0x10` → `0x33`. Only the ECU process started for this check was stopped. |
| 7 | In-memory mutation check (`DNLOAD_6` handler patched so that MTA0 advances by 5 instead of 6; `--backend inprocess`) | negative check | 1 | `CCP_UT_082`, `083`, `090`, `092` FAILed as intended (88/92 PASS); no file modified. |
| 8 | Script: test IDs in `docs/unittest_spec/ccp_unittests.md` vs `test/ccp_unittests.json` / `test/ccp_ut_wb.py`; `SW_SDD_n` references of tests vs SDD headings | consistency | 0 | 106 spec IDs = 92 black-box + 14 white-box, none missing or extra; no undefined SDD references |

Per-case results (ID, PASS/FAIL, title) are printed by the runner; all `CCP_UT_001` … `CCP_UT_092` reported PASS in runs 2 and 3, and the white-box cases `CCP_UT_W01` … `CCP_UT_W14` passed in run 4. Baseline before the change (same base revision): 78/78 (both backends) and 12/12.

## 3. Failures, diagnoses, repairs

None. No test failed, so no repair attempts (0 of 3) were made and no file was changed during verification. The expectation of `CCP_UT_055` was changed deliberately (code `0x23` is now DNLOAD_6, CCP §10 p.13 / §12.7 p.22, CR-002 AC-001; code `0x22` PROGRAM_6 is now the sampled unsupported code) — not to hide a failure.

## 4. Test specification ↔ SDD ↔ code consistency checks

* Every test ID in `docs/unittest_spec/ccp_unittests.md` (92 black-box + 14 white-box) exists in `test/ccp_unittests.json` / `test/ccp_ut_wb.py` and vice versa; every `SW_SDD_n` referenced by a test exists in the SDD (run 8).
* All SDD functions `SW_SDD_9`–`SW_SDD_23`, `SW_SDD_24` (command table, now eight entries), `SW_SDD_29`, `SW_SDD_36` and the new `SW_SDD_37` (`ccp_cmd_dnload_6`) exist in `src/ccp_ecu.py` with the specified signatures; constants (`CCP_CMD_DNLOAD_6`, `CCP_DNLOAD6_SIZE`) and state variables follow `SW_SDD_1`–`SW_SDD_6`.
* `docs/sdd/CCP_sdd_ecu_python.pdf` was regenerated after the last SDD edit (14 pages) and contains `DNLOAD_6`, `SW_SDD_37` and `AS-30` (checked by text extraction).

## 5. Test design notes

Expected values were derived from the CCP specification and SDD before the executable tests and sources were written. Where CCP leaves behavior open, the SDD assumption was tested and is labelled as design-defined in the test specification (§5 there).

## 6. Requirements without demonstrated coverage / limitations

| Item | Reason |
| --- | --- |
| SW_SDD_28 – 25 ms acknowledge timeout (CCP §10 p.13) | Depends on the target's loop period; not measurable in host tests. |
| SW_SDD_7/8 on a real CAN driver | Only the host simulation (`can_hal` over UDP / in-process) and test doubles were exercised. |
| Python versions other than 3.14.2; Linux | Not executed. Code avoids syntax newer than 3.8 but this is unverified. |
| Statement/branch coverage numbers | No coverage tool installed; coverage is by the traceability matrix in the test specification only. |
| Commands outside the eight-command scope (e.g. EXCHANGE_ID, PROGRAM_6, DAQ, seed&key) | Out of scope by design; only rejection with `0x30` is tested. The component is **not** a fully conformant CCP 2.1 slave (SDD AS-10). |
| SHORT_UP return code `0x33` (classified data, CCP §16.1 p.48) | Not generated: the ECU memory map has no protected region (SDD AS-25); therefore not tested. |
| DNLOAD_6 with an unsupported address extension in MTA0 | Cannot be produced through CAN frames (SET_MTA rejects unmapped extensions, AS-5); covered by white-box `CCP_UT_W14` and indirectly by `CCP_UT_088`. The specification example address (extension 2, `0x34002000`) is outside the ECU map; `0x2000` is used in `CCP_UT_080`. |
| Behavior in CCP-undefined situations (SDD AS-4, AS-6…AS-9, AS-16, AS-18, AS-19, AS-26…AS-30) | Verified against the SDD decision only, not against a normative CCP statement. |

## 7. Status

* PASS: 92/92 black-box (both backends) and 14/14 white-box cases executed.
* FAIL / SKIP / NOT_TESTABLE: 0 / 0 / 0.
