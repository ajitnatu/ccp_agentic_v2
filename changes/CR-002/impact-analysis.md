# Impact Analysis — CR-002 (Implement command DNLOAD_6)

Base: `54f30a6a28f174a12f8774dafbc7c2fdb47c6639` on `cr/CR-002`. Authority: CCP 2.1 (`spec/ccp211_une.pdf`); design authority: SDD (to be updated first); CR intent: `request.md`.

## 1. Rationale

The ECU supports seven commands; `0x23` currently yields `0x30` (unknown command). DNLOAD_6 (CCP §12.7 p.22, optional command per §10 p.13) lets the tester download a fixed block of 6 bytes in one CRO instead of two DNLOADs (max 5 bytes each).

## 2. Normative behavior (from the specification)

| Aspect | CCP statement | Source |
| --- | --- | --- |
| Code / layout | CRO: b0 = `0x23`, b1 = CTR, **b2…b7 = 6 data bytes** (no size field) | §12.7 p.22 |
| Effect | The 6 bytes are copied into memory starting at MTA0; MTA0 is post-incremented by 6 | §12.7 p.22 |
| Positive DTO | `FF`, return code, CTR, b3 = MTA0 extension (after increment), b4..b7 = MTA0 address (after increment) | §12.7 p.22 |
| Example | CTR 0x25, data `10…15`, MTA0 `0x34002000` (ext 2) → DTO `FF 00 25 02 34 00 20 06` | §12.7 p.22 |
| Command table | DNLOAD_6 = 0x23, 25 ms ACK timeout, *optional* | §10 p.13 |
| MTA | MTA0 is used by DNLOAD_6 | §12.5 p.20 |
| Errors | Generic return codes (0x32 parameter out of range, 0x33 access denied) and §16.1 matrix | §11 p.14, §16.1 p.48 |

## 3. Affected requirements and design

* **New** `SW_SDD_37 — ccp_cmd_dnload_6` (IDs 1…36 exist; no renumbering).
* **Revised** (wording/content only): §1 command table and "exactly seven" → eight; ID-range sentence; §2.1 encodings; SW_SDD_1 (+`CCP_CMD_DNLOAD_6`, +fixed-size constant); SW_SDD_3 (MTA0 users); SW_SDD_4; SW_SDD_24 (command table content); SW_SDD_25 (error policy rows); SW_SDD_28 (6 bytes copied); SW_SDD_32/33 ("eight commands", `DNLOAD_6` in `cmds.json`); §6 traceability; AS-10; new AS-26 … AS-30.
* **Unchanged**: SW_SDD_2, 5–23, 26, 27, 29–31, 34–36. In particular SW_SDD_19 (DNLOAD, size 1..5) is unchanged.

## 4. Acceptance-criteria traceability (proposal)

| AC | Realized by | Verified by (provisional IDs, see plan) |
| --- | --- | --- |
| AC-001 recognize 0x23 and decode fields | constant, `CCP_COMMAND_TABLE`, handler reading `cro[2:8]`; tester `DNLOAD_6` definition | `CCP_UT_080` (encoding + response), W13 |
| AC-002 bytes 2…7 written from MTA0 | handler | `CCP_UT_081`, `082`, `083` |
| AC-003 MTA0 post-incremented by 6 | handler | `CCP_UT_080`, `087`, `092` |
| AC-004 invalid sizes, inaccessible addresses, unsupported extensions per CCP/project policy | AS-4 (frame length), AS-8, AS-5/AS-24-style, `ccp_check_memory_access` | `CCP_UT_084`–`088`, `091`, W14 |
| AC-005 test cases: valid, boundaries, errors, MTA0 preservation | new spec §2.10 + executable tests | `CCP_UT_079`–`092`, W13, W14 |
| AC-006 all documents/tests/sources consistent | SDD md+pdf, test spec, src, tests, readmes, verification report | doc review + `verify` run |
| AC-007 no change to existing behavior; regression passes | no edit to existing handlers; table gets one entry | full regression (12 + 78 + new) |

## 5. Ambiguities, gaps and resolutions proposed (for approval)

