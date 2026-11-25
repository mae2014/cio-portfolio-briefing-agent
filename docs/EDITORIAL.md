# CIO Control — Editorial standard / Charte éditoriale

Status: reference for every visible text (screens, briefing, Control templates, Analyst templates).
Languages: English (default) and French. One language per screen, chosen by the user. Never mixed.

## 1. Voice

Write like the investment office of a large endowment writing to its committee: factual, short, specific.

1. **State the fact, then the number, then who acts.** "Private Equity is 2.25 pp above its maximum. Decision: Investment Committee."
2. **No defensive repetition.** The limits of the tool are stated once, in the footer and in *About this review*. Never repeat "draft, not approved", "not independently checked", "never executes" on every card.
3. **No commentary on the interface.** Not "Select a record to inspect it without losing your place". Write nothing, or "Use ↑ ↓ to move".
4. **No mechanical plurals.** Never "breach(es)", "condition(s)". Write "3 breaches", "1 breach", "No breach".
5. **No hedging adjectives.** Not "how far the underlying data can be trusted". Write "Data checks".
6. **One word per concept** (glossary, §4). Never a synonym for variety.
7. **Sentence case** for titles and buttons ("Review the briefing", not "Review IC Briefing"). No exclamation marks, no emoji.
8. **Verbs on buttons**, two or three words: "Record decision", "Open finding", "Export briefing".

## 2. Client data is quoted, never spliced

Text that comes from the user's files (asset-class names, manager names, notes, compliance descriptions) keeps its original language and is never inserted inside an interface sentence.

| Wrong | Right |
|---|---|
| "Gestionnaire Actions Sahel on manager watch list. Sous-performance de 60 pb… Next step: Entretien de suivi…" | Title: "Manager on watch list". Fields: **Manager** Gestionnaire Actions Sahel · **Note from file** "Sous-performance de 60 pb et départ du gérant principal" · **Next step from file** "Entretien de suivi et plan de remédiation" · **Owner** Équipe investissement · **Due** 28 Nov 2026 |
| "Compliance escalation: Commission de performance facturée deux fois" | Title: "Compliance item, high materiality". Field **Description from file**: "Commission de performance facturée deux fois" |

Labels such as "from file" mark the quote; the quote itself is never translated.

## 3. Formats (one rule everywhere: screen, briefing, exports, Control, Analyst)

| Item | English | Français |
|---|---|---|
| Amount in text and cards | 1.50 bn XAF · 230 m XAF · 45,000 XAF | 1,50 Md XAF · 230 M XAF · 45 000 XAF |
| Amount in tables | right-aligned, same unit for the whole column, unit in the header ("XAF m") | idem ("M XAF") |
| Full amount | only in *Details* and exports, never in brackets next to the short form | idem |
| Negative amount | −1.48 bn XAF (true minus sign) | −1,48 Md XAF |
| Percentage | 17.25 % in tables, 17.3 % in sentences | 17,25 % · 17,3 % |
| Difference of weights | +7.25 pp | +7,25 pts |
| Range | 5–15 % | 5–15 % |
| Date in text | 26 Nov 2026 | 26 nov. 2026 |
| Date in tables | 26 Nov 2026 | 26/11/2026 |
| Time | 17:00 (Douala) — local time of the review, zone named once | idem |
| ISO dates, UTC, offsets (+01:00) | *Details* only | idem |

The currency code always follows the amount. Thousands separator: comma (EN), thin space (FR).

## 4. Glossary — one term per concept

| Concept | English | Français | Never use |
|---|---|---|---|
| A rule outcome that needs attention | Finding | Constat | exception, item, issue, alert |
| The list of findings | Findings register | Registre des constats | exception register |
| A finding that awaits a human decision | Decision request | Demande de décision | review item, decision proposed |
| What the committee records | Decision | Décision | approval (unless the decision is Approve) |
| The four decisions | Approve · Reject · Defer · Escalate | Approuver · Rejeter · Reporter · Escalader | — |
| Outside min/max | Breach | Dépassement | violation |
| Within 1 pp of a bound | Watch | Vigilance | warning |
| Inside the range | Within range | Dans la fourchette | OK, compliant |
| Severity given by the file | Materiality: High / Medium / Low | Matérialité : élevée / moyenne / faible | rating, severity |
| No materiality in the file | Not rated | Non évalué | severity pending |
| Cash floor | Cash floor | Plancher de trésorerie | minimum cash, floor (alone) |
| Stress scenario | Stress scenario | Scénario de stress | stress test (alone) |
| The committee document | Committee briefing | Note au comité | IC briefing, IC memo |
| Status of the briefing | Draft | Projet | draft, not approved |
| The weekly run | Review | Revue | run (except in *Details*) |
| Data verification | Data checks | Contrôles des données | data quality, evidence |
| Machine-drafted text | Analyst summary | Synthèse de l'Analyste | AI-drafted, AI summary |

## 5. Where the limits are said (once)

- **Footer of every screen:** "Decision support. Figures come from your files; the system records decisions and executes nothing." / « Aide à la décision. Les chiffres proviennent de vos fichiers ; le système enregistre les décisions et n'exécute rien. »
- **Briefing, last section "Scope and limits"** / « Périmètre et limites »: what is not computed (performance attribution, market stress, look-through, FX), what is not verified (source values).
- **Analyst panel, one line:** "Drafted from fixed sentences; every figure checked against the review." / « Rédigé à partir de phrases fixes ; chaque chiffre est vérifié dans la revue. »

