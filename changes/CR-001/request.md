# Change Request: <CR-001>

## Identification
- **CR ID:** CR-001
- **Title:** Implement command SHORT_UP
- **Type:** feature
- **Requester:** ajit.natu@xyz.com
- **Date:** 2026-12-04
- **Status:** FINAL

## Motivation and existing behavior
The current CCP implementation only supports the UPLOAD (0x04) command. The UPLOAD command
uploads the data beginning from the current MTA0 address pointer. It does not allow the tester
to specify a particular ECU memory address from where the data needs to be uploaded.

## Requested behavior
To allow the tester to request data upload from a specific address, the ECU needs to support the SHORT_UP (0x0F)
command. Refer to the SHORT_UP section 12.9 in the CCP specification.

## Acceptance criteria
1. AC-001:
- The ECU recognizes command SHORT_UP (0x0F) and decodes the request fields correctly.
2. AC-002:
- The ECU reads the requested 1–5 bytes from the memory address supplied in the CRO.
3. AC-003:
- The ECU returns the requested bytes in the CCP response DTO, with the appropriate return code and command counter.
4. AC-004
- Executing SHORT_UP does not change the existing MTA0 pointer.
5. AC-005
- Invalid request sizes, inaccessible addresses, and unsupported address extensions are handled according to the CCP specification and documented project policies.
6. AC-006
- Test cases cover valid requests, boundary values, error handling, and MTA0 preservation.
7. AC-007
- All affected design documents, test specifications, source files, and tests are updated consistently.
8. AC-008
- Existing CCP command behavior remains unchanged and all relevant regression tests pass.

## Normative references and constraints
1. **Reference(s):**
- Consider the CCP specification in spec/ccp211_une.pdf as the authorative ground truth.
