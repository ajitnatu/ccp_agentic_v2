# CCP ECU Unit Test Design Guidelines

## Purpose

These are **project-specific engineering guidelines** for the generic `spec2tests` skill. They describe the CCP ECU's test requirements, reference documents, test architecture, and output locations. The skill itself controls CREATE versus UPDATE sequencing, review, authorization, and validation; this document does not redefine those workflows.

## Authoritative references and input paths

- CCP 2.1 normative protocol specification: `spec/ccp211_une.pdf`.
- Approved ECU software design document (SDD): `docs/sdd/CCP_sdd_ecu_python.md`.
- Existing implementation and host-test infrastructure, for **executable test implementation only**, as applicable: `src/` and `test/`.
- In UPDATE mode, the approved CR and implementation plan under `changes/<CR-ID>/` define the *requested project change and permitted scope*, subject to the normative CCP protocol requirements.

**Source-of-authority policy:** For CCP protocol behavior, use the standard; for the ECU's supported subset and software interfaces, use the approved SDD; for additional approved project requirements, use the CR. Treat source code, existing tests, harness behavior, and previous reports as engineering evidence, **not authority for expected protocol results**. Flag conflicts rather than silently adapting expected outcomes to buggy behavior.

## Domain background and supported scope

CCP is a command-response protocol. A diagnostic tester (master) issues Command Receive Objects (CROs) and the ECU (slave) responds using Data Transfer Objects (DTOs). The SDD determines which CCP commands the ECU supports; do not write required-success tests for commands outside that approved scope. Test unsupported-command handling where specified by the SDD/standard.

For the initial design baseline, the intended command set is CONNECT, GET_CCP_VERSION, SET_MTA, DNLOAD, UPLOAD, and DISCONNECT, **provided the current approved SDD confirms that scope**. In UPDATE, an approved CR and revised SDD may add, remove, or alter the supported scope. Do not treat the initial list as an immutable restriction.

## Unit test specification requirements

- Canonical unit-test specification output: `docs/unittest_spec/ccp_unittests.md`.
- Base the specification's expected behavior on `spec/ccp211_une.pdf` and `docs/sdd/CCP_sdd_ecu_python.md` and, for UPDATE, the approved CR. Do **not** consult implementation source code to determine expected results while authoring the specification.
- Cover all authorized functionality within the SDD, considering command encodings and response bytes, state/precondition rules, success, failures, boundary cases, invalid length or values, negative responses, state transitions, and interactions between supported commands where relevant.
- Each test case should have a stable unique ID (for example `CCP_UT_001`), title, mapped `SW_SDD_xxx` identifier(s), applicable CCP specification reference(s), applicable CR acceptance criterion(s) in UPDATE, setup/preconditions, stimulus/input frame(s), expected DTO/state/output, and teardown/cleanup.
- Specify deterministic expected values wherever defined; explicitly mark undefined or implementation-dependent behavior and the applicable assumption rather than inventing responses.
- Keep unit-test **specification** independent of the test code; reviewing `src/` to integrate runnable tests is permitted only after the test spec has been independently reviewed.

## Executable test environment

- The ECU-side implementation and the diagnostic tester operate as separate Python processes on a Linux/Windows host for host testing.
- Existing `src/ccp_tester.py` simulates the CCP tester and supports only commands in the approved SDD. It accepts a JSON command configuration on the command line, per its documented interface.
- The original test environment uses UDP datagrams on the loopback interface between tester and ECU through the host-side CAN/IPC adapters. Verify the **current** implementation's interface and avoid inventing API calls or packet schemas; report deviations from these requirements.
- The source-side sample command definitions are in `src/cmds.json` when present.
- Executable test directory: `test/`.
- Unit-test runner module: `test/ccp_ut.py`.
- Unit-test command/fixture definitions: `test/ccp_unittests.json` (canonical; do not create a second conflicting `unittests.json`).
- Test run documentation: `test/readme.md` (may document Windows and Linux execution).
- The runner must accept the test JSON file as a command-line parameter. Derive the precise CLI syntax from the runner's actual implementation; do not fabricate options.
- Each unit test must initialize its own conditions and clean up afterward so that running tests independently or in a changed order does not alter expected outcomes.
- Print the test name/identifier and `PASS` or `FAIL` for each executed test; report errors and useful diagnostics without masking failures.
- Retain the project's existing test runner and framework unless an approved CR explicitly changes them. Do not assume pytest or rewrite the harness solely for convenience.

## CREATE output expectations

When CREATE is authorized, produce and review `docs/unittest_spec/ccp_unittests.md` **first**; then develop executable tests in `test/` from that reviewed specification. Create or extend `test/ccp_ut.py`, `test/ccp_unittests.json`, and `test/readme.md` as needed, while respecting any pre-existing implementation and avoiding unapproved overwrites.

The initial test specification may need to analyze all relevant sections of the 52-page CCP document and the complete approved SDD to ensure coverage; do not infer that every CCP feature is required when the SDD authorizes only a subset.

## UPDATE design expectations

For an explicitly approved CR:

- Preserve unrelated test-specification cases, identifiers, test scripts, and fixture data.
- Change only approved impacted parts of `docs/unittest_spec/ccp_unittests.md` and corresponding tests under `test/`.
- New tests must reflect approved revised design behavior and have traceability to CR acceptance criteria.
- Tests with changed expected outcomes require normative or approved-design evidence; never change an assertion merely because it fails on the current code.
- Maintain backward-compatibility and regression cases for unaffected CCP commands.
- Use the existing runner, `ccp_tester`, loopback transport, and harness where possible; propose any broader change as a scope expansion rather than quietly modifying `src/`.

## Review and verification expectations

- Compare the test specification with CCP protocol rules and the authorized SDD scope.
- Check that expected CRO/DTO bytes, state assumptions, error behavior, and test cleanup are internally consistent.
- Confirm that every implemented test maps to a specification case and that case-to-requirement traceability is documented.
- Run syntax/import checks and the supported test-runner commands where feasible; report actual results, skipped cases, environmental limitations, and regressions.
- Unit tests may expose production defects. **Do not patch production source code in this skill**; report findings to the coordinator or responsible implementation skill.

## Output inventory

| Artifact | Canonical path |
| --- | --- |
| Reviewed test case specification | `docs/unittest_spec/ccp_unittests.md` |
| Python test runner | `test/ccp_ut.py` |
| Test command data | `test/ccp_unittests.json` |
| Host test instructions | `test/readme.md` |

Other helper files may be produced under `test/` if required and authorized. CR-specific analysis, traceability, or verification reports go under `changes/<CR-ID>/` when instructed by the coordinator.
