# Affected Artifacts — CR-001 (Implement command SHORT_UP)

| Item | Value |
| --- | --- |
| CR | CR-001 — Implement command SHORT_UP (0x0F), feature, status FINAL |
| Branch | `cr/CR-001` (created from `master`) |
| Base Git SHA | `0cad8d49a5465811a374710d0a60c11df4c46f18` |
| Worktree at ANALYZE start | clean (`git status --short` empty; `changes/CR-001/request.md` is tracked) |
| Date | 2026-12-06 |
| ANALYZE status | **COMPLETE** (see `analysis-summary.md`); plan approval PENDING |

This report is evidence, not an approved edit plan.

## 1. Search strategy and coverage

* Read CR request, `.github/agents/crm.agent.md`, skills `find-artifacts`, `find-code-context`, `spec2sdd`, `spec2tests`, `sdd2code` (headings), all four `guidelines/*.md`.
* Extracted CCP spec pages 16, 26–28, 51 with `pypdf` (§10 command table p.13, §12.8 UPLOAD p.23, **§12.9 SHORT_UP p.24**, §16.1 error matrix p.48). Printed page = PDF page − 3.
* Lexical searches over `docs/`, `src/`, `test/`, `guidelines/`, `.github/`, `crm/`, `utils/` for: `UPLOAD`, `upload`, `SHORT`, `0x0F`, `"0F"`, `0F`, `six`, `exactly`, `SET_MTA`, `CMD_`, `command`.
* Opened every file that hit, plus complete `src/ccp_ecu.py`, `src/cmds.json`, `test/ccp_ut_wb.py`, relevant parts of `test/ccp_unittests.json`, `test/ccp_ut.py` (symbol list), `src/ccp_tester.py` (first 135 lines + symbol list), SDD §1–§7, unit-test spec §1–§5.
* Baseline regression executed read-only (`PYTHONDONTWRITEBYTECODE=1`): `python test/ccp_ut.py test/ccp_unittests.json` (ipc) 62/62 PASS; `--backend inprocess` 62/62 PASS; `python test/ccp_ut_wb.py` 11/11 OK. Python 3.14.2. Worktree still clean afterwards.
* Limits: PDF text layer of the error matrix (p.48) is partially garbled; binary PDF of the SDD was not inspected (derived artifact, regenerated from the Markdown). `src/can_hal.py` and `src/ccp_ipc.py` were not opened line-by-line (only read through their interfaces in the SDD); see §5.

## 2. Artifact inventory

