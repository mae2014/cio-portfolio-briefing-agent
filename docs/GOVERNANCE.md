# Governance and control framework

**Purpose:** Supervised decision support and draft committee reporting. **Not** an investment manager, execution engine or legal/compliance determination service.

## Principles

1. **Human accountability.** An authorized investment professional must review every output before distribution. A draft cannot approve itself.
2. **No transactions.** No placing trades, submitting orders, transferring funds, terminating managers or changing policy. There is no transaction connector.
3. **Authority checks.** The CLI produces review recommendations only. Actual delegation must be established against the organization's signed investment policy and governance charter.
4. **Source provenance.** Every required source file has a manifest entry with system, owner, timestamp, classification and hash. File classification is mandatory.
5. **Fail closed.** Missing, stale, inconsistent or altered input blocks briefing generation. The CLI exits non-zero and attempts a `BLOCKED_DATA_QUALITY` audit evidence record.
6. **No suppressed risk.** Disclose reported compliance breaches, liquidity constraints, concentration and manager concerns; disclose *missing* leverage, fee, conflict, FX and downside-stress data as unknown, not safe.
7. **Separation of duties.** In a production deployment, preparer, policy custodian and approving officer should have distinct authorizations, with all review decisions recorded in controlled systems.

## The Control

1. **Blocking.** Any agent that writes for the committee must call `control_text` before display. No accepted and recorded verdict means no text. This must exist before any agent that writes with a language model.
2. **Sourced figures only.** Every figure is a formatted reference to the saved run, which the Control reads itself.
3. **No self-correction.** A refused text is returned with its reasons; the Control never rewrites it.
4. **Recorded.** Each verdict is added to `controls.jsonl` with fingerprints of the text, the run and the rules.
5. **Changing the rules is a governance decision.** `config/control.yaml` defines what may be cited and said; its fingerprint is in every verdict.
6. **Not a substitute for review.** It does not judge whether a figure is used in the right sense, nor every paraphrase. It cannot bind code that does not call it.

**The list of refused wording is a floor, not a guarantee.** It stops known formulations in English and French; a paraphrase it does not list can pass, as two reviews of this list have shown. Passing the Control therefore never means that a text is free of advice, approval or promise. Two further safeguards are required:

- **Controlled templates.** Future writing agents must produce text from reviewed, versioned templates whose wording is fixed, filling in only sourced references. Free prose from a language model is not acceptable input on the strength of the Control alone.
- **Human review.** An authorized person must read every text before it reaches the committee, whatever the verdict.

## The Analyst

1. **Off until consent.** A named person consents per workspace after seeing the fields, the exact message and the provider. The register is append-only and hash-chained; the name is self-declared. Consent lapses if the provider, the model or the fields change, and can be revoked; a reply that arrives after a revocation is discarded.
2. **Controlled templates, no prose.** The model arranges reviewed sentences; it cannot write a word or a figure that is displayed. Each sentence cites only its own object, so a maximum cannot be passed off as a current weight.
3. **The Control is the only way out.** No accepted and recorded verdict, no text. One retry, then abandoned.
4. **Nothing suppressed.** A summary that leaves out an allocation or concentration breach, or a kind of finding, is refused.
5. **Data minimisation.** Names and free text are never sent: they are confidential and could carry instructions to the model. Figures, dates and statuses are sent.
6. **Traceable.** Every call is journaled before it is made (model, tokens, prompt fingerprint, outcome), without client data, and counted against caps.
7. **Human review remains mandatory.** Every draft is labelled "Drafted by AI · checked by Control · not approved". The choice and order of sentences is the model's, and is not verified.

Changing a template, the fields sent or the caps is a governance decision. Before any use on real data, the institution must approve the provider, its retention terms and the transfer of these figures.

## State and distribution

```mermaid
stateDiagram-v2
    [*] --> Validation
    Validation --> Blocked: invalid data
    Validation --> Draft: valid data
    Draft --> ExternalReview: human handoff
    ExternalReview --> Approved: separately governed approval
    ExternalReview --> Challenged: remediation requested
```

`Approved` is **external future workflow**, not a state that this CLI can create. The workspace can *record* what committee members declare (Approve, Reject, Defer, Escalate) beside a saved review; the author is self-declared, so such a record is neither an authenticated approval nor an authorization, and the run stays `DRAFT_UNAPPROVED`. No output from this repository should be distributed as approved by itself.

### Register receipts

The decision register is hash-chained: a change to any line that another line already follows is detected. **The last line and a truncation are detected only against a receipt kept elsewhere.** A person with access to the folder can turn the last *Defer* into *Approve*, or remove the last decisions, and the file is still a valid chain; a backup archive rebuilt with its manifest would restore without complaint.

After each recorded decision, the interface shows the register receipt (12 characters of the fingerprint, and the time of the decision); the committee note prints it at its foot. The governance step is human: **write the receipt in the minutes, or send it by e-mail, at the meeting.** Check it later in Data checks or with `cio-control verify --expect <review>=<fingerprint>`, and give it to `restore` when restoring an archive. *Lines removed or rewritten after this receipt* means the register no longer contains the state the committee saw: keep the workspace as it is and compare it with the last backup.

The same receipt covers the review's Control journal and the Analyst call journal: each decision records where both journals stood when it was made, so removing or rewriting their lines afterwards is detected, and a forger who also rewrites the decisions to hide it no longer matches the receipt.

Limits: the 12-character form resists changes that do not aim at it, not a forger with large computing means (the full fingerprint, in Details, is accepted too). Control verdicts and Analyst calls recorded after the last decision are covered only once another decision is recorded; the Analyst consent register is not covered by the receipt.

## Confidentiality and retention

Input portfolios, manager reports and exceptions can contain confidential information. Production files must not be committed to Git, copied into unapproved AI services or stored without institution-managed encryption, access controls and retention rules. The included sample is entirely synthetic.

## Audit evidence claim

This prototype records timestamped JSON in `output/audit/`, using unique names and exclusive creation. Each record holds observed source hashes, rule version, exceptions, draft hash and the `DRAFT_UNAPPROVED` flag. **This is not an immutable audit trail.** Administrators can still alter local storage. Immutable retention requires separate controlled infrastructure and verification.

## Go/no-go before production

- Signed IPS and delegation matrix mapped to rules and approvals.
- Custody reconciliation and authorized source provenance.
- Instrument-level risk, market data, valuation and FX methodology.
- Authenticated reviewer identity, maker-checker approval and distribution controls.
- Tamper-resistant logging, key management, disaster recovery and tested incident response.
- Independent finance, risk, compliance and security sign-off.
