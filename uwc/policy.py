"""Credit policy as explicit, testable rules."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class RuleResult:
    rule: str
    passed: bool
    value: str
    threshold: str
    severity: str  # hard | soft


@dataclass
class CreditPolicy:
    max_dti: float = 0.43
    min_income_verification: float = 0.85
    max_nsf_overdraft_90d: int = 3
    allow_short_term_credit: bool = False
    min_avg_balance_in_payments: float = 1.0

    def evaluate(self, m: dict, app: dict, new_payment: float) -> list[RuleResult]:
        income = m["verified_income_monthly"]
        dti = (m["housing_monthly"] + m["debt_payments_monthly"] + new_payment) / income if income > 0 else float("inf")
        verification = income / app["stated_monthly_income"] if app["stated_monthly_income"] else 0.0
        m["dti_with_new_loan"] = dti
        m["income_verification_ratio"] = verification
        return [
            RuleResult("Debt-to-income incl. new loan", dti <= self.max_dti, f"{dti:.0%}", f"≤ {self.max_dti:.0%}", "hard"),
            RuleResult("NSF / overdraft events (90 days)", m["nsf_overdraft_count"] <= self.max_nsf_overdraft_90d,
                       str(m["nsf_overdraft_count"]), f"≤ {self.max_nsf_overdraft_90d}", "hard"),
            RuleResult("Verified vs. stated income", verification >= self.min_income_verification,
                       f"{verification:.0%}", f"≥ {self.min_income_verification:.0%}", "soft"),
            RuleResult("Payday / short-term credit use", self.allow_short_term_credit or m["short_term_credit_events"] == 0,
                       str(m["short_term_credit_events"]), "0", "soft"),
            RuleResult("Average balance covers new payment", m["avg_balance"] >= self.min_avg_balance_in_payments * new_payment,
                       f"${m['avg_balance']:,.0f}", f"≥ ${new_payment * self.min_avg_balance_in_payments:,.0f}", "soft"),
        ]
