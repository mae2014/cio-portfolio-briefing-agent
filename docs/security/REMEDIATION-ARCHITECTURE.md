# Remediation architecture: SEC-001 to SEC-007 (proposal for review, 16 Dec 2026)

**Status.** Nothing in this document is implemented.
- Items marked *hardening* change no data format. They can be built and reviewed as ordinary fixes.
- Items marked *migration* change a format or add a key. They need the owner's decision on this architecture first.

**Constant principles**
- Local-first; no Systelia server or telemetry; no new mandatory cloud service.
- Established libraries only; no home-made cryptography.
- SOC 2 Type II as the assurance target; no compliance claim.

**Acceptance.** Each item is accepted when its strict-xfail test in `tests/test_security_baseline.py` passes and loses
its marker, with the whole suite green and `SECURITY-FINDINGS.md` and the control matrix updated in the same change.

| ID | Kind | Effort | Depends on | Changes a format? |
| --- | --- | --- | --- | --- |
| SEC-003 Atomic review save | hardening | S | — | no (a staging-folder convention) |
| SEC-002 File permissions | hardening | S | — | no |
| SEC-005 Nested JSON | hardening | XS | — | no |
| SEC-004 Timeouts and concurrency | hardening | S | — | no |
| SEC-006 Archive limits | hardening | S | — | no (new refusal) |
| SEC-001 Local API token | hardening touching the page | M | LIQ-002 merged first (both change the frontend build) | no stored format; the page and the API contract change |
| SEC-007 Encryption at rest | **migration** | L | owner decisions (§SEC-007); SEC-002 | yes: backup format v2 |
| (SEC-008 identity and signatures) | **migration** | L | SEC-001, owner decisions | yes: register lines carry signatures |

**Proposed order:** SEC-003, then SEC-002, then SEC-005, SEC-004 and SEC-006, then SEC-001 after LIQ-002 is merged;
SEC-007 and SEC-008 after the architecture review.

---

## SEC-001: Local API authentication (per-launch token)

**Threat assumption.** It stops other OS users and other programs that cannot read the user's files or memory. It
cannot stop same-user malware (LIM-01).

**Design**
1. At start-up, `secrets.token_urlsafe(32)` gives a token that is kept in memory. It is never logged or written to the
   workspace.
2. The token is delivered to the browser **out of band**, in the URL fragment: `http://127.0.0.1:<port>/#k=<token>`.
   - A fragment is never sent in a request.
   - With `--no-browser`, the server prints that URL to its own terminal only.
   - The page moves the token into `sessionStorage`, then removes it from the address bar with `history.replaceState`.
3. Every `/api/*` request, GET included, must carry `Authorization: Bearer <token>`. The check uses
   `hmac.compare_digest`.
   - A missing or wrong token gives 401, and the route does nothing.
   - The static page `/` stays public: it holds no data.
4. All `fetch` calls in `frontend/src/*.js` go through one helper that adds the header. There are 8 call sites today.
5. The CLI commands (`backup`, `restore`, `verify`) do not use HTTP and are unchanged.

**Why not a cookie.** A cookie set by `GET /` would be handed to any local process that asks for the page. The token
must never be obtainable from the server without already holding it.

**Residual risk.** On macOS and Linux, `webbrowser.open` passes the URL as an argument to a short-lived process that
other users can see in `ps`. Mitigations:
- the token is valid only while this server runs;
- one of the following, chosen at implementation:
  - the browser receives a one-time code, exchanged by the page for the session token in the first `POST /api/session`,
    after which the code dies; or
  - the URL is passed through a temporary file with mode 0600.

**Compatibility**
- No stored data changes.
- A page opened before an upgrade must be reopened from the new URL.
- `scripts/check_installed.py` and the browser tests take the token from the server object.

**Recovery.** Restarting the server issues a new token, and every old tab is refused.

**Acceptance tests**
- `test_local_api_requires_a_credential` passes.
- A new test: a wrong token, an old token after restart, and no token each give 401 on GET and POST, and nothing is
  written.
- All UI tests pass with the token.
- The token is not in the log, the workspace or any response body.

**SOC 2:** CC6.1, CC6.2, CC6.6.

## SEC-002: Filesystem permissions (hardening)

**Design**
- On POSIX, a helper creates folders with `mkdir(mode=0o700)` followed by `chmod`, and files with
  `os.open(..., O_CREAT | O_WRONLY | O_TRUNC, 0o600)`. It does not depend on the umask.
- It is used by the review save, inputs, settings, export, backup archives, logs and the audit records.
- At start-up and in `cio-control verify`, existing paths with group or other bits are **reported**, never changed
  silently.
- An explicit `cio-control verify --fix-permissions` tightens them, prints what it changed and deletes nothing.

**Windows.** Files inherit the user-profile ACL, which is not readable by other standard users. A Windows CI check with
`icacls` records this (it closes OBS-02).

**Compatibility.** Formats are unchanged. Existing workspaces keep working; they are reported until fixed.

**Recovery.** None needed: the change only tightens modes.

**Acceptance tests**
- `test_workspace_files_are_private` passes.
- A new test: a pre-existing 0644 file is reported, and is fixed only with the flag.

**SOC 2:** C1.1, CC6.1.

## SEC-003: Atomic review persistence (hardening)

**Design**
1. `run_engine` writes the review into `reviews/.incoming-<run id>/`.
2. It fsyncs every file, then the folder.
3. `os.replace` moves the folder to `reviews/<run id>/`, which is atomic on one filesystem. It then fsyncs `reviews/`.
4. `list_reviews`, `check_workspace` and backup ignore dot-folders. At start-up and in `verify`, leftovers are reported
   as "incomplete save, not a review". They are never deleted automatically.
