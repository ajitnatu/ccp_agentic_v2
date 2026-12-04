# CCP ECU (Python) – host-test setup

Implementation of the ECU side of CCP 2.1 for the six-command baseline of
[`docs/sdd/CCP_sdd_ecu_python.md`](../docs/sdd/CCP_sdd_ecu_python.md)
(`CONNECT`, `GET_CCP_VERSION`, `SET_MTA`, `DNLOAD`, `UPLOAD`, `DISCONNECT`).
Protocol authority: `spec/ccp211_une.pdf`. Python 3, standard library only.

## Files

| File | Role | SDD |
|---|---|---|
| `ccp_ecu.py` | Production ECU-side CCP module (`ccp_init`, `ccp_background`, handlers, memory map). Also a host-test entry point (`python ccp_ecu.py`). | SW_SDD_1 – 46 |
| `can_hal.py` | Host-test `hal_can_read` / `hal_can_write` (signatures per SDD §2.3) on top of `ccp_ipc`. A real target replaces this module with its CAN driver. | §2.3, SW_SDD_46 |
| `ccp_ipc.py` | IPC between the two processes: non-blocking TCP on loopback, 11-byte frames. Rationale documented in the file. | host harness |
| `ccp_tester.py` | CCP master simulator with a minimal shell; encodes CROs, shows DTOs. | host harness |
| `cmds.json` | Sample command definitions for the tester. | host harness |

## Run (Windows PowerShell or Linux shell)

Open two terminals in this directory (`src/`).

```
# terminal 1 – ECU process (listens on 127.0.0.1:52110)
python ccp_ecu.py [--host 127.0.0.1] [--port 52110]

# terminal 2 – tester process
python ccp_tester.py cmds.json [--host ...] [--port ...] [--run]
```

Start the ECU first. `--run` sends every command of the JSON file once and exits;
without it the shell starts:

```
list                              list commands
send <name|id> [key=value ...]    send a command (selector: entry name, id, or CCP command name)
<name|id> [key=value ...]         shorthand
run                               send all commands in file order
help | quit
```

Examples: `send SET_MTA_RAM address=0x20000010`, `4`, `DNLOAD data=1,2,3`, `UPLOAD size=3`.
The command counter (CTR) increments automatically; override with `ctr=<n>`.

## `cmds.json` structure

```json
{
  "config": { "cro_can_id": "0x0210", "dto_can_id": "0x0211",
              "byte_order": "big", "response_timeout_s": 0.5 },
  "commands": [
    { "id": 3, "name": "SET_MTA_RAM", "command": "SET_MTA", "description": "...",
      "params": { "mta": 0, "extension": 0, "address": "0x20000000" } }
  ]
}
```

* `config` (optional) must match `ccp_ecu.py` (`CCP_CRO_CAN_ID`, `CCP_DTO_CAN_ID`, `CCP_BYTE_ORDER`).
* `id` (unique integer) and `name` (unique) select the entry; `command` (defaults to `name`) is the CCP command.
* Numbers may be JSON integers or strings (`"0x20000000"`).

| `command` | `params` |
|---|---|
| `CONNECT` | `station_address` |
| `GET_CCP_VERSION` | `main` (2), `release` (1) |
| `SET_MTA` | `mta` (0/1), `extension`, `address` |
| `DNLOAD` | `data` (list of bytes, max. 5 used), optional `size` (defaults to `len(data)`) |
| `UPLOAD` | `size` |
| `DISCONNECT` | `mode` (`temporary`/`end` or 0/1), `station_address` |

## Assumptions

* The default station address (`0x0200`), CAN IDs, byte order and memory map in `ccp_ecu.py` are the SDD placeholders
  (ASM-1 – ASM-4): RAM `0x20000000` (r/w), ROM `0x08000000` (read-only), classified `0x30000000` (no access).
* The TCP link replaces a CAN bus only for host testing; it is lossless, so retry/timeout paths of CCP are
  exercised by unit tests that substitute `hal_can_write`, not by the IPC.
* The ECU accepts one tester connection at a time and accepts a new one after the tester closes.
