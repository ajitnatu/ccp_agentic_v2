# CCP ECU — Verification Guidelines

## Purpose and authority

Project-specific instructions for the generic `verify` skill. Verify the CCP ECU implementation and host-side tester/test infrastructure against the **approved SDD**, the **CCP 2.1 specification** (`spec/ccp211_une.pdf`), and the approved unit-test specification (`docs/unittest_spec/ccp_unittests.md`). For an approved CR, also check its acceptance criteria. The implementation is not an authoritative source of expected behavior.

## Files and outputs

- Production ECU code: `src/ccp_ecu.py`
- Host-side diagnostic tester (where present): `src/ccp_tester.py`
- Host CAN abstraction: `src/can_hal.py`
- IPC implementation: `src/ccp_ipc.py`
- Unit-test runner: `test/ccp_ut.py`
- Unit-test inputs: `test/ccp_unittests.json`
- White-box tests (when present): `test/ccp_ut_wb.py`
- Full verification report: `docs/reports/verification_report.md`
- For a CR, coordinator-level evidence additionally belongs in `changes/<CR-ID>/verification-report.md`; coordinate to avoid duplicate or conflicting reports.

Verify all paths on disk before execution.

## Execution environment

- Python 3 on Windows or Linux, using the repository's configured Python environment.
- The ECU and diagnostic tester may communicate over localhost UDP through the project's CAN/IPC abstraction.
- Test execution may support an in-process backend and/or a separate-process IPC backend. Inspect the runner's actual CLI (`--help`, source entry point or README) before selecting options; do **not** assume an option is supported.
- When an external ECU process is required, run it concurrently with the host tests, capture its logs, and stop only the process started for the current run. When the runner launches the ECU automatically, do not start a second ECU.
- Avoid indefinitely blocking on interactive prompts; use the unit-test runner's noninteractive interface where supported.

## Verified command selection

Use the following as **candidate invocations to validate against the current repository**, rather than assuming either one is correct without inspection.

From the repository root, for a runner that resolves test data relative to the test directory:

```powershell
cd test
python ccp_ut.py ccp_unittests.json
```

Or, if the runner accepts repository-root-relative paths:

```powershell
python test/ccp_ut.py test/ccp_unittests.json
```

If test execution requires a separately running ECU instance, start the ECU **from the repository root** in another terminal or managed subprocess:

```powershell
python src/ccp_ecu.py
```

Then run the appropriate unit-test invocation in the other terminal. Confirm first whether `ccp_ut.py` uses a standalone ECU process or manages it internally. Use the actual CLI and environment. Document the commands that worked and report any invocation that could not be validated. Run **all supported tests**, including white-box tests and IPC/integration mode if the runner exposes them. Do not silently limit verification to the first successful subset.

## Verification expectations

1. Confirm that all SDD-supported commands and the approved CR features are covered by test cases.
2. Inspect behavior for command decoding, DTO response formatting and command counter, session/state transitions, address/memory access and error responses where applicable.
3. Compare test cases with `docs/unittest_spec/ccp_unittests.md`, the SDD, and relevant CCP specification sections; flag missing coverage and inconsistent test expectations.
4. Record the exact command, execution mode/backend, environment and exit code for every run. Capture per-case results as emitted by the project runner; keep `NOT_TESTABLE` distinct from `PASS`, `FAIL`, and `SKIP`.
5. For a CR, run targeted acceptance tests and the complete existing regression suite; identify any baseline tests whose expected behavior legitimately changed, but do not modify those expectations without evidence and authorization.
6. Perform syntax/import checks where practical, but do not treat them as substitutes for behavioral tests.

## Diagnosis and repair policy

- The original verification workflow allowed diagnosis, repair, rerun and up to **three** repair cycles. Preserve that limit in the generic skill.
- In **VERIFY_ONLY**, diagnose and report but do not edit anything.
- In **VERIFY_AND_REPAIR**, edit only if separately authorized. In CRM APPLY, changes must remain within the approved implementation plan. If the necessary repair affects an unapproved file, ask the CRM coordinator for revised plan approval.
- Never delete failing tests or change normative expected outputs merely to turn a failure into a pass.
- Verify any repair by rerunning the affected checks plus appropriate regressions.

## Reporting

Write `docs/reports/verification_report.md` unless the invoking coordinator explicitly selects an approved equivalent. Include tests executed; passed, failed, skipped and not-testable counts; exact commands and execution modes; unresolved defects; requirements without demonstrated coverage; environmental limitations; repair attempts and reruns; and final PASS/FAIL/BLOCKED status.

Passing the available suite does **not** demonstrate complete CCP protocol compliance. State scope and evidence limitations explicitly.
