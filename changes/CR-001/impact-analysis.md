# Impact Analysis — CR-001 (Implement command SHORT_UP)

Base: `0cad8d49a5465811a374710d0a60c11df4c46f18`, branch `cr/CR-001`. Evidence base: `affected-artifacts.md`, `code-context.md`. Authority: CCP spec (`spec/ccp211_une.pdf`) > approved SDD > CR.

## 1. Rationale

UPLOAD (0x04) reads from the current MTA0, which forces a SET_MTA round trip per location and moves MTA0. CCP §12.9 (p.24) defines SHORT_UP (0x0F, listed as *optional* in §10 p.13) to read 1–5 bytes from an address given in the CRO, with MTA0 **unchanged**. Today an 0x0F CRO gets CRM `0x30` (unknown command) via `ccp_dispatch` because `CCP_COMMAND_TABLE` has no entry.

## 2. Normative behavior (from the specification)

| Item | Spec source | Design consequence |
| --- | --- | --- |
| CRO: byte0 = 0x0F, byte1 = CTR, byte2 = size (1…5), byte3 = address extension, bytes4–7 = address (unsigned long) | §12.9 p.24 | Decode `size=cro[2]`, `ext=cro[3]`, `addr=` 4 bytes; byte order big-endian (SDD AS-2, spec example `0x12345678` → `12 34 56 78`) |
| Data copied "starting at source address" into DTO data field; MTA0 remains unchanged | §12.9 p.24 | DTO `FF 00 CTR d0…d(size-1)`; unused bytes 0x00 (AS-12); no write to `ccp_mta` |
| DTO: byte0 0xFF, byte1 return code, byte2 CTR, bytes 3–7 data | §12.9, §7.2.2 | `ccp_build_crm(err, cro[1], data)` |
| Error matrix: SHORT_UP — 0x32 for "Block size > 5, illegal base addr./addr. ext."; 0x33 for "Upload of classified data" | §16.1 p.48 | size∉1..5, unmapped address range, ext≠mapped → 0x32; 0x33 only for classified memory |
| Optional command; slave answers only when connected | §10 p.13, §12.1 p.15 | Handled by existing `ccp_dispatch` rules 2–3 (no change) |

## 3. Affected requirements and design (SDD)

New: `SW_SDD_36 — ccp_cmd_short_up` (handler contract, check order, no state change). Next free ID chosen to avoid renumbering (SDD rule); note that 30–35 are host-support IDs, so production IDs are no longer contiguous (document in the SDD preamble).
Changed (additive wording): §1 supported-command table and "exactly six" sentence; §2.1 encoding table (+SHORT_UP row); SW_SDD_1 (+`CCP_CMD_SHORT_UP = 0x0F`); SW_SDD_3 (clarify MTA0 is not used by SHORT_UP); SW_SDD_24 (table content, now seven); SW_SDD_25 (rows for SHORT_UP errors/no MTA change); SW_SDD_32/33 (tester/`cmds.json` define seven commands); §6 traceability row; AS-10 (scope now seven commands) and new assumptions (see §6). History entry. Derived PDF regenerated.
Unchanged: SW_SDD_2, 4–15, 17–23, 26–31, 34–35 (SW_SDD_14 rule 5 stays valid; `ccp_check_memory_access` is reused with `write=False`).

## 4. Acceptance-criteria mapping

| AC | Design element | Verification |
| --- | --- | --- |
| AC-001 decode | SW_SDD_36, SW_SDD_24, SW_SDD_1 | SHORT_UP CRO encoded from `cmds.json`; valid request answered (not 0x30) |
| AC-002 read 1–5 bytes from address | SW_SDD_36 + SW_SDD_22 | sizes 1–5, content equals previously downloaded bytes, ROM readable, ROM/RAM boundary |
| AC-003 DTO/return code/CTR | SW_SDD_36, SW_SDD_15 | `FF 00 CTR data…`; CTR boundary 00/FF |
| AC-004 MTA0 unchanged | SW_SDD_36 (no state change) | MTA0 defined: subsequent UPLOAD/DNLOAD continue at old MTA0; MTA0 undefined: stays undefined; also after error responses; white-box: `ccp_mta`/`ccp_memory` identical before/after |
| AC-005 error handling | SW_SDD_36, 25, 22, AS-7/8/11 | size 0/6/255 → 0x32; unmapped/over-the-end/wrap address → 0x32; ext≠0 → 0x32; (0x33 see Q5) |
| AC-006 test coverage | unit-test spec §2.9 (new) | valid, boundary, error, MTA0-preservation cases |
| AC-007 consistency | SDD, PDF, test spec, source, tests, readmes | consistency review at APPLY (`verify`) |
| AC-008 regression | all existing cases | full baseline (62 + 11) re-run; only `CCP_UT_055` expectation changes (legitimately, see §5) |

