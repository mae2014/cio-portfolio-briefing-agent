# Weekly Portfolio Monitoring Briefing

**STATUS: DRAFT — requires authorized human review before distribution.**

**Institution:** Illustrative Investment Office (synthetic)
**Reporting period:** 2026-11-09 – 2026-11-13
**Data cutoff:** 2026-11-13T17:00:00+03:00
**Investment committee:** 2026-11-17
**Policy version (source metadata):** DEMO-IPS-001

> **SYNTHETIC DEMONSTRATION ONLY.** Invented data; not investment advice or an operational control. **UNVERIFIED INPUTS:** Source metadata does not certify these inputs. All findings require human validation.

## 1. Executive summary
- **Portfolio market value (input values):** 120,000,000 USD
- **Net portfolio performance vs. benchmark:** Not calculated. A flow-aware, approved methodology and validated beginning-of-period values are required.
- **Asset allocation:** 1 breach(es), 1 watch condition(s)
- **Asset-class concentration:** 0 cap breach(es)
- **Liquidity:** Constraint; 5,000,000 USD floor
- **Open compliance exceptions:** 2 (including 1 High)
- **Source-labelled closed compliance items:** 0 (closure not independently verified)
- **Manager watch-list items:** 1
- **Items requiring human decisions / review:** 4
- **Liquidity stress (3 deterministic scenarios):** worst is Combined, lowest projected cash -750,000 USD on 2026-12-01, **below zero**

## 2. Asset allocation
| Asset class | Target | Permitted range | Current | Drift | Allocation | Concentration cap | Concentration | Action |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Private Equity | 20.00% | 10.00–22.00% | 25.00% | +5.00 pp | BREACH | 45.00% | OK | Escalate for review |
| Fixed Income | 25.00% | 20.00–30.00% | 20.00% | -5.00 pp | WATCH | 45.00% | OK | Monitor |
| Public Equity | 40.00% | 35.00–45.00% | 40.00% | +0.00 pp | OK | 45.00% | OK | None |
| Real Assets | 10.00% | 5.00–15.00% | 10.00% | +0.00 pp | OK | 45.00% | OK | None |
| Cash | 5.00% | 3.00–10.00% | 5.00% | +0.00 pp | OK | 45.00% | OK | None |

## 3. Performance and risk
Reported asset-class returns are copied from inputs; excess return is the arithmetic difference in percentage points. **These values are not a verified portfolio time-weighted return or independently validated risk assessment.**
**Not provided or not independently reconciled:** market or multi-asset portfolio stress tests (only the deterministic cash-flow stress in section 4 is computed), factor exposures, leverage, counterparty and currency exposures, full fee reconciliations and conflict-of-interest checks. No conclusion about these risks is made.
| Asset class | Reported return | Reported benchmark | Excess return | Risk metric | Status |
| --- | --- | --- | --- | --- | --- |
| Public Equity | 0.80% | 0.70% | +0.10 pp | Not supplied | Unverified |
| Fixed Income | 0.10% | 0.15% | -0.05 pp | Not supplied | Unverified |
| Private Equity | 0.00% | 0.00% | +0.00 pp | Not supplied | Unverified |
| Real Assets | 0.20% | 0.25% | -0.05 pp | Not supplied | Unverified |
| Cash | 0.00% | 0.00% | +0.00 pp | Not supplied | Unverified |

## 4. Liquidity outlook
Projected cash begins at the supplied Cash asset-class market value. Inflows/outflows are forecasts, not confirmed settlements.
| Period | Inflows | Outflows | Net flow | Projected cash | Status |
| --- | --- | --- | --- | --- | --- |
| 2026-11-17 | 200,000 USD | 4,000,000 USD | -3,800,000 USD | 2,200,000 USD | CONSTRAINT |
| 2026-12-01 | 1,000,000 USD | 500,000 USD | 500,000 USD | 2,700,000 USD | CONSTRAINT |