| Artifact | Category | Classification | Proposed action | Related AC | Evidence / reason | Confidence |
| --- | --- | --- | --- | --- | --- | --- |
| `spec/ccp211_une.pdf` | Normative spec | CONTEXT_ONLY | NONE (immutable) | all | §12.9 p.24 defines SHORT_UP; §10 p.13 lists 0x0F as *optional* command; §16.1 p.48 error matrix: SHORT_UP → 0x33 (classified data), 0x32 (block size > 5, illegal base addr/addr. ext.) | High |
| `docs/sdd/CCP_sdd_ecu_python.md` | SDD | EDIT_CANDIDATE | UPDATE | AC-001..005, AC-007 | §1 "exactly six" (l.15–26); §2.1 encoding table (l.38–47); SW_SDD_1 constants table (l.51–70, command codes row); SW_SDD_3 text "MTA0 is used by DNLOAD and UPLOAD" (l.81); SW_SDD_24 "Exactly the six" (l.350–353); SW_SDD_25 policy table (l.355–370); SW_SDD_32/33 "only the six", "shall define the six" (l.456–478); §6 traceability (l.486–503); AS-10 "only the six commands" (l.518); History (l.3–7). New requirement for the handler needed (next free ID `SW_SDD_36`; IDs 30–35 are host support) | High |
| `docs/sdd/CCP_sdd_ecu_python.pdf` | Derived format | EDIT_CANDIDATE | UPDATE (regenerate from the Markdown) | AC-007 | `.github/skills/spec2sdd` UPDATE step 8 requires refreshing derived PDF; `utils/md2pdf.py` needs `markdown` (installed 3.10.2) and Edge (`C:\Program Files (x86)\Microsoft\Edge\...\msedge.exe` present) | Medium (binary; regeneration must be verified) |
| `src/ccp_ecu.py` | Source | EDIT_CANDIDATE | UPDATE | AC-001..005 | Constants l.20–25 (no `CCP_CMD_SHORT_UP`); `CCP_COMMAND_TABLE` l.259–267 (no 0x0F → falls to 0x30 in `ccp_dispatch` l.270–296); handler pattern `ccp_cmd_upload` l.207–231; `ccp_check_memory_access` l.99–120 reusable; module docstring l.1–6 and comment l.259 name "six" commands | High |
| `src/cmds.json` | Tester command definition | EDIT_CANDIDATE | UPDATE | AC-006 | Only six commands; `SHORT_UP` must be defined so executable tests/tester can encode it by name (params `size` @2, `ext` @3, `address` @4–7 big-endian). SDD SW_SDD_33 requires the file to define all supported commands | High |
| `src/ccp_tester.py` | Harness | EDIT_CANDIDATE (docstring only) | UPDATE (optional, 2 comment lines) | AC-007 | Encoding is data-driven (`load_commands`, `encode_command`, l.35–115): **no logic change**. Module docstring l.3–4 lists the six commands | High (no logic change) |
| `src/readme.md` | Documentation | EDIT_CANDIDATE | UPDATE | AC-007 | l.3 "six commands…", l.56 "Only the six commands above are implemented" | High |
| `src/can_hal.py`, `src/ccp_ipc.py` | Host HAL / IPC | NO_CHANGE | NONE | — | Command-agnostic frame transport (SW_SDD_30/31) | Medium–High (not opened line-by-line) |
| `docs/unittest_spec/ccp_unittests.md` | Test specification | EDIT_CANDIDATE | UPDATE | AC-006, AC-007, AC-008 | History/header counts (l.5–9); macro table (l.17–26); **`CCP_UT_055` (l.120) lists `0F` as an unsupported code expecting `FF 30` — conflicts with CR → must change** (needs normative evidence: §10 p.13, §12.9 p.24, CR); new SHORT_UP section; coverage matrix (l.150–183); §5 open points (l.185–189: "six-command baseline"); CCP_UT_061 text (l.131) lists six encodings (see Q3) | High |
| `test/ccp_unittests.json` | Executable test data | EDIT_CANDIDATE | UPDATE | AC-006, AC-008 | `CCP_UT_055` raw step `[15,2,0,0,0,0,0,0] → 0x30` (l.531) conflicts with CR; new SHORT_UP cases to add (same step schema, `cmd`/`raw`, `expect_cro`) | High |
| `test/ccp_ut_wb.py` | Executable white-box tests | EDIT_CANDIDATE (optional) | UPDATE | AC-004, AC-006 | Existing cases W01–W11 do not touch command handlers; optional W12 (table maps 0x0F; handler leaves `ccp_mta`/`ccp_memory` unchanged) | Medium (optional) |
| `test/ccp_ut.py` | Test runner | CONTEXT_ONLY / NO_CHANGE | NONE | AC-006 | No hard-coded command list; commands come from `--cmds` (default `src/cmds.json`); `raw` steps pass any code | High |
| `test/readme.md` | Documentation | EDIT_CANDIDATE | UPDATE | AC-007 | l.5, l.10–12 state ranges `CCP_UT_001`–`062`, `CCP_UT_W01`–`W11` | High |
| `docs/reports/verification_report.md` | Report (generated) | UNCERTAIN | INVESTIGATE (decision Q4) | AC-007, AC-008 | Describes the 62+11 baseline and "six-command baseline" (l.1, l.51); verification guidelines say `verify` rewrites it; CRM writes `changes/CR-001/verification-report.md` as well | Medium |
| `guidelines/sdd_guidelines.md` (l.69–78), `codegen_guidelines.md` (l.20, §6), `testgen_guidelines.md`, `verification_guidelines.md` | Project guidelines | CONTEXT_ONLY / NO_CHANGE | NONE | — | They already state that an approved CR/SDD may extend the six-command baseline | High |
| `.github/agents/*.md`, `.github/skills/*`, `.github/copilot-instructions.md`, `crm/CR-template.md`, `.vscode/settings.json`, `utils/md2pdf.py` | Tooling / process | CONTEXT_ONLY | NONE (`md2pdf.py` is *run*, not edited) | — | Process definitions; `md2pdf.py` is the PDF regeneration tool | High |

## 3. Cross-artifact dependencies and cascade

CCP §12.9 + CR → SDD (new `SW_SDD_36`, updates to SW_SDD_1/24/25/33, §1, §2.1, §6, AS-10 + new assumptions) → `src/ccp_ecu.py` (+`cmds.json`) → test specification (new cases, change `CCP_UT_055`, coverage matrix) → `test/ccp_unittests.json` (+ optional `ccp_ut_wb.py`) → READMEs / verification evidence. The derived SDD PDF must follow the Markdown.

Hidden coupling: `CCP_UT_055` (raw `0x0F` → `0x30`) is the **only existing test that fails** once SHORT_UP is implemented; its change is legitimate and requires evidence (CCP §10 p.13/§12.9 p.24, CR AC-008 "relevant regression tests pass"). Adding `SHORT_UP` to `cmds.json` does not break `CCP_UT_061` (it exercises only named commands it lists).

## 4. Out-of-scope / context-only confirmations

* No change to MTA, CONNECT/DISCONNECT, DNLOAD, UPLOAD, GET_CCP_VERSION behavior (AC-008).
* No other optional CCP commands (DNLOAD_6, SELECT_CAL_PAGE, …), no memory-map changes, no HAL/IPC changes.
* Normative spec, `request.md`, guidelines, `.github/**` are not edited.

## 5. Unknowns and handoff

* Open decisions Q1–Q6 are listed in `impact-analysis.md` §6 and `implementation-plan.md` §8.
* `can_hal.py`/`ccp_ipc.py` classified NO_CHANGE from design evidence; reading them is cheap if the approver wants confirmation.
* Pre-existing process mismatches (not part of this CR): `crm.agent.md` refers to `.github/skills/spec2tests/SKILL.md` but the file on disk is `.github/skills/spec2tests/spec2tests.md`; `verification_report.md` states `git` was unavailable at first-version time (stale — git 2.45.1 is available now).
