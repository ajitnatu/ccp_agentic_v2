# CCP ECU code design guidelines

> Repository-specific engineering instructions for the generic `sdd2code` skill. Install this file as `sdd/code_design_guidelines.md` so the generic skill can discover it without knowing the project name. This document contains no agent execution loop; CREATE and UPDATE procedures belong to `SKILL.md`.

## 1. Authoritative inputs and project paths

- **Protocol specification:** `spec/ccp211_une.pdf` — CAN Calibration Protocol (CCP) v2.1, normative authority for CRO/DTO encoding and protocol behavior.
- **Approved SDD:** `docs/sdd/CCP_sdd_ecu_python.md` — intended ECU-side design, including `SW_SDD_xxx` requirements, Python interfaces, state and flowcharts.
- **Target language:** Python 3, using a standard Python installation and standard library where practicable.
- **Implementation directory:** `src/`.
- **CR inputs for UPDATE:** `changes/<CR-ID>/request.md`, `affected-artifacts.md`, `code-context.md`, and the approved `implementation-plan.md`.
- **Other repository instructions:** Follow applicable repository-level instructions where consistent with the authoritative specification, approved SDD, and approved CR.

The original skill referred to `docs/sdd/ccp_ecu_sdd.md`; use `docs/sdd/CCP_sdd_ecu_python.md` instead, which is the intended output of the refactored `spec2sdd` stage. If actual project paths differ, correct this configuration rather than inventing files.

## 2. CCP background and scope

CCP is a command-response protocol in which a tester (master) issues Command Receive Objects (CROs) and an ECU (slave) responds using Data Transfer Objects (DTOs). The ECU supports calibration writes and measurement reads as specified by the approved SDD.

The initial CREATE command set comes from the approved SDD; the SDD's original baseline includes `CONNECT`, `GET_CCP_VERSION`, `SET_MTA`, `DNLOAD`, `UPLOAD`, and `DISCONNECT`. Do not implement other CCP commands unless a revised, approved SDD requires them. In UPDATE, an approved CR and revised SDD may explicitly extend this baseline; do not treat the original six commands as an immutable protocol limitation.

## 3. ECU execution environment and interfaces

- The production ECU-side component is a Python module named `ccp_ecu` (`src/ccp_ecu.py`, unless the approved SDD requires a different layout).
- The CCP component may execute within a microcontroller-oriented background loop. It must not require host-only test infrastructure for its production behavior.
- The low-level CAN interface is supplied by a separate `can_hal` module. Import and use the exact `hal_can_read` and `hal_can_write` signatures and semantics defined in the approved SDD; do not change them implicitly.
- The ECU-side implementation must remain portable between its intended target environment and Linux/Windows host testing within the constraints specified by the approved SDD.
- Use standard Python 3 syntax and preserve SDD-specified interfaces, state variables, error paths, and return values.

**Environment ambiguity from original instructions:** The original prompt described a “bash shell on a micro-controller.” A shell is not inherently required for the ECU code; treat shell/host operation as an execution/test harness concern, and defer to the approved SDD on MCU scheduling and platform requirements. If the real target uses a specific Python runtime, report unsupported features instead of assuming they are available.

## 4. Host tester and IPC architecture (CREATE baseline)

When the initial approved SDD and project deliverables call for a host-based test harness, provide the following components in `src/`:

1. `ccp_ecu.py`: ECU-side CCP module.
2. `ccp_tester.py`: tester/master simulator implementing only the CCP commands supported by the approved SDD.
3. `can_hal.py`: host-test implementation of the specified CAN HAL functions. Keep the host simulation clearly separated from any production CAN driver.
4. `ccp_ipc.py`: IPC implementation connecting the simulated tester and ECU; document the rationale for choosing the IPC mechanism in the file. The original prompt deliberately left IPC selection open; do not invent a mandatory mechanism.
5. `cmds.json`: sample command definitions and parameters to be supplied by a user to `ccp_tester` as a command-line argument. Define and document the chosen JSON structure.
6. `readme.md` (or the established repository README location): instructions to run tester and ECU as separate Python processes on a Windows host and, where supported, Linux.

The tester must offer a minimal shell/terminal interface to select a command by name or identifier, populate its parameters from the JSON input, send it over the IPC, and display the ECU response. The tester and ECU are separate executable processes in the host test setup. The IPC-backed HAL must implement the SDD's `hal_can_read`/`hal_can_write` behavior.

**Ownership boundary:** `sdd2code` owns the implementation and the above harness code only when assigned by the approved project guidelines or implementation plan. Formal unit-test cases, test specifications, and regression acceptance are governed by the corresponding specialized skills, if present; do not overwrite their outputs.

## 5. CREATE expectations

- Build the CCP ECU implementation from the complete approved SDD and the CCP 2.1 specification.
- Preserve the specified CRO/DTO byte encodings, command dispatch, protocol state handling, response semantics, and failure behavior.
- Create the host-test components listed in Section 4 when they are required project deliverables.
- Document file roles, how to start the two host executables, JSON examples, and any IPC assumptions.
- Check consistency among `ccp_ecu`, `can_hal`, `ccp_ipc`, `ccp_tester`, and command definitions.
- Do not replace an existing implementation without explicit authorization; CREATE is intended for an initial version in a clean location.

## 6. UPDATE expectations

- Read the approved CR, the revised/approved SDD, the impact inventory, the code-context manifest, and implementation plan before editing.
- Restrict changes to approved paths and necessary code symbols; use dependencies as context without assuming they need edits.
- When adding or changing a CCP command, assess CRO decoding, command dispatch, command execution, response DTO encoding, state/error handling, tester command support, and `cmds.json` examples as applicable. Not every file needs a modification.
- Preserve unaffected CCP commands, host IPC behavior, public interfaces, and test fixtures.
- Update any affected README/usage instructions only if in the approved change scope.
- If a CR requires changes outside the approved plan, report the gap for impact analysis and approval; do not silently edit additional files.
- Do not automatically regenerate all source files or rebuild the host testing architecture for a small change.

## 7. Verification expectations

For CREATE and UPDATE, verify as applicable:

- Source parses/compiles with the configured Python interpreter (`python -m compileall src` is one possible check; it is not a substitute for tests).
- Imports and entry points work in the configured environment; any unavailable dependencies are reported.
- ECU and tester use matching transport and JSON contracts.
- CCP command implementations and error cases trace to the approved SDD and relevant CCP specification sections.
- In UPDATE, CR acceptance criteria and relevant regressions are checked using the repository's actual test runner; do not assume `pytest` if the project uses a custom test harness.
- Report which checks ran, exact results, unresolved ambiguities, and any unverified protocol behavior. Compliance claims require evidence.

## 8. Source-of-authority and conflict handling

1. The CCP v2.1 specification is authoritative for protocol semantics.
2. The approved SDD is the implementation design baseline.
3. An approved CR may change project scope and require SDD/code updates, but cannot silently redefine normative CCP behavior.
4. The impact analysis and code-context manifest are discovery evidence, not independently binding requirements.

If these conflict, identify the contradictory statements and ask the coordinator to resolve them through the design/change-control process. Do not silently “fix” the specification or SDD to fit existing code.