Everywhere else, these warnings are removed.

## 6. Rewrites of the current texts

| Screen | Current | English | Français |
|---|---|---|---|
| Overview intro | "where the portfolio stands against policy, what needs a decision, and how far the underlying data can be trusted." | Position against policy, decisions required, data checks. | Position face à la politique, décisions attendues, contrôles des données. |
| Overview alert | "Requires Investment Committee review" | Committee decision required | Décision du comité requise |
| Overview headline | "Private Equity, Obligations CEMAC, Cash outside their permitted range; projected cash below the 1.50B floor from 26 Nov; 1 high-materiality compliance item." | Three asset classes are outside their range. Cash falls below the 1.50 bn XAF floor from 26 Nov. One compliance item is rated high. | Trois classes d'actifs sont hors fourchette. La trésorerie passe sous le plancher de 1,50 Md XAF dès le 26 nov. Un point de conformité est de matérialité élevée. |
| Overview detail | "-1.48B XAF (-1,475,000,000), below zero. 7 items proposed for human review; 0 of 7 decided." | −1.48 bn XAF under the Combined scenario. 7 decisions requested, none recorded. | −1,48 Md XAF dans le scénario combiné. 7 décisions demandées, aucune enregistrée. |
| KPI | "Decisions proposed · 0 of 7 decided · draft, not approved" | Decision requests · 0 of 7 recorded | Demandes de décision · 0 sur 7 enregistrées |
| KPI | "Files passing their checks · All checks pass" | Data checks · 6 of 6 passed | Contrôles des données · 6 sur 6 réussis |
| KPI | "Open findings · 1 high · 9 severity pending" | Open findings · 1 high materiality · 9 not rated | Constats ouverts · 1 matérialité élevée · 9 non évalués |
| Prep path | "Four steps, in the order a reviewer would take them · 0 of 4 done on this device" | Committee preparation · 0 of 4 done | Préparation du comité · 0 sur 4 |
| Prep step | "Confirm the data holds" | Confirm data checks | Confirmer les contrôles |
| Analyst | "Drafted by AI · checked by Control · not approved" / "Off. No language model is called and nothing is sent." | Analyst summary — off. Nothing is sent until you enable it. | Synthèse de l'Analyste — désactivée. Rien n'est envoyé tant que vous ne l'activez pas. |
| Findings intro | "Select a record to inspect it without losing your place. Use ↑ ↓ to move and / to search. A rating appears only where your files give one." | Use ↑ ↓ to move, / to search. | ↑ ↓ pour naviguer, / pour chercher. |
| Finding title | "Projected cash below floor on 2026-11-26" | Cash below floor on 26 Nov 2026 | Trésorerie sous le plancher le 26 nov. 2026 |
| Finding next step | "Validate forecast and develop funding options; no movement instructed" | Validate the forecast and prepare funding options. | Valider la prévision et préparer des options de financement. |
| Finding next step | "Review and assign remediation; no automatic waiver" | Assign an owner and a remediation plan. | Désigner un responsable et un plan de correction. |
| Decision panel | "Cannot be edited or deleted; a correction is a new entry. Executes nothing." | Recorded decisions cannot be edited; a correction is a new decision. | Une décision enregistrée ne se modifie pas ; une correction est une nouvelle décision. |
| Decision panel | "A statement by people; the draft stays unapproved" | (remove) | (supprimer) |
| Briefing | "Items requiring human decisions / review: 7" | Decisions requested: 7 | Décisions demandées : 7 |
| Briefing | "Asset allocation: 3 breach(es), 1 watch condition(s)" | Allocation: 3 breaches, 1 on watch | Allocation : 3 dépassements, 1 en vigilance |
| Briefing | "Review policy breach: Private Equity; Review policy breach: Obligations CEMAC; Review policy breach: Cash" | Policy breaches to review: Private Equity, Obligations CEMAC, Cash. | Dépassements à examiner : Private Equity, Obligations CEMAC, Cash. |
| Briefing | "Net portfolio performance against benchmark: not calculated." | (move to "Scope and limits") | (déplacer dans « Périmètre et limites ») |
| Data checks | "6 of 6 source files are exactly the ones declared: … That does not prove their values are true." | 6 of 6 files match their fingerprint. | 6 fichiers sur 6 correspondent à leur empreinte. |
| Details | "uploaded by the user to the local workspace" | Added by the user | Ajouté par l'utilisateur |
| Chart axis | "0.00M" | 0 | 0 |

## 7. Languages

- **English and French**, complete and equal, selected in the header (EN / FR), remembered per user.
- The engine's briefing is produced in the language of the review.
- **Swahili: not now.** Institutional finance in Kenya and East Africa is conducted in English; a Swahili version would add translation and terminology risk on regulated wording without a buyer asking for it. Revisit if a client requires it.

## 8. Checks (to automate)

- No visible string outside the catalogues (en, fr).
- The French screen contains no English word from the catalogue, and the reverse.
- Words in the "Never use" column do not appear on any screen.
- Every amount, percentage and date on a screen goes through the single formatter.
