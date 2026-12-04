---
name: sdd2code
description: Create or incrementally update implementation source code from an approved software design document (SDD), following project-specific code design guidelines and an approved change plan when applicable.
---

# SDD to implementation code

## Purpose and separation of concerns

This skill defines a reusable **execution procedure** for implementing software from an SDD. It must not embed project-specific protocols, languages, module names, paths, or architectural assumptions.

Project-specific details belong in the repository's code design guidelines, conventionally located at `guidelines/codegen_guidelines.md`. Read that file before selecting files or tools. The guidelines must identify the approved SDD, authoritative specifications, target language/environment, output locations, architecture constraints, testing strategy, and any project-specific deliverables. If the guidelines are absent or insufficient, report the missing configuration rather than inventing it.

An authoritative specification defines normative behavior; an approved SDD defines the intended implementation; an approved change request (CR) defines the authorized change scope. Code-context and impact reports supply evidence, not independent authority to change requirements.

## Modes

- **CREATE**: generate an initial implementation from the approved SDD. Use when explicitly requested or when an orchestrator explicitly selects CREATE. Never silently overwrite existing implementation files.
- **UPDATE**: incrementally modify existing implementation files for an explicitly authorized CR. Use only when the user or orchestrator selects UPDATE/APPLY and identifies the CR and approved implementation plan. The presence of a CR file alone is not authorization.
- If the mode is ambiguous, do not modify product files; report the ambiguity.

## Common initialization (both modes)

1. Read `guidelines/codegen_guidelines.md` and resolve all project-specific paths and requirements from it. This path is a reusable repository convention, not a hardcoded project identity.
2. Read the approved SDD and relevant authoritative specifications referenced by the guidelines. Resolve contradictory requirements explicitly; do not silently substitute one for another.
3. Inspect the repository layout, build/test commands, existing implementation conventions, and applicable repository instructions. Establish the base Git revision and note pre-existing uncommitted changes. Do not overwrite or revert user changes.
4. Identify the expected outputs and relevant verification commands from the guidelines. If required resources or tools are unavailable, record the limitation.

## CREATE procedure

1. Confirm the intended initial output paths and check whether any already exist. If an output exists, do not overwrite it without explicit authorization.
2. Derive a component/file plan from the approved SDD and project guidelines. Trace important functions, interfaces, state, and error handling to SDD requirements.
3. Implement the required product code and any **explicitly assigned** supporting artifacts from the guidelines. Follow existing project structure and coding conventions. Do not generate unrelated artifacts or assume ownership of unit tests if another skill owns them.
4. Implement required failure paths and input validation, not only successful scenarios. Do not fabricate unsupported protocol or platform behavior.
5. Run available syntax, import, static, build, and targeted execution checks as applicable. Correct implementation defects, without changing the SDD merely to make the code pass.
6. Review coverage against the SDD, referenced specification, and project-specific completion requirements. Record unresolved deviations and verification gaps.

## UPDATE procedure

1. Read the identified `changes/<CR-ID>/request.md` and the approved `implementation-plan.md`; read `affected-artifacts.md` and `code-context.md` where provided. Resolve actual paths through the coordinator/project conventions. Confirm explicit authorization to APPLY and ensure the plan is for the current relevant repository revision; if stale, require re-analysis.
2. Check that the design changes needed for this CR are already reflected in the approved SDD, or report a blocked dependency. Do not independently rewrite the SDD.
3. Inspect the existing implementation and the relevant code-context symbols, callers, dependencies, state transitions, and regression tests. Independently validate the context report; it may be incomplete or stale.
4. Establish an **approved edit set** from the implementation plan. Distinguish files requiring changes from files needed solely for understanding. If an additional edit is necessary, stop and request a plan/scope update before modifying that file.
5. Make the smallest coherent changes needed to meet the CR and updated SDD. Preserve unrelated behavior, interfaces, identifiers, and formatting. Avoid wholesale regeneration and unrelated refactoring.
6. Update implementation-owned supporting artifacts only when explicitly within the approved edit set. Do not change test specifications or product requirements owned by other stages.
7. Run CR-specific checks plus relevant regression, syntax/import/build checks defined by the project; do not claim a test passed unless executed. Review diffs for unintended changes and ensure changed paths remain within the approved set.
8. Record modified files, requirements/acceptance-criterion traceability, commands/results, deviations, and unresolved risks for the coordinator's change summary and verification report. The verification stage remains the final authority for overall CR acceptance.

## Completion criteria

### CREATE

- Expected source files exist and correspond to the SDD.
- Syntax/import/build checks that are available have run; failures and unavailable checks are reported.
- Significant SDD requirements are implemented or explicitly reported as unresolved.
- No unapproved existing files were overwritten.
- Review the generated code to ensure that it aligns with the approved SDD, adheres to project-specific guidelines, and does not introduce unintended changes.

### UPDATE

- Only approved implementation files were intentionally changed.
- Changes are traceable to approved CR acceptance criteria and revised SDD content.
- Applicable targeted and regression checks were run or clearly reported as blocked.
- The final diff is reviewed and any unapproved scope expansion is reported, not silently applied.
- The review should include verification against the approved SDD changes, adherence to project-specific guidelines, and confirmation that no unintended changes have been introduced.

## Restrictions

- Never modify authoritative specifications, approved CR text, or the SDD as a workaround for implementation difficulty.
- Never infer permission to edit from analysis reports alone.
- Do not silently drop compatibility behavior, remove existing tests, or broaden the change scope.
- Do not claim correctness, safety, or standard compliance without supporting evidence.
- Do not commit, push, merge, or deploy unless separately authorized.