## 5. Risks and compatibility

| # | Risk | Mitigation |
| --- | --- | --- |
| R1 | `CCP_UT_055` expects `0x30` for 0x0F; will fail after the change | Update spec case and JSON together with normative evidence (§10 p.13, §12.9 p.24, CR AC-008); keep the other unsupported codes (`00,05,06,23,FF`) and add another still-unsupported optional code (proposal `0x11` SELECT_CAL_PAGE). Do not weaken: no test removed |
| R2 | Handler accidentally copies UPLOAD and post-increments MTA0 or requires MTA0 | Spec-derived tests for MTA0 defined/undefined; code review against §12.9 |
| R3 | Out-of-range slice on `ccp_memory` silently returns fewer bytes | Always call `ccp_check_memory_access` before slicing (existing pattern); unit tests for past-end and wrap |
| R4 | Address wrap at 2³² (`0xFFFFFFFF`, size 2) | Per-byte map lookup uses unbounded Python ints → unmapped → 0x32; test included |
| R5 | SDD ID numbering / "exactly six" strings left inconsistent | Checklist of all occurrences in `affected-artifacts.md`; consistency check at APPLY |
| R6 | PDF regeneration depends on Edge + `markdown` | Both present at analysis time; verify non-empty PDF and updated text; report if not possible (BLOCKED for that item only) |
| R7 | Compatibility | Additive only; wire format of existing commands, `ccp_ecu` public interface, HAL contract, ports unchanged; a peer that relied on `0x30` for 0x0F would now see a positive answer (the intended change) |
| R8 | Stale `verification_report.md` | See Q4 |

Timing (SW_SDD_28): O(1), ≤5 bytes — no change.

## 6. Ambiguities, assumptions proposed and open questions

Proposed new SDD assumptions (to be recorded as AS-22…; not normative CCP):
* **AS-22** SHORT_UP does not require, read, or modify MTA0/MTA1; it works while MTA0 is undefined. (Spec: "MTA0 pointer remains unchanged".)
* **AS-23** Size outside 1…5 (including 0) → 0x32, same policy as UPLOAD/DNLOAD (AS-7; §16.1 "Block size > 5").
* **AS-24** The whole range `addr … addr+size-1` must be mapped for the given extension; otherwise 0x32 (no partial reply). Read-only memory is readable (AS-11). No wrap-around at 2³².
* **AS-25** This ECU has no classified (read-protected) memory, so 0x33 is not generated for SHORT_UP; if `CCP_MEM_MAP` ever gets protected regions, a read-protection attribute would be needed.

Open questions for the approver:
* **Q1** Use `SW_SDD_36` for the new handler (recommended) — or another ID?
* **Q2** `CCP_UT_055`: replace `0F` by `11` (SELECT_CAL_PAGE, also optional/unsupported) so the test still covers six unsupported codes (recommended)?
* **Q3** Add a *new* tester-encoding case for the §12.9 example (recommended, keeps `CCP_UT_061` byte-identical) vs. extending `CCP_UT_061`?
* **Q4** Should `docs/reports/verification_report.md` be refreshed by the `verify` skill during APPLY (verification guidelines say it is written there) in addition to `changes/CR-001/verification-report.md`? It is currently stale w.r.t. this CR.
* **Q5** Confirm that 0x33 is not applicable (no classified memory). Alternative (not recommended): add a protected region to `CCP_MEM_MAP` — a design change outside this CR's stated scope.
* **Q6** Optional extras: add a `short_upload` sequence to `cmds.json`; update the two docstring lines in `src/ccp_tester.py`; add white-box test `CCP_UT_W12`. Recommended: yes to all three (small, in line with AC-007).

## 7. Alternatives considered

1. Implement SHORT_UP by internally calling `SET_MTA`+`UPLOAD` and restoring MTA0 — rejected (needless state juggling, risk of leaving MTA0 changed on error).
2. Share a helper between UPLOAD and SHORT_UP — rejected for this CR (would modify the stable UPLOAD handler; AC-008).
3. Use raw frames only in tests, skipping `cmds.json` — rejected (AC-006/007: tester/command definition must stay consistent with supported commands).

## 8. Gaps

No contradiction between CR and specification was found. The CR says "unsupported address extensions … handled according to … documented project policies": the policy is AS-5/SET_MTA behavior (extension ≠ 0 unmapped → 0x32); it will be recorded for SHORT_UP in SW_SDD_36/AS-24.
