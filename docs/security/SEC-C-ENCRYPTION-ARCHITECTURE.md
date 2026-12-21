# SEC-C: encryption, migration, key custody and recovery (SEC-007) — for approval

**Status, 21 Dec 2026 (evening).** The owner approved **stage 1 only**. It is implemented and tested on the unreleased
branch `sec/b2-c1` (`SEC-B2-C1-IMPLEMENTATION.md`). Release needs an independent cryptographic review and recovery tests
on every platform. **Stage 2 is not authorised and not active.** `test_backup_is_encrypted` stays a strict xfail
(it checks the default backup; encryption is opt-in). This consolidates the revision of 16 Dec 2026 and corrects four
points of it (§8). The recovery code is implemented as 56 base-32 characters, not 24 words (see the implementation record).

## 1. Decision requested

Approve **stage 1 only**: encrypted backups. Decide stage 2 (the live workspace) after stage 1 has been used and
independently reviewed.

| Stage | Protects | Touches existing data | Reversible |
| --- | --- | --- | --- |
| **1. Encrypted backups** | Lost media, synced folders, shared storage | No: new archives only | Yes: old archives still restore, and plaintext archives can still be written |
| **2. Encrypted workspace** | A copied disk or folder, when the owner is not logged in | Yes: every review and journal | Only through the migration's own rollback |

Until stage 2, full-disk encryption (CUST-01) remains the control for the live workspace. Neither stage protects against
a program running as the user (LIM-01).

## 2. Keys

| Key | Use | Kept |
| --- | --- | --- |
| Data key (DEK), 256 bits, one per archive or file | AES-256-GCM, for that object only | Wrapped only |
| Workspace key (KEK), 256 bits | Wraps data keys (AES key wrap, RFC 3394) | OS keychain |
| Recovery key (RK) | Wraps the KEK, nothing else | Never stored; derived from the 24-word code |
| Signing keys (SEC-B2) | Sign, never encrypt | Keychain, per reviewer |

Libraries: `cryptography` and `keyring`, both maintained, as an optional extra in the hash lock. No home-made primitive.

## 3. Archive format v2

```
magic "CIOENC2" · header · key block · chunk 1 · chunk 2 · … · final chunk
```

- **Header, immutable:** format, algorithm, workspace id, archive id, chunk size, nonce prefix. It is the associated data
  of every chunk: changing it makes decryption fail.
- **Key block, replaceable:** the DEK wrapped by the KEK, the KEK wrapped by the RK, the KEK version, the archive id.
  Authenticated with HMAC-SHA256 under a key derived from the DEK (HKDF, its own label). Rotation rewrites this block only.
- **Chunks:** 1 MiB, each with its own nonce (prefix, counter, last-chunk flag). Truncation, reordering and extension are
  detected. A chunk is used only after its tag verifies, so memory stays constant whatever the archive's size.
- **Inside:** today's ZIP with its SHA-256 manifest, unchanged. The Package A limits (size, ratio, names, free space)
  still apply after decryption.
- Without a key, only the workspace id, the archive id and the size can be read.

## 4. Key custody

- The KEK is in the OS keychain: macOS Keychain, Windows Credential Manager, or an unlocked Secret Service.
- **Fail closed:** plaintext, file-based and null keyring backends are refused by name; encryption then cannot be enabled.
- The recovery code (24 words, 256 random bits) is shown once. The institution keeps it: not Systelia, and not on this
  computer. **Systelia cannot recover anything.**
