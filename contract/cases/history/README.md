# Run outputs of earlier versions, kept byte for byte

Synthetic data only. Read by `contract/tests/test_contract_v3_history.py`; `expected.json` holds each file's SHA-256 and the
report of the 2.2 validator at `21130b4`, without `contract_version`. A reader must never change these files.

| File | Made by | Contract | Inputs |
| --- | --- | --- | --- |
| `run-v0.2.0.json`, `run-v0.2.1.json`, `run-v0.2.2.json` | the engine at each tag, command line, `config/example.yaml`, `data/sample` | 2.1.0 | declared in the sample manifest |
| `run-21130b4.json` | the engine at `21130b4`, same command; **from an unreleased commit** | 2.2.0 | declared in the sample manifest |
| `server-463477c-main.json` | `server.run_engine` at `463477c` (`main`), five files without any declared date | 2.2.0 | every file dated at the cutoff, `VERIFIED`: nothing shows that the date was not declared (known limit, O-2) |
| `server-5db99c6-undated.json` | the same five files at `5db99c6`; **from an unreleased commit** | 2.2.0 | four files `VALID`: no date was established |
| `server-5db99c6-dated.json` | the same, with every date declared; **from an unreleased commit** | 2.2.0 | all `VERIFIED` |
| `reconstructed-2.0.0.json` | **reconstructed**: `run-v0.2.0.json` relabelled 2.0.0, without its stress block. No engine ever wrote 2.0.0 | 2.0.0 | as v0.2.0 |

The files carry the date of their making (29 December 2026) in `runs[].started` and in the run identifier.
