# Underwriting Copilot

A copilot for small-dollar consumer lending. It reads 90 days of bank transactions, checks stated income against actual deposits, computes debt-to-income with the new loan, spots cash-flow stress (NSFs, overdrafts, payday loans, negative balances), applies credit policy, and drafts a credit memo. **The underwriter makes the decision.**

Part of an applied line of work that builds on [AI-Driven Creditworthiness Analytics](https://github.com/mesbas/ai-creditworthiness-alt-data): that repo shows cash-flow data improves credit models, and this one shows how it fits into an underwriter's day-to-day work.

## What the copilot does

```mermaid
flowchart LR
    S[Bank statement<br/>90 days] --> C[Categorize transactions]
    C --> I[Income verification<br/>recurring-deposit cadence]
    C --> O[Obligations:<br/>housing, debt]
    C --> R[Stress signals:<br/>NSF, overdraft, payday, negative days]
    A[Application] --> P[Amortized payment]
    I & O & R & P --> POL{Credit policy<br/>hard + soft rules}
    POL --> M[Credit memo<br/>+ flags + trace]
    M --> U[Underwriter decides]
```

Details that matter in underwriting:

- **Income from cadence, not calendar sums.** A biweekly paycheck is 26 a year, not two a month. The copilot detects recurring deposits and annualizes them from the actual interval between them.
- **Variable income must be consistent.** Gig income counts only if it shows up every month in the window.
- **Hard vs. soft rules.** A hard failure (DTI, NSF count) suggests a decline. A soft failure (income mismatch, payday use, thin balance) routes the file to a person.
- **Every number has a source.** The memo ends with a trace of each tool that ran.

## Quick start

```bash
pip install -e ".[dev]"
python -m uwc.demo
pytest
```

| | Jordan (salaried) | Sam (gig income) |
|---|---|---|
| Stated income | $6,500/mo | $4,500/mo |
| Verified from deposits | $6,740/mo (104%) | $2,872/mo (64%) |
| DTI incl. new loan | 41% | 80% |
| NSF / overdraft, payday events | 0, 0 | 5, 4 |
| Copilot recommendation | APPROVE-SUGGESTED | DECLINE-SUGGESTED |

Sam's memo flags what an underwriter needs to follow up on, for example: *"Stated income $4,500/month is not supported by deposits ($2,872/month verified). Request pay stubs or tax returns."*

## Customizing policy

```python
from uwc import UnderwritingCopilot
from uwc.policy import CreditPolicy

copilot = UnderwritingCopilot(CreditPolicy(max_dti=0.40, max_nsf_overdraft_90d=1))
file = copilot.run(application, statement_df)   # statement: date, description, amount, balance
print(file.memo())
```

## Roadmap

- Plaid / MX transaction ingestion
- LLM-assisted categorization for unrecognized merchants, with the rule engine as fallback
- Document checks (pay stub vs. deposit matching)

## License

MIT
