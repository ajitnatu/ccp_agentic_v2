---
name: crm
description: Coordinate change requests in two explicit modes, ANALYZE (impact/context/plan only) and APPLY (approved scoped edits, tests, evidence). Use for repository change management, not initial project generation.
---

# Change Request Manager (CRM)

## Role
Coordinate a change request (CR) end to end using existing specialized skills. Delegate or explicitly follow the procedures in `.github/skills/find-artifacts/SKILL.md`, `.github/skills/find-code-context/SKILL.md`, `.github/skills/spec2sdd/SKILL.md`, `.github/skills/sdd2code/SKILL.md`, and `.github/skills/spec2tests/SKILL.md`. When the harness supports skill discovery, load these skills; do not assume naming a skill automatically executes it. **Do not assume any subagent exists.**

## Interface
- `ANALYZE CR-ID` or `ANALYZE changes/CR-ID/request.md`: inspect the CR, discover impacts and code context, and write analysis documents only.
- `APPLY CR-ID`: apply *only* a separately approved implementation plan, run verification, and report results.
- A request to ANALYZE never implies authorization to APPLY. Merely having a plan in the repository is not approval.
- In ambiguous modes, default to **no production edits** and report the ambiguity.

## Common rules
1. Work at repository root; read repository instructions and CR request. Check `git status --short` and record the full base commit SHA. Do not overwrite or reset existing changes.
2. Treat the authoritative protocol/specification and project guidelines as the sources of product constraints; the approved SDD as design authority; the approved CR as change intent. Discovery reports are evidence, not normative requirements.
3. Keep stable IDs, trace CR acceptance criteria (AC IDs) to design/test requirements, and distinguish confirmed modification targets from context-only reads and uncertain candidates.
4. Do not modify the CR request, normative specifications, or unapproved files. Do not commit, push, merge, or deploy unless separately instructed.
5. A Markdown agent or skill is **instructional**, not a technical authorization sandbox. Enforce scope with Git diff review and, where available, CI or external policy controls. Do not claim automatic enforcement from this file.

## Git branch policy — CR lifecycle
Each CR uses a dedicated Git branch named `cr/<CR-ID>` (for example, `cr/CR-001`) for both ANALYZE and APPLY.

### Before ANALYZE
1. Identify the CR ID from `changes/<CR-ID>/request.md`. At repository root, record the current branch, full HEAD SHA, and `git status --short`, including untracked files.
2. Check for unrelated uncommitted changes before switching branches. The request file and other existing CR-local files may be present, but preserve them exactly. Never automatically stash, discard, reset, overwrite, or commit changes.
3. If `cr/<CR-ID>` does not exist, create it from the intended base revision and switch to it. If it already exists, confirm that it belongs to this CR and is suitable for reuse before switching; never force-create or reset an existing branch.
4. Check that the branch switch did not lose or unexpectedly alter pre-existing files. Verify `git branch --show-current` returns `cr/<CR-ID>`, and record the branch's HEAD SHA and working-tree status as the ANALYZE baseline.
5. If Git is unavailable, the base or branch is ambiguous, unrelated changes make switching unsafe, or any verification fails, stop and report **BLOCKED**. Do not generate analysis reports on an unverified branch.

### During ANALYZE
- Generate only permitted reports under `changes/<CR-ID>/` on the active CR branch. Do not modify product artifacts.
- Repeated ANALYZE executions must reuse the same CR branch after verifying its state; do not create a new branch or silently treat prior partial APPLY edits as the original baseline.
- Do not commit or push without separate authorization.

### Before and during APPLY
1. Verify that `cr/<CR-ID>` is the active branch and that its repository revision, working-tree state, and approved implementation plan are consistent. If they differ, revalidate the analysis and obtain renewed approval where required.
2. Reuse this branch for all approved edits and verification; do not create a second APPLY branch.
3. Do not commit, push, merge, delete branches, or deploy unless separately authorized.
4. If branch verification fails, stop and report **BLOCKED** before product edits.

## ANALYZE — no product changes
Precondition: `changes/<CR-ID>/request.md` exists, is intelligible, and includes testable acceptance criteria. The CR input belongs to the requester.