- Two people should know where the code is kept (recommendation: a sealed envelope in the institution's safe).

| Lost | Consequence |
| --- | --- |
| Computer or keychain | Restore elsewhere with the code |
| Code | New code issued together with a new workspace key (independent review F-02: re-wrapping the same key under a new code does not revoke an exposed code); archives in the backup folder are re-wrapped, copies elsewhere keep the old code and are treated as exposed |
| **Both** | **Encrypted archives are permanently unreadable** |

## 5. Rotation and compromise

- `keys rotate`: new KEK; the key block of every archive in the backup folder is rewritten; data is not re-encrypted.
- Rotation does **not** reach copies made earlier: whoever holds the old KEK and an old copy can read it.
- After a compromise: `keys rekey` re-encrypts under new data keys, then the old copies must be destroyed.

## 6. Migration

**Stage 1** has none. Encryption applies to new archives. Existing plaintext archives are listed, never rewritten or
deleted; they still restore, marked "unencrypted archive".

**Stage 2**, one review at a time, journalled:

1. Encrypt into `reviews/.migrating-<id>-<random>/`; sync to disk.
2. Decrypt it again and compare every SHA-256 with the original.
3. Journal `MIGRATING` with the hashes; sync.
4. Rename the original to `reviews/.plaintext-<id>-<random>`, then the encrypted folder to `reviews/<id>`; sync.
5. Journal `MIGRATED`; sync.

| Interrupted | On restart |
| --- | --- |
| Before 4 | The original is in place: the staging folder is reported, the review starts again |
| Between the two renames | The original is renamed back |
| Before 5 | The encrypted hashes are checked, then `MIGRATED` is written |

- The plaintext originals are deleted **only** when the owner confirms, after a backup and a recovery drill.
- Deleting is not erasing on an SSD: full-disk encryption covers the remains.
- Hash chains and receipts are computed on the plaintext, so **every existing receipt stays valid**.

## 7. Recovery drill: part of acceptance

1. `encryption verify-recovery` checks the code and changes nothing. Required once at set-up.
2. On a computer with an empty keychain, restore an archive with the code only.
3. Every chain verifies and every receipt matches.
4. The record (date, archive id, people, result) is kept as SOC 2 evidence. Then twice a year.

## 8. Corrections to the revision of 16 December

| Point | Before | Now, and why |
| --- | --- | --- |
| Key block of an archive | Keys in a separate `keys.json`; rotation "in every v2 archive header", itself called immutable | The key block travels **in** the archive, outside the immutable header. An archive must open on another computer, and the two statements contradicted each other |
| Manifest authentication | HMAC key derived from the KEK | Derived from the DEK, so recovery by code and by keychain check the same value |
| Recovery code derivation | scrypt | HKDF. The code is 256 random bits: slow hashing protects weak passphrases and adds nothing here. scrypt comes back only if passphrases are chosen (C-D1) |
| `.plaintext-*` and `.migrating-*` folders | Not mentioned in backups | Excluded from backups and reported by `verify`, otherwise a backup could carry the plaintext |

## 9. Acceptance tests

- `test_backup_is_encrypted` passes and loses its marker; no client value is readable in the archive.
- Wrong key, altered header, key block or chunk, truncated, reordered or extended file: clean refusal, nothing written.
- Version 1 archives still restore. Constant memory on a 2 GiB archive.
- Insecure keyring refused. Real keychain exercised on macOS and Windows CI.
- Published test vectors for each primitive, and one pinned archive that must always open.
- Stage 2: a fault injected at each step of §6; no state without a readable review.

## 10. Decisions

| ID | Decision | Recommendation |
| --- | --- | --- |
| C-D0 (new) | Scope: stage 1 now, stage 2 later | Stage 1 |
| C-D1 | Keychain and recovery code, passphrase, or both | Keychain and recovery code |
| C-D2 | `cryptography` and `keyring` as an optional extra | Yes |
| C-D3 | Default for new installations | Opt-in for the pilot, default after the review |
| C-D4 | Who keeps the code; drill frequency | The institution, two people aware; twice a year |
| C-D5 | Stage 2 in the pilot | No: full-disk encryption required instead |
| C-D6 (new) | Independent cryptographic reviewer, named before release | Required |

**SOC 2:** C1.1, C1.2, CC6.1, A1.2.
