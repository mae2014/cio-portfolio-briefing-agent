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
| `opening-breach-2.2.0.json` | `server.run_engine` at `f7b9615` with the settings and files of `tests/test_liquidity_opening.py` (cash below the floor at the cutoff); **from an unreleased commit**, not a release. SHA-256 `ce45aa59364a3378887b0a7c6d963fcc1964b4936347f7160662b88baf4191b7` | 2.2.0 | every file dated |
| `liq001-runs-2.2.0.json` | `engine_run` of `tests/test_liq001_reconciled.py` at `f7b9615`, one run per case of `RUN_CASES` (an object keyed by case); **from an unreleased commit**. SHA-256 `b8ec1ca14b95ffb559b8717e220c006b087a2ab0dbb08836b9119c373d265f40` | 2.2.0 | every file dated |
| `evi001d-dated-2.2.0.json` | `run()` of `tests/test_evi001d.py` at `f7b9615` (the sample, every date declared); **from an unreleased commit**. SHA-256 `8160a1ead07cde91f820fb73e91ce254d91124bbdb5499e83263dd6a083c0fb8` | 2.2.0 | all `VERIFIED` |

The files carry the date of their making (29 December 2026) in `runs[].started` and in the run identifier.

The three files of `f7b9615` (lot 3, 30 December 2026) keep the 2.2 tests that used to take a fresh engine run as their
base, now that the engine writes 3.0.0. Command, from a tree made by `git archive f7b9615 | tar -x -C DIR`:
`cd DIR && python -I freeze_22.py contract/cases/history` (the script is kept with the lot 3 evidence, outside this
repository). They are not in `expected.json`; `tests/test_lot3_frozen.py` pins their SHA-256.