1. **Spec example inconsistency (§12.7 p.22).** The text says "the size of data is 0x05", but DNLOAD_6 has no size field; the CRO bytes in the same example (`23 25 10 11 12 13 14 15`) and the table show b2 = first data byte. *Resolution:* b2…b7 are data; byte 2 is never interpreted as a length. Documented as an assumption (AS-26).
2. **"Invalid request sizes" (AC-004).** DNLOAD_6 has no size parameter, so a size error is only possible at frame level. CCP states the CRO DLC is always 8 and defines no reaction otherwise; project policy AS-4/SW_SDD_11 discards frames with length ≠ 8 silently (no DTO). *Resolution:* no new code; test it (AS-27 documents that DNLOAD_6 inherits AS-4). `CCP_MAX_BLOCK` (5) does **not** apply (CCP_MAX_BLOCK constrains the variable-size commands).
3. **MTA0 undefined.** CCP is silent. *Resolution:* `0x32`, same as DNLOAD/UPLOAD (AS-8), no state change.
4. **Inaccessible addresses.** All 6 target bytes must be mapped and writable (checked atomically with `ccp_check_memory_access(ext, addr, 6, True)` before any byte is written): unmapped (including extension ≠ 0, past `0xFFFF`, no wrap at 2**32) → `0x32`; mapped but read-only (ROM `0x00–0xFF`, also a block partly overlapping ROM) → `0x33`; `0x32` takes precedence over `0x33` (existing SW_SDD_22 rule). No partial write, MTA0 unchanged.
5. **Unsupported address extension.** MTA0 can only hold a mapped extension because SET_MTA rejects unmapped ones (AS-5); an extension ≠ 0 in MTA0 can occur only by direct state manipulation, so it is covered by a white-box case (W14); black-box shows SET_MTA with extension 1 → `0x32` and subsequent DNLOAD_6 still uses the previous MTA0.
6. **"MTA0 preservation" (AC-005 vs AC-003).** Interpreted as: on every error response MTA0 and memory are preserved; on success MTA0 is advanced by exactly 6 and MTA1 is untouched.
7. **Optional command.** §10 marks DNLOAD_6 optional; implementing it requires no further command (unlike SELECT_CAL_PAGE → GET_ACTIVE_CAL_PAGE).
8. **AC-007 versus the legacy test `CCP_UT_055`.** Code `0x23` is currently used there as a sample *unsupported* code (expects `0x30`). That behavior intentionally ends with this CR (it is the CR's purpose), so `CCP_UT_055` must change (replace `0x23` by another unsupported code, e.g. `0x22` PROGRAM_6, which is also optional and unsupported). This is an expected, evidence-backed baseline change under `verification_guidelines.md` ("identify baseline tests whose expected behavior legitimately changed"). All other existing behavior remains unchanged.

## 6. Decisions requested with the plan approval (recommended option first)

| # | Question | Recommendation |
| --- | --- | --- |
| Q1 | MTA0 undefined → ? | `0x32` (consistent with AS-8) |
| Q2 | Error precedence and atomicity | one `ccp_check_memory_access(ext, addr, 6, True)`; `0x32` before `0x33`; all-or-nothing |
| Q3 | Implementation structure | Standalone `ccp_cmd_dnload_6` (≈12 lines), leave `ccp_cmd_dnload` untouched (lowest regression risk). Alternative: extract a shared helper used by both — rejected (touches proven DNLOAD, AC-007 risk). |
| Q4 | Replacement code in `CCP_UT_055` | `0x22` (PROGRAM_6) |
| Q5 | Optional items | Include: constant `CCP_DNLOAD6_SIZE = 6`, `cmds.json` sequence `block_download_6`, tester docstring, readmes, white-box W13/W14 |
| Q6 | Refresh `docs/reports/verification_report.md` and regenerate the SDD PDF | Yes (as in CR-001) |
| Q7 | Meaning of "MTA0 preservation" | As in §5.6 |

## 7. Risks and compatibility

| Risk | Likelihood / impact | Mitigation |
| --- | --- | --- |
| Byte-2-as-size copy/paste from DNLOAD | Medium / High | Spec-derived tests with first data byte values `00`, `06`, `FF`; code review against §12.7 |
| Off-by-one in 6-byte boundary checks (`0xFFFA` ok, `0xFFFB` fail; ROM/RAM boundary) | Medium / Medium | Explicit boundary cases |
| Partial write on error | Low / High | check-before-write; test via UPLOAD after failed request |
| Regression of other commands | Low / High | No edit of existing handlers; full suite on both backends + white-box |
| `CCP_UT_055` change perceived as "weakening a test" | Low / Medium | Documented as legitimate expectation change, same number of checked codes, tied to AC-001 |
| Doc/PDF drift | Medium / Low | Update order SDD → code → test spec → tests; PDF regenerated and text-checked |
| Compatibility: testers that previously got `0x30` for `0x23` now get a data write | Intended | Mention in SDD history |
| 25 ms timeout | Low | Same O(1) design, not host-verifiable (AS-15) |

## 8. Alternatives considered

* Shared helper for DNLOAD/DNLOAD_6 (rejected, Q3).
* Implementing via two internal 3-byte writes (rejected: not atomic).
* Sending `0x32` vs `0x33` for read-only writes: `0x33` retained per §16.1 "write attempt to ROM" and existing DNLOAD policy.