5. If the save fails, the error is returned (500, "nothing was saved") and the staging folder is removed. If removal
   also fails, the folder is reported.

**Compatibility.** Existing reviews are unchanged. A workspace written by a new version opens with an old version: the
old version also ignores folders that do not match the run-id pattern (`list_reviews` checks `RUN_ID.match`).

**Recovery.** After a crash, a leftover `.incoming-*` folder holds the partial files for inspection. The user may delete
it.

**Acceptance tests**
- `test_interrupted_save_leaves_no_listed_review` passes.
- A new test: a failure at each file of the save leaves no listed review, and the error names the cause.

**SOC 2:** A1.2, PI1.4.

## SEC-004: Connection timeouts and concurrency (hardening)

**Design**
- `Handler.timeout = 30` seconds. This is the socket timeout while a request is read or written; computation time is
  not limited by it.
- `WorkspaceServer` holds a bounded semaphore of 32 concurrent connections. Beyond it, the connection is answered 503
  at once.
- Analyst calls keep their own provider timeout of 600 s, which is not a socket read.

**Acceptance tests**
- `test_unfinished_request_is_dropped` passes.
- A new test: a mocked Analyst call of 40 s still completes.
- The 33rd simultaneous idle connection gets 503.

**SOC 2:** A1.1, CC7.1.

## SEC-005: Deeply nested JSON rejection (hardening)

**Design.** One JSON reader for every route catches `RecursionError` and `ValueError` and answers 400 "The request body
is not valid JSON". It is applied before any route logic, and nothing is saved.

**Acceptance tests**
- `test_nested_json_body_is_a_clean_refusal` passes.
- The same body on `/api/reviews/<id>/decisions` and `/api/analyst/*` gives 400.

**SOC 2:** A1.1, PI1.2.

## SEC-006: Archive resource limits (hardening)

**Design.** Before any extraction, refuse when **any** of these holds:
- the declared total exceeds 2 GiB (configurable with `restore --max-size`);
- the declared total exceeds the compressed size by more than 200:1. A real backup of 12 reviews measured
  11.7:1 (4,062,092 bytes in a 347,765-byte archive, 16 Dec 2026); the probe archive is 1,000:1;
- free space at the target is below the total plus 10 %.

The per-file stop at the declared size is kept.

**Compatibility.** Every normal backup restores as before. Only hostile or unusual archives are refused, with a message
that names the limit.

**Acceptance tests**
- `test_restore_caps_what_an_archive_may_write` passes: it is refused by the ratio, unchanged.
- All `test_backup.py` tests pass.
- A new test: an archive just under the limits restores.

**SOC 2:** A1.1, CC6.8.

## SEC-007: Data encryption and key management (**migration: decisions required**)

**Threat assumption**
- It protects backups on lost media, in synced folders or in shared storage.
- It protects the workspace only when the user is not logged in, if option B is chosen.
- It does not protect against LIM-01.

**Recommended first step: encrypted backups (backup format v2)**
- **Algorithm.** AES-256-GCM through the maintained `cryptography` library, as an optional extra `[encryption]`. One
  random 256-bit data key per archive. The manifest is inside the encrypted envelope. A file nonce plus an
  authenticated header carries the format version, the algorithm, the key-wrap method and the salt.
- **Key wrapping**, chosen by the owner:
  - (a) a passphrase stretched with scrypt (`cryptography`; parameters recorded in the header); or
  - (b) a key held in the OS keychain through `keyring`: macOS Keychain, Windows Credential Manager or Secret Service;
  - plus a **recovery code**, printed once at set-up, that the customer stores offline.
- **Storage.** The key is never stored beside the data.
- **Restore.** Version 2 needs the passphrase, the keychain entry or the recovery code. Version 1 (plaintext) archives
  still restore, marked "unencrypted archive".
- **Migration.** Opt-in per workspace; new backups are v2 once enabled. Old plaintext backups are listed, never deleted
  or rewritten automatically. The customer deletes them by their own procedure.
- **Recovery.** If the passphrase, the keychain entry and the recovery code are all lost, the archive is
  **permanently** unreadable. This is stated at set-up and in the runbook. A restore drill is part of acceptance.

**Option B, later: an encrypted live workspace.** A per-workspace data key, wrapped by a keychain key, would encrypt
every file at rest. The hash chains stay computed over the plaintext lines, so receipts do not change. This is a larger
migration (every reader changes) and is not proposed before option A has been run.

**Owner decisions needed**
1. Wrapping method (a), (b) or both.
2. Whether `cryptography` and `keyring` are acceptable dependencies (supply-chain review, SEC-009).
3. Whether encryption is opt-in or the default for new installations.
4. Who keeps recovery codes.

**Acceptance tests**
- `test_backup_is_encrypted` passes.
- Restore with the right key works.
- A wrong key and an altered ciphertext each give a clean refusal, with nothing written.
- A v1 archive still restores.
- A recovery-code drill passes.
- An independent review of the cryptographic design is done before release.

**SOC 2:** C1.1, C1.2, CC6.1.

---

## Reconciliation with LIQ-002
- None of SEC-002 to SEC-006 touches amount parsing. LIQ-002's exact-amount rule and its 98 tests are unaffected.
- SEC-001 changes the frontend fetch calls, and the page is rebuilt with `build_frontend.py`. It must be built on top of
  LIQ-002 and must keep the bundled sample run byte-identical, as LIQ-002 did.
