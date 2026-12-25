# SEC-B2: reviewer identity, authorisation and separation of duties (SEC-008)

**Status, 21 Dec 2026 (evening).** The owner approved B-D1 to B-D6 as recommended, signed envelopes included. They are
implemented and tested on the unreleased branch `sec/b2-c1` (`SEC-B2-C1-IMPLEMENTATION.md`). SEC-008 stays open until
that branch is reviewed, merged and released. The text below is the preparation record of the same day: §1 describes the
rules as prepared, and B-D5 has since changed "refused by default" to "refused".

## 1. What is ready

| Control | Rule as implemented | Test (`tests/test_security_package_b2.py`) |
| --- | --- | --- |
| Identity | One Ed25519 key per reviewer; an id or a key is never reused | `test_an_id_or_a_key_is_never_reused` |
| Roles | OWNER, PROPOSER, APPROVER, OBSERVER, from a signed, chained `reviewers.jsonl`. Only an active OWNER changes it, and never for themselves | `test_only_another_owner_changes_a_role` |
| Owner is not approver | OWNER with APPROVER needs an exception line signed by another OWNER | `test_an_owner_approves_only_after_a_written_exception_by_another_owner` |
| Maker-checker | APPROVE or REJECT needs an open proposal (ESCALATE or DEFER) by someone else. "Someone else" compares the person **and** the OS account, so a replaced key does not make a new person | `test_the_maker_cannot_be_the_checker_even_with_both_roles`, `test_a_person_with_a_new_key_is_still_the_maker` |
| Quorum | 1 to 5 different approvers. A new proposal restarts the count. One REJECT closes the item | `test_every_maker_of_the_round_is_excluded_…` |
| Shared OS account | Refused by default. If allowed, reported `NOT_ENFORCEABLE` | `test_two_reviewers_on_one_os_account_…` |
| Revocation | From its line on; earlier decisions stay. Decisions after a reported compromise are listed as disputed | `test_revocation_…`, `test_decisions_after_a_key_was_compromised_…` |
| Signature scope | Purpose, workspace, review, `seq` and `prev` are signed: a line cannot be changed, moved, removed from the middle or copied to another review, even with a recomputed chain | `test_a_changed_line_is_found_…`, `test_a_removed_signed_line_…`, `test_a_signed_register_cannot_be_moved_…` |
| Downgrade | After `SIGNING_STARTS`, an unsigned line fails verification | `test_self_declared_history_stays_as_it_is_…` |
| History | Existing lines stay byte for byte, shown SELF_DECLARED | same test |
| Trust anchor | The GENESIS fingerprint, kept outside the computer, tells the original register from a consistent copy | `test_the_anchor_tells_…` |

The rules run when a line is written and again on the whole history at verification. The current release refuses a signed
register; it never misreads one (`test_the_current_program_does_not_extend_a_signed_register`).

## 2. A conflict found while preparing it: owner decision B-D6

Two approved requirements contradict each other:
- **Package A** makes the workspace private to **one** OS account (0700/0600, or a private ACL on Windows).
- **Separation of duties** needs **different** OS accounts, because one account reaches every key of its keychain.

So two reviewers with separate accounts cannot open the same workspace, and two reviewers who can open it cannot be told
apart. Activating B2 without settling this would give signatures, but no enforceable separation.

| Option | How | Assessment |
| --- | --- | --- |
| **A. Signed envelopes (recommended)** | The workspace stays with one account. Each reviewer signs on their own account or computer: they receive a request file with the exact line to sign, and return the signature. CIO Control checks and records it | Keeps Package A. No new hardware. One file exchange per decision; if the register moved in between, the request is made again |
| B. Hardware keys | Every reviewer has a FIDO2 or PIV key, used on the shared computer | Strongest, and best to use. Purchase, enrolment, and a different signature format to add |
| C. Shared workspace group | Loosen Package A to an OS group | Not recommended: reopens SEC-002 for the whole group, and any member can rewrite the files |

## 3. Limits, stated

- An OWNER enrols people. An OWNER who enrols a person who does not exist, with a key they hold themselves, can approve
  their own proposals. Control: the organisation reviews the reviewer register against its staff list.
- A register line does not yet prove that the enrolled person holds the key. To add with the enrolment screen.
- Someone who can rewrite the whole workspace, and holds the keys, is detected only through fingerprints kept elsewhere.
- A revoked reviewer who still has write access could date a decision before the revocation, if it is newer than the last
  signed line. A receipt taken at the time reveals it.
- Hardware keys (`HARDWARE`) are recorded as a level; nothing verifies the claim yet.

## 4. Decisions needed before activation

| ID | Decision | Recommendation |
| --- | --- | --- |
| B-D1 | Assurance for the pilot | `KEYCHAIN` |
| B-D2 | Quorum and maker-checker rules | Quorum 1, a proposal always required, one REJECT closes; confirm that only a PROPOSER may DEFER |
| B-D3 | First OWNER, and who keeps the GENESIS fingerprint | The institution's owner; fingerprint in the committee minutes |
| B-D4 | One-way signing upgrade, per workspace | Yes, opt-in, after a backup |
| B-D5 | Shared OS accounts | Refuse |
| **B-D6** (new) | How reviewers on separate accounts sign (§2) | Option A |
| C-D2 | `cryptography` and `keyring` as dependencies (shared with SEC-C) | Yes, as an optional extra, in the hash lock |

## 5. Remaining work after approval

1. Keychain storage, with refusal of insecure backends (shared with SEC-C).
2. The exchange chosen in B-D6.
3. `cio-control reviewers` commands: set up, enrol, change role, revoke, verify with the anchor.
4. Server and page: record signed decisions; show signer, assurance, disputed lines and `NOT_ENFORCEABLE`.
5. Backup, integrity check and receipts extended to `reviewers.jsonl`.
6. Independent review of the signature design before release.

**SOC 2:** CC6.1, CC6.2, CC6.3, PI1.3. No control is claimed until it is active and has run through the observation period.
