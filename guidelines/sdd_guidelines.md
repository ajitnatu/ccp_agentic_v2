# CCP ECU — Software Design Guidelines

## Purpose and authority

These are **project-specific engineering and SDD content rules** for an ECU-side Python 3 implementation of **CAN Calibration Protocol (CCP) Version 2.1**. The reusable `spec2sdd` skill owns the CREATE/UPDATE workflow, file-edit procedure, validation sequence, and reporting. This document defines what the CCP design must describe.

**Authoritative protocol source:** `spec/ccp211_une.pdf` (52 pages). CCP-standard requirements must be supported by this document; do not introduce protocol behavior from outside references. Approved CRs may modify the *project's implemented subset*, but cannot silently override the CCP standard. Where a CR requests nonstandard behavior, report the conflict for explicit resolution.

**SDD outputs:** `docs/sdd/CCP_sdd_ecu_python.md` (maintained source) and `docs/sdd/CCP_sdd_ecu_python.pdf` (synchronized rendered copy).

## Protocol background

CCP is a command/response protocol over CAN, used by a PC-based calibration/diagnostic **tester (master)** communicating with one or more **ECUs (slaves)**. It supports calibration-parameter writing and measurement-value reading. Commands from the tester are **Command Receive Objects (CROs)**, and ECU responses are **Data Transfer Objects (DTOs)**, with the byte encodings specified by CCP 2.1.

## Execution and build environment

- ECU-side CCP logic is implemented in **Python 3**, using a standard Python 3 interpreter for the project build/test environment.
- The intended runtime architecture is a bare-metal microcontroller: the main program's background loop repeatedly invokes CCP processing functions.
- The CAN HAL is provided by the surrounding platform. Preserve these interface signatures and contracts unless an approved CR explicitly changes the platform contract.

### CAN receive interface

```python
def hal_can_read() -> Tuple[List[int], int]:
    """Read the next available CAN frame from the low-level CAN driver.

    Parameters:
        None.

    Returns:
        Tuple[List[int], int]: (buff, can_id)

        buff (List[int]): At most 8 integers in the range 0..255.
            The list is empty if no CAN frame is pending; otherwise it
            contains only the received frame's data bytes.
        can_id (int): 11-bit CAN identifier in 0x000..0x7FF.

    Notes:
        - Non-blocking; each call consumes at most one frame.
        - Intended to be called repeatedly from the main background loop.
    """
```

### CAN transmit interface

```python
def hal_can_write(buff: List[int], can_id: int) -> bool:
    """Pass a CAN frame to the low-level CAN driver for transmission.

    Parameters:
        buff (List[int]): At most 8 integer bytes (0..255); not modified.
        can_id (int): 11-bit CAN identifier (0x000..0x7FF).

    Returns:
        bool: True if accepted for transmission; False if rejected
        (for example, because the transmit buffer is full). On False,
        no frame was queued and the caller decides whether to retry or drop.

    Notes:
        - Non-blocking.
        - True indicates driver acceptance, not completed bus delivery.
    """
```

**Contract clarification for review:** The previous design prompt described the `hal_can_read()` no-frame case with the phrase `frame_available = False`, but its declared return signature contains only `(buff, can_id)` and defines no `frame_available` value. The design must **not invent a third return value**. Treat `buff == []` as the documented no-frame indication; flag the meaning of `can_id` in that case as unspecified unless authoritative project evidence resolves it.

## Initial supported command scope

The **initial CREATE-mode implementation baseline** supports exactly these six CCP commands:

1. `CONNECT`
2. `GET_CCP_VERSION`
3. `SET_MTA`
4. `DNLOAD`
5. `UPLOAD`
6. `DISCONNECT`

Do not include other CCP commands in the initial SDD merely because they exist in the full CCP standard. In an approved UPDATE, new commands may be added, or existing ones changed, **only within the CR's authorized scope**. Update the documented supported-command inventory accordingly; do not treat the original six-command list as an immutable limit.

## Required SDD content

The SDD shall enable subsequent generation of valid ECU-side Python code and must document:

1. All necessary Python functions, with **signatures and complete docstrings** (parameters, outputs, return values, expected behavior, and relevant failure behavior).
2. Global variables and data structures used to hold protocol state, including types and meaningful capacity/size constraints.
3. Command-reception, CRO parsing/dispatch, response (DTO) construction/transmission, session/state handling, and error processing for **the authorized command set**, to the extent required by CCP 2.1.
4. A **flowchart** describing processing by the background loop and referring consistently to the functions/data structures defined in the SDD.
5. An **Assumptions** section, clearly distinguishing implementation assumptions from normative requirements.
6. Relevant CCP source section/page references and traceability from SDD requirements to underlying protocol requirements where possible.

### SDD identifiers

- Assign each design requirement a stable unique identifier of the form `SW_SDD_xxx`, with a numeric `xxx` (e.g. `SW_SDD_1`, `SW_SDD_2`).
- Do not renumber unchanged requirements during an UPDATE; assign unused IDs for new design requirements.
- Function and data-structure requirements should retain sufficiently complete specifications for downstream code generation and test design.

### Illustrative function requirement

```text
SW_SDD_1
Type: Python function
Signature: def ccp_init() -> bool
Description: Initialize the CCP component and protocol state
             at ECU startup so that CCP communication can begin.
Parameters: None
Returns: bool; True on success, False on failure
```

The actual SDD should supply a **complete Python docstring**, not merely the abbreviated fields above.

### Illustrative state requirement

```text
SW_SDD_2
Type: Global variable
Name: cro_queue: List[List[int]]
Description: Queue of pending CRO messages, with each message
             represented by a list of 8 bytes (0..255).
Size: 16 messages, each 8 bytes
```

These examples reproduce the original prompt's intended style; they are illustrative, **not automatically mandatory implementation choices** unless adopted in the approved design.

## Rules for approved change requests

- Preserve the existing SDD's interface contracts, design identifiers, and structure unless affected by the approved CR.
- For any added/modified CCP command, assess CRO/DTO encoding, command dispatch, state, error/return behavior, related data structures, and the background-loop flowchart.
- Update all directly affected SDD sections and references, but avoid rewriting unrelated sections.
- Retain the CCP 2.1 PDF as the source for normative protocol semantics. Use the approved CR, existing SDD, impact analysis, and code-context manifest to identify **project changes and affected design**, not as independent substitutes for the protocol standard.
- Record assumptions and unresolved conflicts explicitly. A CR contradicting the normative protocol or requiring an unapproved HAL interface change must be escalated rather than silently accommodated.

## SDD review expectations

Verify that all authorized command behavior is covered, function interfaces and protocol state are consistent, the flowchart agrees with the function-level design, specification references are credible, and the Markdown and PDF represent the same SDD revision. Report any missing or ambiguous protocol evidence.
