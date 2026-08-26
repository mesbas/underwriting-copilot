"""The copilot: runs the analysis tools, applies policy, flags issues and drafts the memo.

It prepares the credit file for an underwriter. It never makes the final
credit decision.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from .analysis import analyze, monthly_payment
from .policy import CreditPolicy, RuleResult


@dataclass
class CreditFile:
    application: dict
    metrics: dict
    new_payment: float
    rules: list[RuleResult]
    flags: list[str]
    recommendation: str
    trace: list[str] = field(default_factory=list)
    status: str = "ready for underwriter decision"

    def memo(self) -> str:
        a, m = self.application, self.metrics
        lines = [
            f"# Credit memo: {a['applicant']}",
            "",
            f"**Request:** ${a['requested_amount']:,.0f} over {a['term_months']} months at {a['apr']:.1%} APR "
            f"for {a['purpose']}. Estimated payment ${self.new_payment:,.2f}/month.",
            "",
            f"**Copilot recommendation:** {self.recommendation}  ",
            f"**Status:** {self.status}",
            "",
            "## Income",
            "",
            f"- Stated: ${a['stated_monthly_income']:,.0f}/month",
            f"- Verified from statements: ${m['verified_income_monthly']:,.0f}/month "
            f"({m['income_verification_ratio']:.0%} of stated)",
            f"  - Payroll: ${m['payroll_income_monthly']:,.0f}/month",
            (
                f"  - Gig / variable: ${m['gig_income_monthly']:,.0f}/month "
                f"({'counted, present every month' if m['gig_income_consistent'] else 'not counted, not present every month'})"
                if m["gig_income_monthly"] > 0
                else "  - Gig / variable: none"
            ),
            "",
            "## Obligations and cash flow",
            "",
            f"- Housing ${m['housing_monthly']:,.0f}/month, existing debt payments ${m['debt_payments_monthly']:,.0f}/month",
            f"- DTI including the new loan: {m['dti_with_new_loan']:.0%}",
            f"- Average daily balance ${m['avg_balance']:,.0f}, minimum ${m['min_balance']:,.0f}, "
            f"{m['days_negative']} day(s) negative",
            f"- NSF / overdraft events: {m['nsf_overdraft_count']}, payday-style credit events: {m['short_term_credit_events']}",
            "",
            "## Policy checks",
            "",
            "| Rule | Result | Value | Threshold | Severity |",
            "|---|---|---|---|---|",
        ]
        lines += [f"| {r.rule} | {'pass' if r.passed else '**FAIL**'} | {r.value} | {r.threshold} | {r.severity} |" for r in self.rules]
        lines += ["", "## Flags for the underwriter", ""]
        lines += [f"- {f}" for f in self.flags] or ["- None"]
        lines += ["", "## Copilot trace", ""] + [f"{i}. {t}" for i, t in enumerate(self.trace, 1)]
        return "\n".join(lines) + "\n"


class UnderwritingCopilot:
    def __init__(self, policy: CreditPolicy | None = None):
        self.policy = policy or CreditPolicy()

    def run(self, application: dict, statement: pd.DataFrame) -> CreditFile:
        trace = [f"loaded {len(statement)} transactions, {statement['date'].min().date()} to {statement['date'].max().date()}"]
        m = analyze(statement)
        trace.append("categorized transactions and computed income, obligations and balance metrics")

        rec = m["recurring_deposits"]
        if len(rec):
            regular = rec[rec["regular"]]
            trace.append(
                "recurring deposits: "
                + (", ".join(f"{r.source} every ~{r.median_interval_days:.0f}d" for r in regular.itertuples()) or "none on a regular schedule")
            )

        payment = monthly_payment(application["requested_amount"], application["apr"], application["term_months"])
        trace.append(f"computed amortized payment ${payment:,.2f}/month")
        rules = self.policy.evaluate(m, application, payment)
        trace.append(f"evaluated {len(rules)} policy rules: {sum(not r.passed for r in rules)} failed")

        flags = self._flags(m, application)
        hard_fail = any(not r.passed and r.severity == "hard" for r in rules)
        soft_fail = any(not r.passed and r.severity == "soft" for r in rules)
        recommendation = "DECLINE-SUGGESTED" if hard_fail else "REFER" if soft_fail else "APPROVE-SUGGESTED"
        trace.append(f"recommendation: {recommendation}")
        return CreditFile(application, m, payment, rules, flags, recommendation, trace)

    @staticmethod
    def _flags(m: dict, app: dict) -> list[str]:
        flags = []
        if m["income_verification_ratio"] < 0.85:
            flags.append(
                f"Stated income ${app['stated_monthly_income']:,.0f}/month is not supported by deposits "
                f"(${m['verified_income_monthly']:,.0f}/month verified). Request pay stubs or tax returns."
            )
        if m["gig_income_monthly"] > 0 and not m["gig_income_consistent"]:
            flags.append("Gig income is irregular month to month and was excluded from verified income.")
        if m["short_term_credit_events"]:
            flags.append(f"{m['short_term_credit_events']} payday-lender transactions suggest short-term liquidity stress.")
        if m["nsf_overdraft_count"]:
            flags.append(f"{m['nsf_overdraft_count']} NSF/overdraft fees in 90 days.")
        if m["days_negative"]:
            flags.append(f"Account balance was negative on {m['days_negative']} day(s).")
        return flags
