# Independent references (EVI-001)

- `financial_oracle.py.txt` (text, so that the linter does not ask to rewrite it) and `reference_vectors.json` are byte-identical copies of the EVI-001A candidate pack
  (`test_exposure.py` checks their SHA-256). **Do not edit them to make a test pass.** They use rational numbers and share
  no code with `src/cio_agent/exposure.py`.
- `exposure_replay.js` recalculates a report in JavaScript with `BigInt` and names every figure that differs. It is a
  test instrument, not the product's validator.
