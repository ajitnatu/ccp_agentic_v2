---
name: spec2sdd
description: Create or incrementally update a software design document (SDD) from authoritative requirements, project design guidelines, and an approved change request when applicable. Use for SDD authoring and maintenance, not source-code generation.
---

# Specification to Software Design Document (SDD)

## Responsibility and boundaries

This skill defines **the SDD authoring procedure**, independently of programming language, industry, or project. The project-specific design guidelines define the SDD's engineering conventions and output paths; authoritative specifications define the required behavior. Do **not** substitute this skill for a source-code editing skill.

## Execution modes

- **CREATE**: Produce a new complete SDD from the project's authoritative specifications and design guidelines. Default only when explicitly creating a new SDD and no current SDD is to be preserved.
- **UPDATE**: Make a scoped change to an existing SDD according to an approved CR and implementation plan. Never infer authorization to UPDATE from the mere presence of a CR.
- If the requested mode, applicable project guidelines, authoritative inputs, or output location cannot be established unambiguously, **stop and report the missing information**. Do not silently fall back from UPDATE to CREATE.

## Inputs and outputs

**Both modes**
1. Project guidelines file at the location `guidelines/sdd_guidelines.md`.
2. Read the guidelines before executing CREATE and UPDATE modes.
3. The guidelines shall define:
   - Authoritative specification
   - Engineering constraints
   - Required SDD content
   - Output paths and formats


**UPDATE additionally requires**
- `changes/<CR-ID>/request.md` (approved request and acceptance criteria).
- `changes/<CR-ID>/affected-artifacts.md` (candidate impact inventory).
- `changes/<CR-ID>/code-context.md` if available (supporting context, not design authority).
- `changes/<CR-ID>/implementation-plan.md` (approved SDD modification scope).
- Existing SDD and its linked diagrams/attachments.
- Base Git revision identified by the analysis, to check that the plan is not stale.

**Outputs**
- New or updated SDD in its project-prescribed location, plus synchronized derived formats where required.
- A concise change/completion summary, including changed requirement IDs, evidence, validation results, and unresolved issues. In UPDATE, report this to the coordinator for inclusion in the CR's change summary.

## Rules of authority

1. Normative behavior comes from the authoritative specification(s). Project guidelines define project-approved architectural constraints, conventions, and baseline scope.
2. In UPDATE, the **approved** CR defines the requested change and acceptance conditions; impact reports and code-context manifests are *discovery evidence*, not independent sources of requirements.
3. If a CR conflicts with a mandatory specification or existing non-overridable constraint, **stop and flag the conflict** for resolution. Never invent normative requirements or quietly choose one conflicting instruction.
4. Instructions prescribing creation of a complete document do not authorize a full rewrite during UPDATE. Preserve unrelated content.
5. Do not alter source code, unit tests, test specifications, or original specifications.

## CREATE procedure

1. Read the entire project guidelines and authoritative specification(s). Inventory their relevant sections and note inaccessible content, tables, figures, or ambiguous requirements.
2. Establish the initial feature scope and design constraints from the guidelines; do not extend it based solely on capabilities mentioned in a broader standard.
3. Design all in-scope features and required interfaces, functions, data structures, control flow, state, error handling, and assumptions as prescribed by the guidelines.
4. Give design requirements stable unique identifiers following the project convention. Provide source-section/page references for claims about normative behavior.
5. Create a History section at the beginning of the document to track the changes. The history section shall
contain the date and a short (1-2 sentences) description of change.
6. Generate the complete Markdown SDD at the prescribed path. Produce required derived formats using the available rendering tools; if unable, report the failure explicitly.
7. Validate completeness, internal consistency, cross-references, assumptions, and compliance with project guidelines and authoritative specifications. Correct supported issues and report unresolved ambiguities.

## UPDATE procedure

1. Read the approved CR, analysis outputs, existing SDD, design guidelines, authoritative specification sections, and approved implementation plan. Confirm the plan's baseline Git revision is still valid; if not, stop and request re-analysis.
2. Confirm that the plan expressly approves changes to the SDD and identifies the allowed files/sections. If it does not, return **NO SDD CHANGE** with a reason; do not edit.
3. Trace each affected acceptance criterion to existing design requirement IDs, functions, interfaces, state, diagrams, and cross-references. Consult nearby and dependent sections to avoid local inconsistencies.
4. Propose the minimal changes needed. Separate **files/sections to edit** from **context-only files/sections**. If required edits exceed the approved scope, stop and request an updated plan.
5. Preserve existing requirement IDs for unchanged semantics. Allocate new unique IDs for new requirements; avoid renumbering or repurposing existing IDs. Record any intentionally revised or retired IDs and their rationale.
6. Edit only approved sections, including affected signatures, complete docstrings, data structures, flowcharts, assumptions, references, and traceability entries. Preserve unrelated material and established interface contracts unless explicitly approved.
7. Create a History section at the beginning of the document to track the changes. The history section shall
contain the date and a short (1-2 sentences) description of change.
8. Refresh derived outputs (e.g. PDF) to match the Markdown. Do not claim successful PDF generation without verifying the result.
9. Check the SDD diff against the approved edit scope. Confirm requirement traceability, references, cross-section consistency, and no unintended loss of design detail. Flag conflicts with the authoritative specification.
10. Report updated files/sections and IDs, validation performed, any scope changes needed, and open questions to the coordinator. Do not commit, push, or merge.

## Completion criteria

- The requested mode was honored and the expected SDD exists and is nonempty.
- The document follows all applicable project-specific format and design rules.
- Normative behavior has traceable specification references; assumptions are identified.
- No known critical conflict or unsupported behavior is silently accepted.
- For UPDATE: only authorized SDD files/sections changed, unrelated IDs/content are preserved, and all required derived outputs agree with the Markdown.
- State any validation step not completed. **Fail or report BLOCKED** rather than declaring success if mandatory output generation or checks failed.
