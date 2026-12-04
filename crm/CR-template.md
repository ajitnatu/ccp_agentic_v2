# Change Request: <CR-ID>

> Copy this template to `changes/<CR-ID>/request.md` and complete the request **before** invoking CRM ANALYZE. The CR is requester-owned; analysis and implementation reports are generated separately.

## Identification
- **CR ID:** <CR-001>
- **Title:** <brief descriptive name>
- **Type:** <feature / bug fix / behavior change / refactoring / documentation>
- **Requester:** <name or role>
- **Date:** <YYYY-MM-DD>
- **Status:** DRAFT

## Motivation and existing behavior
<What is the current observed behavior or problem? Give observable examples where possible.>

## Requested behavior
<Describe desired observable behavior, interfaces, and state transitions. Avoid prescribing implementation files unless necessary.>

## Acceptance criteria
- **AC-001:** <independently verifiable result, including expected output/error when applicable>
- **AC-002:** <another independently verifiable result>

## Normative references and constraints
- **Reference(s):** <specification/requirements and relevant section numbers, or UNKNOWN>
- **Compatibility constraints:** <APIs, protocol, data formats, backward compatibility>
- **Execution/performance/security constraints:** <if applicable>

## Out of scope and invariants
<Behavior that must remain unchanged, and features explicitly excluded from the CR.>

## Reproduction/examples (optional)
<Inputs, traces, expected responses, previous behavior, examples. Do not include secrets.>

## Dependencies and open questions
<Known dependencies, unresolved requirements and assumptions that need clarification before implementation.>

## Impact hints (optional, unverified)
<Potentially relevant artifacts, if known. These are hints, **not approved edits**; omit for an unbiased discovery experiment.>

## Approval boundary
- **ANALYZE:** May inspect repository and write `changes/<CR-ID>/` analysis reports only.
- **APPLY:** Must be requested explicitly *after* review of an implementation plan. This request.md does **not** authorize implementation or editing of product files.
- **Plan approval:** Recorded separately against the generated `implementation-plan.md`, including the approved scope/revision.
