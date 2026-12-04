
# CCP Project Instructions

This repository implements the ECU side of the
CAN Calibration Protocol (CCP) in Python.

## Authoritative inputs

- Protocol specification: spec/ccp211_une.pdf
- SDD generation prompt: steps/spec2sdd_ecu_python.md
- Unit test specification prompt: steps/unittests_ecu_python.md
- Code generation prompt: steps/sdd2code_ecu_python.md

## Project conventions

- Generated software design: docs/sdd/
- Generated unit test specification: docs/unittest_spec/
- ECU implementation: src/
- Executable Python tests: test/
- Verification results: docs/reports/

## Engineering rules

1. Treat the CCP specification as authoritative for protocol behavior.
2. Do not invent protocol requirements.
3. Preserve requirement and section references.
4. Resolve specification ambiguities explicitly.
5. Keep design, code, and tests consistent.
6. Write maintainable Python code.
7. Use pytest for executable unit tests, unless an existing prompt specifies otherwise.
8. Do not claim a test passed unless it was run.
9. Do not silently remove or weaken failing tests.
10. Do not commit, push, or create PRs.

## Traceability

Where practical, preserve mappings between:
- CCP specification requirements
- SDD design elements
- Unit test specification cases
- Implemented Python modules
- Executable tests
