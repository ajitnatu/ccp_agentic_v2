# Verification Report — CR-002 (DNLOAD_6)

**Outcome: APPLIED AND VERIFIED** (for the executed scope; see "Risks / unexecuted").

| Item | Value |
| --- | --- |
| Branch / base | `cr/CR-002`, base `54f30a6a28f174a12f8774dafbc7c2fdb47c6639`; changes uncommitted in the working tree |
| Approval | User instruction 2026-12-07 15:17: "/crm APPLY. All recommendations are accepted." (plan `changes/CR-002/implementation-plan.md`, decisions Q1–Q7) |
| Environment | Windows, PowerShell, Python 3.14.2, standard library only; project runner (`test/ccp_ut.py`, `test/ccp_ut_wb.py`), not pytest |

## Commands and results (repository root)

| # | Command | Exit | Result |
| --- | --- | --- | --- |
| 1 | `ast.parse` of all `src/*.py`, `test/*.py` | 0 | PASS |
| 2 | `python test/ccp_ut.py test/ccp_unittests.json --cmds src/cmds.json` (ipc) | 0 | 92/92 PASS |
| 3 | `python test/ccp_ut.py test/ccp_unittests.json --backend inprocess --cmds src/cmds.json` | 0 | 92/92 PASS |
| 4 | `python test/ccp_ut_wb.py` | 0 | 14 tests OK |
| 5 | `--filter CCP_UT_08` (ipc), `--backend inprocess --filter CCP_UT_09 / CCP_UT_079 / CCP_UT_055` | 0 | 10/10, 3/3, 1/1, 1/1 PASS |
| 6 | Manual ECU (`--ecu-port 45310`) + `ccp_tester.py` script with `DNLOAD_6` | 0 | CRO `23 03 10 11 12 13 14 15` → `FF 00 03 00 00 00 10 06`; UPLOAD `10 11 12 13 14`; second DNLOAD_6 after UPLOAD → MTA0 `0x100B`; DNLOAD_6 at `0x10` → `0x33` |
| 7 | In-memory mutation (MTA0 advanced by 5 instead of 6) | 1 | `CCP_UT_082`, `083`, `090`, `092` FAIL as intended (88/92); no file changed |
| 8 | Script: spec IDs vs JSON vs white-box IDs; `SW_SDD` references | 0 | 92 = 92 black-box, 14 = 14 white-box, no missing SDD IDs |
| 9 | `python utils/md2pdf.py docs/sdd/CCP_sdd_ecu_python.md docs/sdd/CCP_sdd_ecu_python.pdf` + `pypdf` text check | 0 | PDF 14 pages, contains `DNLOAD_6`, `SW_SDD_37`, `AS-30` |

Baseline before the change: 12/12 white-box, 78/78 black-box (both backends). Regression: the 77 untouched black-box cases and the 12 original white-box cases still PASS; `CCP_UT_055` was changed deliberately (code `0x23` → `0x22`, because `0x23` is now DNLOAD_6).

## Acceptance criteria

| AC | Result | Evidence |
| --- | --- | --- |
| AC-001 recognize `0x23`, decode fields | PASS | `CCP_UT_079`, `080`, `082`, `090`, `W13`; `CCP_UT_055` (`0x22` still `0x30`) |
| AC-002 bytes 2..7 written from MTA0 | PASS | `CCP_UT_081`–`083` |
| AC-003 MTA0 post-incremented | PASS | `CCP_UT_080`, `087`, `092`, manual run (MTA0 `0x100B`) |
| AC-004 invalid size / inaccessible address / unsupported extension | PASS (design-defined parts per SDD AS-26…AS-30) | `CCP_UT_084`–`088`, `091`, `W14` |
| AC-005 valid, boundary, error, MTA0 preservation tests | PASS | `CCP_UT_079`–`092`, `W13`, `W14` |
| AC-006 documents, spec, sources, tests consistent | PASS (checked) | SDD md+pdf (SW_SDD_37, AS-26…30), test spec §2.10, `src/`, `test/`, readmes, verification report; check #8 |
| AC-007 existing behavior unchanged, regression passes | PASS (one legitimate expectation change `CCP_UT_055`) | runs 2–4 |

## Risks / unexecuted

* The 25 ms ACK timeout (CCP §10 p.13) and a real CAN driver are not host-verifiable (SDD AS-15).
* Only Python 3.14.2 on Windows was exercised; Linux and older Python versions not run.
* No coverage tool; coverage is by traceability matrix.
* Error semantics of DNLOAD_6 in CCP-undefined situations are design decisions (AS-26…AS-30), not normative CCP statements.