### Liquidity stress (deterministic scenarios)
Each scenario scales every supplied forecast flow: outflows are multiplied, inflows reduced by a haircut. Starting cash and floor are unchanged. These are **not** probabilistic estimates and do not model the market liquidity of non-cash assets.
| Scenario | Outflows | Inflows | Lowest projected cash | On | First floor breach | Funding gap to floor |
| --- | --- | --- | --- | --- | --- | --- |
| Capital calls +50% | ×1.5 | −0% | 200,000 USD | 2026-11-17 | 2026-11-17 | 4,800,000 USD |
| Distributions withheld | ×1 | −100% | 1,500,000 USD | 2026-12-01 | 2026-11-17 | 3,500,000 USD |
| Combined | ×1.5 | −100% | -750,000 USD (negative) | 2026-12-01 | 2026-11-17 | 5,750,000 USD |
Funding gap = amount needed to keep the lowest projected cash at the 5,000,000 USD floor. No funding action is instructed.

## 5. Manager and operational updates
| Manager | Status | Material update | Watch list | Action / owner | Due |
| --- | --- | --- | --- | --- | --- |
| Credit Fund Alpha | Active | Reporting delay and operational controls under review | yes | Request remediation evidence / Investment Operations | 2026-11-20 |
| Equity Manager Beta | Active | Quarterly update received | no | No action / Investment Team | 2026-12-01 |

## 6. Compliance and risk exceptions
Priority is based on the **provided** materiality labels (High → Medium → Low), then due date. Root causes are not inferred.
| ID / category | Exception | Policy / limit | Observed | Materiality | Root cause | Owner / due | Source ref |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CMP-002 / Fees | Unreconciled fee invoice | Invoice approved before payment | Review pending | High | Unknown | Finance / 2026-11-17 | invoice-002 |
| CMP-001 / Operations | Delayed manager reporting | Manager reporting on time | 10 days late | Medium | Unknown | Compliance / 2026-11-18 | manager-letter-001 |

## 7. Decisions and human review required
| Decision | Recommended next step | Owner | Authority | Deadline | Rationale |
| --- | --- | --- | --- | --- | --- |
| Review policy breach: Private Equity | Assess options. The system does not authorise any trade. | Investment Committee | Check IPS / IC authority | 2026-11-17 | 25.00% against 10.00–22.00% range |
| Liquidity shortfall review | Validate forecast and develop funding options; no movement instructed | Treasury / CIO | Human approval per local policy | 2026-11-17 | Projected cash 2,200,000 USD below floor 5,000,000 USD |
| Manager watch: Credit Fund Alpha | Request remediation evidence | Investment Operations | Human review | 2026-11-20 | Reporting delay and operational controls under review |
| Compliance escalation: CMP-002 | Review and assign remediation; no automatic waiver | Finance | Confirm authority with Compliance | 2026-11-17 | Unreconciled fee invoice |

**Execution boundary:** This tool never executes trades, transfers cash, terminates managers, approves exceptions, or grants any delegated authority.
**Approval state:** DRAFT_UNAPPROVED. Neither electronic signatures nor approval records are managed by this program.

## 8. Open items from prior week
Not provided in the supplied data. **Do not interpret this as zero outstanding items.**

## Data lineage and limitations
- Read-only local inputs: `portfolio.csv`, `policy.csv`, `liquidity.csv`, `managers.csv`, `compliance.csv`, `meta.json`.
- Source data type: synthetic_demo. Source verification flag: False.
- Performance method: asset-class period-return inputs only; portfolio TWR not calculated.
- A required `data_manifest.json` records declared source, owner, timestamp, classification and expected SHA-256 of each input.
- Allocation percentages use current provided values; no look-through holdings, FX conversion, derivatives, commitments, or leverage treatment.
- This report does not assess legal compliance with institution-specific obligations and has not been independently reconciled to custodians.
