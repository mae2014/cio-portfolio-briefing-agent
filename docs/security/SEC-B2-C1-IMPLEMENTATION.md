# SEC-B2 activation and SEC-C stage 1: implementation record

21 December 2026. Branch `sec/b2-c1`, from `sec/integration` at 8aa5324. **Not merged, not released.**
Authorised by the owner on 21 Dec 2026: SEC-B2 as recommended in B-D1 to B-D6, signed envelopes included, and SEC-C
stage 1 only. Stage 2 (encrypting the live workspace) is **not active**. Evaluation stays on synthetic data only until
the confidential-data readiness gate is cleared.

**Status: IMPLEMENTED and TESTED. Not accepted, not released.** Two release conditions set by the owner are not met
yet: an independent cryptographic review (C-D6), and recovery tests on every platform (Windows and Linux beyond CI).

## 1. SEC-B2: signed decisions through signed envelopes

| Owner decision | Implemented as | Where |
| --- | --- | --- |
| B-D1 `KEYCHAIN` | Ed25519 keys created in the signer's own OS keychain. Only the macOS Keychain, Windows Credential Manager and Secret Service are accepted, by name. Every other store is refused, with no fallback. When `keyring` chains several stores (as on macOS and Windows CI runners), only the first store of the chain is used, and only if it is one of the three; the others are never read or written. A store is accepted by class identity: its class must be the very class `keyring` defines under that name (F-09) | `keystore.py` |
| B-D2 quorum 1 | GENESIS writes quorum 1. A proposal is always required, one REJECT closes the item, only a PROPOSER may ESCALATE or DEFER (confirmed by test) | `reviewers.decide` |
| B-D3 first OWNER | The GENESIS request takes the owner's enrolment. `signing submit` prints the GENESIS fingerprint for the minutes; `signing status --anchor` checks it | `signing.py` |
| B-D4 one way, opt-in, after a backup | GENESIS is refused unless every journal verifies and a backup has just been written. After it, the API refuses self-declared decisions (409 `SIGNED_ONLY`); the page says how decisions are signed | `server._backup_before_signing`, `_post_decision` |
| B-D5 shared OS accounts refused | Refused at enrolment while another active reviewer uses the account. A policy allowing it is refused | `reviewers.advance`, `_policy` |
| B-D6 signed envelopes | Below | `reviewers.prepare_*`, `sign_request`, `submit` |

**The envelope.** The operator's account prepares a request file holding the exact line to sign. That line includes
`seq` and `prev` (its place in its file), the review (`scope`), the reviewer register state (`register.seq`,
`register.head`), a random 128-bit nonce and an expiry of at most 24 hours. Every rule except the signature is checked
when the request is made. The signer runs `signing sign` on their own account: it shows the line in words, and they type
`yes`. Submission is refused, and nothing is written, if:

- the request expired;
- the line is no longer the next one in its file (`Moved`);
- the reviewer register changed since the request was made;
- the nonce was already used in that file (`REPLAY`);
- the signature does not verify with the registered key of the named signer;
- any rule of the register, the maker-checker rule or the quorum refuses it.

**Independent enrolment.** On the new reviewer's own account, `signing key` creates their key in their keychain. It
writes an enrolment file that this key itself signs: the proof of possession, bound to the workspace and to the name,
account and assurance level. An OWNER then signs the ENROL line, which carries that proof. Without the proof, or with a
proof signed by another key, enrolment is refused (`POSSESSION`).

**Verification.** `cio-control verify`, the data checks and restore check the reviewer register and every signed
decision register. A signed workspace without the `[secure]` extra installed is reported as failing, never as verified.

### Commands
```
cio-control signing id                                       # operator: the workspace id
cio-control signing key --workspace-id ID --reviewer ada --name "A. Owner"   # each reviewer, on their own account
cio-control signing genesis ada.enrolment.json               # operator; then ada: signing sign, operator: signing submit
cio-control signing enrol pam.enrolment.json --roles PROPOSER --by ada
cio-control signing start <review> --by ada
cio-control signing decide <review> --item RE-01 --decision ESCALATE --comment "..." --by pam
cio-control signing sign <request>.request.json              # the signer, on their own account
cio-control signing submit <request>.signed.json             # operator
cio-control signing status --anchor <GENESIS fingerprint>
```

