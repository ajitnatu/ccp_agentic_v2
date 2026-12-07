# Change Request: <CR-002>

## Identification
- **CR ID:** CR-002
- **Title:** Implement command DNLOAD_6
- **Type:** feature
- **Requester:** ajit.natu@xyz.com
- **Date:** 2026-12-07
- **Status:** FINAL

## Motivation and existing behavior
The current CCP implementation does not support the DNLOAD_6 command to transfer
a data packet of fixed length of 6 bytes to the ECU.

## Requested behavior
To allow the tester to send a data packet of length 6 bytes, the ECU needs to support the DNLOAD_6 (0x23)
command. Refer to the DNLOAD_6 section 12.7 in the CCP specification.

## Acceptance criteria
1. AC-001:
- The ECU recognizes command DNLOAD_6 (0x23) and decodes the request fields correctly.
2. AC-002:
- The ECU reads the bytes from index 2-7 in the CRO. The ECU writes these bytes in memory beginning
from the current value of SET_MTA0.
3. AC-003:
The MTA0 pointer is post-incremented after the download.
4. AC-004
- Invalid request sizes, inaccessible addresses, and unsupported address extensions are handled according to the CCP specification and documented project policies.
5. AC-005
- Test cases cover valid requests, boundary values, error handling, and MTA0 preservation.
6. AC-006
- All affected design documents, test specifications, source files, and tests are updated consistently.
7. AC-007
- Existing CCP command behavior remains unchanged and all relevant regression tests pass.

## Normative references and constraints
1. **Reference(s):**
- Consider the CCP specification in spec/ccp211_une.pdf as the authorative ground truth.
