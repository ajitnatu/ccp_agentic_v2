---
name: verify
description: Run a project's full available verification suite, diagnose failures, perform only authorized repairs, rerun checks, and report evidence. Read project-specific verification_guidelines.md for commands and expectations.
---

# Verify an implementation

## Scope

Reusable across projects, languages, and test frameworks. This skill owns verification orchestration and reporting, not the project's specific test commands, implementation design, or test expectations.

## Project configuration

1. Locate and read `guidelines/verification_guidelines.md` from the repository root before running any checks. If this path is absent, do not invent commands or silently choose an unrelated configuration; report BLOCKED and request the project's verified guidelines path.
2. The guidelines must identify the required environment, how to start and stop dependent services (if any), the commands for the full test suite and relevant supplementary checks, the source of expected behavior, and the verification report path.
3. Read repository instructions and relevant approved requirements/design documents. For a CR, additionally read its request, approved implementation plan, and approval/scope constraints. A verification skill does not grant itself permission to edit files.

## Operating modes

- **VERIFY_ONLY** (default): execute checks, inspect failures, and report them. Do not edit product artifacts.
- **VERIFY_AND_REPAIR**: execute checks and attempt bounded corrections only when the caller has explicitly authorized repairs and, in a CR workflow, the specific affected files/sections are within the approved implementation plan. If authorization or scope is unclear, remain in VERIFY_ONLY and report the blocker.

## Procedure

1. **Preflight.** Verify repository root, available executables/dependencies, necessary test data, correct invocation paths/working directories, and any required runtime services. Record the current revision and relevant worktree state when Git is available. If essential prerequisites are absent, report BLOCKED rather than claiming tests ran.
2. **Select checks.** Use the project's verified commands to run the complete available test suite. For an approved CR, also run targeted acceptance checks and required regressions. Use the actual project runner, not an assumed framework such as pytest. Record commands exactly as executed.
3. **Prepare the environment.** Start required services/processes according to the guidelines. Ensure test execution is bounded; capture output and exit status; cleanly stop only the processes started for this verification. Avoid unintentionally starting duplicate services or terminating unrelated user processes.
4. **Execute and record.** Run each check. Capture exit code, observed PASS/FAIL/SKIP/NOT_TESTABLE counts (when available), error output, logs, and environmental limitations. Distinguish an individual test failure from a runner crash or an unexecuted test.
5. **Diagnose.** Investigate failures against approved requirements, specifications, design, and the test specification. Distinguish implementation defects, defective test infrastructure, outdated tests, ambiguous requirements, and environment problems. Do not derive normative expected results merely from current code behavior.
6. **Repair only if authorized.** In VERIFY_AND_REPAIR, propose and apply minimal changes confined to the authorized scope. Do not silently expand the file set or alter approved design/requirements. If the required fix is outside scope, or expected behavior is disputed, record BLOCKED and return control to the coordinator. Do not modify test expectations merely to obtain a pass.
7. **Rerun after repair.** Reexecute the previously failing checks and the applicable regression suite. Repeat the diagnose/repair/rerun cycle up to **three repair attempts** (not three total test executions). Stop earlier on success or if further repair is unjustified or unauthorized. Record every attempt and remaining failures.
8. **Report.** Write the report to the path specified by the project guidelines. In a CR workflow also supply verification evidence for the coordinator's `changes/<CR-ID>/verification-report.md`, without overwriting an existing report or introducing additional files unless authorized. Include:
   - Repository revision, working-tree caveats, environment, commands, and prerequisites
   - Tests/checks executed, results and counts (PASS/FAIL/SKIP/NOT_TESTABLE where applicable)
   - Failure diagnoses and any repair attempts, with changed files and rerun outcomes
   - Requirements or acceptance criteria without demonstrated coverage
   - Tests that could not be run, evidence/log locations, and limitations
   - Overall status: PASS, FAIL, or BLOCKED (never imply PASS from incomplete evidence)
9. **Scope review.** If files were edited, compare the changes with the caller's authorized scope. Report unexpected modifications; do not silently revert pre-existing user work.

## Completion criteria

- All runnable, required checks were attempted using verified project commands, or missing prerequisites are reported.
- Each failure, skipped/unexecutable check, repair attempt, and limitation is documented.
- The required verification report exists and accurately distinguishes PASS, FAIL, and BLOCKED.
- Repairs, if any, were explicitly authorized, bounded, and followed by appropriate reruns.

## Restrictions

- Do not delete, disable, or weaken failing tests to manufacture a pass.
- Do not change expected results without authoritative evidence and appropriate approval.
- Do not modify requirements, designs, tests, production files, or configuration in VERIFY_ONLY mode.
- Do not exceed an approved CR plan or edit unrelated files; escalate scope changes to the coordinator.
- Do not assume one test framework, operating system, process-management tool, or file layout.
- Do not claim full compliance solely because a test suite passes.
- Do not commit, push, merge, or deploy unless separately authorized.