## 2. SEC-C stage 1: encrypted backups

As in `SEC-C-ENCRYPTION-ARCHITECTURE.md` §2 to §5, with its corrections in §8:

- AES-256-GCM per 1 MiB chunk with the STREAM nonce (prefix, counter, last-chunk flag). The header is the associated data
  of every chunk.
- A data key per archive, wrapped by the workspace key with AES key wrap (RFC 3394). The workspace key is kept in the
  keychain and wrapped by the recovery key.
- The key block is authenticated with HMAC-SHA256 under an HKDF key derived from the data key, over the header's digest.
- The recovery key comes from the code through HKDF-SHA256, salted with the workspace id.
- All primitives come from `cryptography`. No algorithm is home-made.

**No plaintext fallback.** When a workspace's backups are encrypted (`encryption.json`, which holds no key), a missing key,
a refused key store or a damaged marker stops the backup, and no file is written. A plain archive is written only with
`cio-control backup --plaintext`, which prints a warning. Existing plain archives are never rewritten or deleted; they
still restore, and `encryption status` lists them as "UNENCRYPTED archive".

**Restore.** The archive is decrypted, with every chunk authenticated, into a private temporary folder beside the
workspace. It then goes through the usual restore checks (limits, manifest, every chain, receipts). The temporary folder
is deleted in every case. It holds plain data for the time of the restore: full-disk encryption (CUST-01) covers it.

**Recovery and rotation.** `encryption setup` shows the code once and stores nothing until the code is typed back.
`verify-recovery --archive` opens an archive with the code alone, restores it into a temporary folder, verifies every
journal, then deletes it. `rotate` requires the code and rewrites only key blocks; the data is not re-encrypted. `new-code`
replaces the workspace key together with the code (independent review F-02, §4.1): the old code then opens no archive
written afterwards. Archives in the backup folder are re-wrapped; copies elsewhere still open with the old code and must be
treated as exposed. An interrupted `rotate` or `new-code` keeps both keys until finished; `new-code` finishes it first. `adopt` puts the key back into a new computer's keychain from an archive and
the code.

**Deviation for owner review (C-D1).** The architecture describes a code of 24 words. Implemented: 56 characters in
Crockford base 32 (14 groups of 4). It carries 256 random bits and a 24-bit check, so a typing error is caught before
use. It avoids shipping a third-party word list. Its strength is the same. A word list can replace it before release if
preferred.

`test_backup_is_encrypted` in `tests/test_security_baseline.py` remains a strict xfail on purpose. It checks the
**default** backup, and encryption is opt-in for the pilot (C-D3).

## 3. Dependencies (C-D2)
`cryptography` 51.0.1 and `keyring` 25.7.0, optional extra `[secure]`, added to the universal hash lock with
`uv pip compile --universal --generate-hashes` (no existing pin changed). The new transitive packages include
`lazy-importer` 0.1.0, required by `importlib-metadata` 10.2.0 on Python < 3.12. Its PyPI record names no author.
**To be looked at in the supply-chain review.**

## 4. Verification
macOS arm64, Python 3.12.8, 21 December 2026, API credentials removed from the environment, in-memory keychain in tests.