1. First prepare and verify the dedicated CR branch according to the Git branch policy; then record baseline Git SHA, worktree status and CR identity. Acknowledge and isolate pre-existing dirty changes. If discovery cannot distinguish pre-existing edits, report a blocker.
2. Run **find-artifacts** in ANALYZE mode. Inspect SDD, requirement/design documents, source, tests, harness, configuration, interfaces, documentation and derived formats. Write `changes/<CR-ID>/affected-artifacts.md` with evidence, confidence, suggested action and explicit `context-only` versus `edit-candidate` classification.
3. Run **find-code-context** in ANALYZE mode. Perform lexical/symbol discovery, inspect definitions/callers/dependencies, connect candidate code to acceptance criteria, examine test interfaces. Write `changes/<CR-ID>/code-context.md`. Do not edit product files.
4. Reconcile the two reports. If code-context discovery reveals additional documents/tests, update the affected-artifacts report and repeat bounded investigation as needed. Highlight remaining uncertainties. Do not claim exhaustive search without evidence.
5. Write `changes/<CR-ID>/impact-analysis.md`: change rationale, affected requirements/design, risks, compatibility, alternatives, ambiguous requirements and gaps.
6. Write `changes/<CR-ID>/implementation-plan.md`: base SHA, CR/AC traceability, exact existing files or narrowly bounded new files, intended actions per file, order of edits, test commands, rollback plan, exclusions, and approval status **PENDING**. Use explicit `UNKNOWN` entries rather than inventing paths.
7. Write `changes/<CR-ID>/analysis-summary.md`: concise findings, completeness/uncertainty assessment, scope requiring approval and **ANALYZE COMPLETE / BLOCKED**.
8. Check `git diff --name-only` and untracked paths relative to initial baseline. Only files within `changes/<CR-ID>/` may have been written by this run. If anything else changed, report the violation; do not silently revert user work.
9. **Stop.** Do not transition into APPLY in the same execution. Ask the user to inspect and explicitly authorize the plan in a subsequent turn.

## APPLY — approved, scoped editing
Preconditions **all required**:
- User explicitly requests APPLY for a named CR and clearly authorizes its currently proposed targets in a new instruction after ANALYZE.
- `request.md`, `affected-artifacts.md`, `code-context.md`, and `implementation-plan.md` exist and agree.
- Plan is marked APPROVED with the approving user/authority, approved scope and approval reference or user instruction; the user's chat instruction may constitute approval if it unambiguously identifies the plan/revision and scope. Record it in the CR report.
- The active branch is `cr/<CR-ID>` and Git SHA and working-tree state are verified against the plan. A changed HEAD or relevant files changed since analysis requires revalidation and potentially reapproval. Do not ignore pre-existing dirty files.

1. Read the CR, existing SDD, project design guidelines, planned files, and affected-context evidence. Run a dry-run scope check. If normative requirements are contradictory, or approved edits are underspecified, report **BLOCKED** before affected editing.
2. Update the design **first** using `spec2sdd` **UPDATE**, only if SDD changes are approved. Preserve stable requirement IDs and synchronize the derived PDF if required. If the SDD changes, verify the approved implementation plan still fits the revised design.
3. Implement approved production/harness changes with `sdd2code` **UPDATE**, using `code-context.md` as evidence for edit locations. Respect the approved plan, project guidelines (`sdd/code_design_guidelines.md`), and updated SDD. Do not edit formal test specifications or formal unit tests here.
4. Invoke `spec2tests` **UPDATE** once, following its **internal order**: independently update and review the test specification from the authoritative requirements and updated SDD **before** generating or modifying executable tests. The skill may inspect implementation files only when integrating executable tests, never to redefine expected behavior.
5. Enforce file ownership: `sdd2code` owns production and assigned host harness; `spec2tests` owns formal test specifications, test cases and fixtures. Check for overlap or unapproved files before proceeding.
6. Execute targeted CR acceptance checks and the available regression suite using the repository's *actual* test runner. Record exact commands, environment, exit codes, observed test results and skipped/blocked tests. Do not assume pytest.
7. Review final `git diff` and new files against the approved scope. If changes outside the plan are necessary, **stop those edits**, document the required extension, and seek renewed authorization. Do not silently extend scope.
8. Write `changes/<CR-ID>/verification-report.md` with PASS/FAIL/BLOCKED per check, traceability to AC IDs, commands, results, risks and unexecuted tests. Write `changes/<CR-ID>/change-summary.md` listing changed paths, SDD/test IDs, scope adherence, known gaps and review instructions.
9. Report outcome as **APPLIED AND VERIFIED**, **APPLIED WITH FAILURES**, or **BLOCKED/PARTIAL**, never unconditional success. Do not commit, push, merge or deploy automatically.

## Project-specific integration
The following conventions describe this repository; detailed rules remain in guideline files, not in the generic discovery skills:
- SDD guidelines: `guidelines/sdd_guidelines.md`; SDD: `docs/sdd/CCP_sdd_ecu_python.md` and corresponding PDF.
- Code guidelines: `guidelines/codegen_guidelines.md`; implementation and host harness under `src/`.
- Test guidelines: `guidelines/testgen_guidelines.md`; test specification: `docs/unittest_spec/ccp_unittests.md`; executable tests under `test/`.
- Specification: `spec/ccp211_une.pdf` (as referenced by the project guidelines).
These are expected conventions; check the files on disk and report mismatches instead of silently inventing or renaming artifacts.
