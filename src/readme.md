# CCP ECU (Python) — source and host test harness

ECU-side implementation of CCP 2.1 for the eight commands CONNECT, GET_CCP_VERSION, SET_MTA, DNLOAD, DNLOAD_6, UPLOAD, SHORT_UP, DISCONNECT. Design: [docs/sdd/CCP_sdd_ecu_python.md](../docs/sdd/CCP_sdd_ecu_python.md).

| File | Role | SDD |
| --- | --- | --- |
| `ccp_ecu.py` | Production ECU module (`ccp_init`, `ccp_background`, command handlers). `main()` is a host launcher only. | SW_SDD_1–29, 36, 37 |
| `can_hal.py` | Host simulation of `hal_can_read` / `hal_can_write` on top of `ccp_ipc`. Replace with the real driver on the target. | SW_SDD_7, 8, 31 |
| `ccp_ipc.py` | IPC layer: UDP datagrams on 127.0.0.1 (one datagram = one CAN frame; rationale in the file) plus an in-process endpoint pair. | SW_SDD_30 |
| `ccp_tester.py` | Tester/master simulator with a minimal shell; encodes commands from `cmds.json`. | SW_SDD_32 |
| `cmds.json` | Command/parameter definitions and sample sequences. | SW_SDD_33 |

## Running ECU and tester as separate processes (Windows PowerShell or Linux shell)

Run from the repository root. Python 3 and the standard library are sufficient.

Terminal 1 (ECU, prints `CCP_ECU_READY`, stop with Ctrl-C):

```
python src/ccp_ecu.py [--ecu-port 45010] [--tester-port 45011]
```

Terminal 2 (tester shell):

```
python src/ccp_tester.py src/cmds.json [--ecu-port 45010] [--tester-port 45011]
ccp> list
ccp> send CONNECT
ccp> send SET_MTA mta=0 ext=0 address=0x1000
ccp> send DNLOAD size=2 d0=0xAA d1=0xBB
ccp> send DNLOAD_6 d0=1 d1=2 d2=3 d3=4 d4=5 d5=6
ccp> send SHORT_UP size=2 ext=0 address=0x1000
ccp> quit
```

Non-interactive: `python src/ccp_tester.py src/cmds.json --script "CONNECT; GET_CCP_VERSION; DISCONNECT mode=1"`.

The ECU uses the port pair `--ecu-port` (ECU receives CROs) / `--tester-port` (tester receives DTOs); both programs must use the same values.

## `cmds.json` structure

```json
{
  "cro_can_id": "0x210", "dto_can_id": "0x211",
  "commands": { "NAME": { "code": "0x01",
      "params": [ {"name": "station", "offset": 2, "size": 2, "endian": "little", "default": "0x0200"} ] } },
  "sequences": { "name": ["CONNECT", "SET_MTA mta=0 ext=0 address=0x1000"] }
}
```

Numbers are JSON integers or strings accepted by `int(x, 0)`. `offset` is the CRO byte index (2..7), `endian` is `little` or `big` (default `big`), unlisted bytes are 0. Shell values use `key=value` (e.g. `address=0x1000`); the command counter increments automatically.

## Assumptions and limits

* CAN IDs (CRO `0x210`, DTO `0x211`), station address `0x0200`, a 64 KiB simulated memory (first 256 bytes read-only) and big-endian addresses are project choices (SDD assumptions AS-1, AS-2, AS-5).
* UDP transport is a host-test convenience; the ECU module only depends on `can_hal`.
* Only the eight commands above are implemented; others are answered with return code `0x30`. SHORT_UP (`0x0F`) reads 1..5 bytes from the given extension/address and leaves MTA0 unchanged. DNLOAD_6 (`0x23`) writes exactly 6 bytes (CRO bytes 2..7, no size field) at MTA0 and post-increments MTA0 by 6.
* Tests: see [test/readme.md](../test/readme.md).