| Check | Result |
| --- | --- |
| `tests/test_sec_b2_signing.py` | 24 passed: the whole exchange, expiry, double submission, nonce reuse, a moved register or decision file, changed lines, another review, another signer, another workspace, forged proof of possession, shared account, DEFER by a non-proposer, REJECT, verify, the page and the 409 API refusal, the signer's display |
| `tests/test_sec_c_backups.py` | 29 passed: no readable client value, exact restore, code-only restore on an empty keychain, 11 kinds of damage refused with nothing restored, wrong code or key, no plaintext fallback (missing key, refused store, damaged marker), explicit `--plaintext`, rotation, new code, setup confirmation, drill and status commands, typing errors in the code, constant memory (4 and 32 MiB), the pinned archive, published vectors (AES-GCM, RFC 3394, RFC 5869, RFC 4231) |
| `tests/test_sec_keystore.py` | 14 passed: seven other stores refused by name with nothing written, the three keychains accepted, no overwrite, damaged entries |
| `tests/test_security_package_b2.py` | 43 passed. Plumbing change disclosed: the test helper adds the new proof of possession to ENROL lines. Two expectations changed by owner decisions: B-D5 (the shared-account test now expects refusal at enrolment) and activation (the "nothing uses this module" test now names its two users) |
| `tests/test_sec_real_keychain.py` | Skipped locally on purpose (no write to this computer's keychain); runs in CI on macOS and Windows |
| Full suite, four parallel parts | 1,815 passed, 1 skipped, 1 xfailed (`test_backup_is_encrypted`, see §2), **1 failed**: `test_decisions_ui.py::test_record_reload_find_again_and_correct` ("execution context was destroyed", a browser navigation race under parallel load). It also failed in the pre-push `make check` (1,817 passed, 1 failed), which refused the push. Cause, already present on the base: a second opening changed only the URL fragment, so the page reloaded itself while the test read it. Fixed in the test helper `open_overview` (plumbing: it now opens a blank page first); no product change, no assertion changed |
| ruff, bandit (`-ll`) | Clean |

### 4.1 Independent review and corrections

An independent adversarial review (`cio-security-review/sec-b2-c1/INDEPENDENT-REVIEW.md`, outside the repository) found
no CRITICAL and two HIGH findings, both demonstrated by attack scripts. Both are corrected on this branch; the other
findings are open (§5).

| Finding | Correction | Regression tests |
| --- | --- | --- |
| F-01 HIGH: a reviewer-register line prepared before a decision and submitted after it kept its earlier date; the review's decision register then failed verification for good | Submitting a register line is refused (`Moved`, nothing written) when any signed decision is dated after it: the signer makes the request again. A signed decision now holds the register's lock from its check to its write (always the workspace, then the review), so no register line slips in between | `test_a_register_line_prepared_before_a_decision_is_refused_after_it_and_nothing_breaks`, `test_a_register_line_cannot_slip_in_between_a_decisions_check_and_its_write` |
| F-02 HIGH: `new-code` re-wrapped the same workspace key, so an exposed code plus an older archive gave the key of every later archive | `new-code` creates a new workspace key (version + 1) wrapped under the new code, re-wraps the archives in the backup folder, then forgets the previous key. An interruption leaves both keys usable; `vault.finish` (run first by `new-code`) completes it | `test_a_new_code_also_replaces_the_workspace_key_so_an_exposed_code_opens_nothing_newer`, `test_an_interrupted_new_code_leaves_every_archive_openable` |

**Found by CI on other platforms (first CI run of this branch, commit `eb436d5`), also corrected:**
- Windows: re-wrapping an archive (rotation, new code) replaced the file while it was still open, which Windows refuses
  (`PermissionError`, 2 tests). The original is now closed before the replacement (`vault._rewrite`).
- macOS and Windows runners: `keyring` returned its chain of stores, which the allow-list refused by name, so the real
  keychain test failed. Only the chain's first store is now used, if accepted (`keystore._first_of_chain`); three tests
  cover a chain led by a keychain, a chain led by a plaintext store (refused, nothing written) and an empty chain.

**Lot A-S1 (owner decisions S-1, S-1b, S-4 and S-5 of 22 Dec 2026, `REPRISE-PLAN-AND-DESIGN.md` §3):**

| Finding | Correction | Regression tests |
| --- | --- | --- |
| F-04 MEDIUM: a signature covered the item's id, not what was reviewed; rewriting `run_output.json` after an approval left it APPROVED, and the signer saw only the id | Every signed decision line and `SIGNING_STARTS` carry `content`: the SHA-256 of the exact bytes of `run_output.json` and, for a decision, of the item decided (canonical JSON). Verification (`_Replay.step`, hence `check_workspace`, restore checks and the page) refuses any difference (`CONTENT`): the review shows as altered and no item keeps its approval. The request carries the item (`subject`); the signer reads its text and the signer's program refuses to sign when it does not match the line's digest. `cio-control signing sign --review run_output.json` also checks the request against a copy of the saved review. The field is mandatory (S-1): signed decisions were never released, so there is no older signed format | `test_rewriting_an_approved_item_voids_its_approval` (5 fields), `test_one_byte_changed_anywhere_in_the_saved_review_voids_its_signed_lines`, `test_an_untouched_review_still_verifies_and_each_line_names_what_it_signed`, `test_a_saved_review_that_cannot_be_read_verifies_nothing`, `test_the_signer_reads_the_item_itself_and_refuses_one_that_does_not_match`, `test_a_signer_with_the_saved_review_checks_the_request_against_it`, `test_a_line_signed_for_one_item_cannot_be_moved_to_another` |
| F-07 MEDIUM: an OS account is declared by the reviewer's own program, yet separation was reported `ENFORCED` | Reported `DECLARED_SEPARATE`; the signer's summary says "declared account". Key and role checks unchanged. Identity assurance needs an organisational check of the register against the staff list; hardware attestation does not exist here | `test_one_person_claiming_two_accounts_is_reported_as_declared_separation_not_enforced` |
| F-09 LOW: the allow-list compared module and class names, so any class declaring them passed | A store must also be the very class `keyring` defines under that name (`keystore._genuine`, identity check). A spoofed class, a subclass, or a chain led by either is refused and nothing is written. Deviation from the wording of S-5, disclosed: `keyring.get_keyring()` and the first-of-chain rule are kept, because replacing them by explicit construction would change the assertions of existing tests; the identity check closes the spoofing either way, and an environment or configuration selection can only ever yield one of the three genuine classes | `test_a_class_that_only_carries_an_accepted_name_is_refused` (3 names), `test_a_subclass_of_an_os_keychain_is_refused`, `test_a_chain_led_by_a_store_that_only_carries_an_accepted_name_is_refused` |

Test plumbing changed for this lot (no assertion changed): the `World` fixture of `tests/test_security_package_b2.py`
writes a synthetic `run_output.json` holding its two items; `tests/keychain_helpers.py` exposes its in-memory store as a
module attribute; `tests/test_sec_keystore.py` builds the accepted keychains from their real classes (`real()`) instead of
look-alikes. Expected texts changed: `"ENFORCED"` → `"DECLARED_SEPARATE"` in two tests.

Attack replay after A-S1 (`cio-security-review/REPRISE-2026-12-22/evidence/`): A1, A5, A6 (wording), C1 and K1 now fail
with the intended refusals. A4 also fails, but only because its hand-built line lacks the new `content` field; an attacker
would add it, so F-03 stays open (lot A-S2). A2, A3, A7, C2, C3 and C4 still succeed.

Before A-S1, the review's attack scripts for F-01 and F-02 failed with the intended refusals and its ten other attacks
still succeeded.
The existing test `test_a_new_code_replaces_the_old_one_for_the_archives_it_rewraps` passes unchanged.
After the corrections: 1,822 passed, 3 skipped, 1 xfailed (four parallel parts plus `contract/tests`); ruff and bandit
clean.

**Lot A-S2 (owner decisions S-2 and S-3 of 22 Dec 2026, `REPRISE-PLAN-AND-DESIGN.md` §3):**

| Finding | Correction | Regression tests |
| --- | --- | --- |
| F-05 HIGH: signing could be undone outside the API: deleting `reviewers.jsonl` made the workspace unsigned, and a review that had not started signing still took self-declared lines that verified | GENESIS now writes `signedSince` {GENESIS head, time} into `workspace.json` and a keychain entry `state:<workspace id>` (S-2). `signing.signed` and `integrity.reviewer_register` read either: a signed workspace whose register is missing, or whose register starts with another GENESIS, fails verification, and the page stays signed-only. GENESIS also seals each review's decision register ({count, head}); a self-declared line written after that count, or dated after GENESIS, is refused (`DOWNGRADE`) in every review | `test_a_self_declared_line_dated_after_genesis_is_refused_in_any_review`, `test_deleting_the_reviewer_register_does_not_make_the_workspace_unsigned`, `test_the_keychain_still_knows_the_workspace_is_signed_when_workspace_json_forgets_it`, `test_a_register_with_another_genesis_is_refused`, `test_restoring_the_archive_written_before_signing_keeps_the_workspace_signed_and_its_revocations` |
| F-06 MEDIUM: whether backups are encrypted was held only by `encryption.json` inside the workspace: deleting it, or restoring an archive from before encryption, turned backups plain without a word | `cio-control backup` refuses when the marker is missing but this keychain holds the workspace key (`kek:<id>`), unless `--plaintext` is given; `cio-control encryption repair-marker` writes it back. Every plaintext archive prints a warning. A restore over the same workspace (same id, or an archive with none) carries over the marker, `signedSince` and the current reviewer register when the archive's register is an earlier state of it; an archive whose register is not an earlier state is refused | `test_restoring_an_archive_older_than_encryption_keeps_backups_encrypted`, `test_deleting_the_marker_stops_backups_and_repair_marker_brings_it_back`, `test_every_plaintext_archive_says_so`, `test_a_restore_never_rolls_back_the_reviewer_register`, `test_an_archive_of_another_workspace_carries_nothing` |
| F-03 MEDIUM: decision times are chosen by the signer, so a stolen key could backdate lines before `compromisedAfter` and escape both revocation and the disputed list | A REVOKE line seals each review's decision register ({count, head}) as it stands, computed when the request is made and checked again under the workspace lock when it is written. Any line by the revoked reviewer beyond that count is refused (`REVOKED`), whatever date it gives. A line before the revocation is disputed when it is dated after `compromisedAfter`. The chain-order rule of S-3 needs no new code: signed lines are already refused when dated before the signed line they follow (F-01, `TIME`), so a line written after one dated after the compromise is itself dated after it | `test_a_line_backdated_with_a_stolen_key_after_its_revocation_is_refused` (attack A4 with every field this version signs), `test_a_revocation_prepared_before_a_decision_is_refused_after_it`, `test_lines_written_before_a_revocation_keep_verifying`, `test_a_signed_line_cannot_claim_a_time_before_the_line_it_follows` |

Limits kept by A-S2, stated so they are not read as resolved:
- F-05: the keychain entry exists only on the account that made the workspace signed. Whoever deletes `workspace.json`
  as well as the register leaves no anchor this program can find. The GENESIS fingerprint in the committee minutes (B-D3)
  remains the evidence.
- F-06: the key check works only where the keychain holding `kek:<id>` is reachable. With no keychain, the marker alone
  decides, and a plaintext archive is written with a warning.
- F-03: a backdated line written between the compromise and the revocation, dated before `compromisedAfter`, and not
  after a later-dated line, cannot be told apart from a genuine one. `sealed` is optional in verification, so
  revocations written by A-S1 or earlier carry no seal.

Code changed for this lot outside the findings' modules: `safeio.replace_private` (an atomic private replace, needed
because `workspace.json` is now rewritten); `keystore._NAME` admits `state:` entries. No existing test assertion
changed; no test plumbing changed.

