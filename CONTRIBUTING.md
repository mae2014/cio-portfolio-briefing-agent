# Contributing

Thank you for helping improve this educational decision-support reference.

1. Open an issue describing the operational problem and expected behavior before major changes.
2. Keep financial rules deterministic, independently testable and free of implicit execution authority.
3. Add tests for positive paths, invalid inputs and failure/approval boundaries.
4. Run `make test`, `make lint`, `make audit` and `make run` before proposing a pull request. If you change the engine's outputs or the contract, also run `make examples` and `make frontend`, and keep the Python validator and the rules in `frontend/src/app.js` identical (same IDs, same tolerances).
5. Document changes to input contracts, policy interpretation and data assumptions.
6. Never submit production holdings, transactions, credentials, private manager reports or identifiable client information.

The included sample data are synthetic. If modifying them, update the file's declared SHA-256 in `data/sample/data_manifest.json`; the manifest intentionally detects inconsistent source changes.

This project is not certified for institutional use. Contributions are not an endorsement of a financial recommendation.