Attack replay after A-S2 (`cio-security-review/REPRISE-2026-12-22/evidence/attacks-after-AS2-worktree.log`): A1, A2, A3, A4, A5, A6, C1, C2, C3 and K1 fail
with the intended refusals. A7 (orphan key) and C4 (backup racing rotation) still succeed; they are outside A-S2.
After A-S2: 1,855 passed, 3 skipped, 1 xfailed (four parallel parts) before the last test was added; ruff clean.

## 5. What this does not resolve
The following are **not** resolved and must not be described as resolved:

- The live workspace is not natively encrypted. Backups are, only when a workspace opts in, and only on this unreleased
  branch.
- Identities are keys in OS keychains, not verified persons. Two people with one person's keychain are one signer.
- There is no comprehensive RBAC. Roles govern decisions only.
- The audit trail is not independently immutable. A full rewrite of a workspace is detected only against a GENESIS
  fingerprint or receipts kept elsewhere.
- Protection against privileged local attackers is limited. A program running as the user reads that user's keychain
  (LIM-01).
- There has been no independent penetration test and no independent cryptographic review.
- There is no SOC 2 attestation.
- Open findings of the independent review: the LOW items other than F-09. F-03, F-05 and F-06 are mitigated (lot A-S2,
  §4.1) with stated limits: a line backdated between a compromise and its revocation stays undetectable; a workspace
  whose `workspace.json` and register are both deleted shows no anchor this program can find; the encryption check
  needs the keychain holding the key. F-07 is corrected in wording only: an OS account remains a declaration, not a
  verified fact. Attacks A7 (orphan key) and C4 (backup racing rotation) still succeed.

## 6. Before release
1. Independent cryptographic review, with the reviewer named (C-D6).
2. CI green on macOS and Windows with the real keychain (`tests/test_sec_real_keychain.py`), plus a manual recovery drill
   on Windows and on Linux with Secret Service.
3. Owner review of the code format deviation (§2) and of `lazy-importer` (§3).
4. Owner authorisation to merge.
