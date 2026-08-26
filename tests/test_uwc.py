import pandas as pd
import pytest

from uwc import UnderwritingCopilot, monthly_payment
from uwc.analysis import analyze, categorize, detect_recurring
from uwc.data import risky_applicant, solid_applicant


def test_amortization_matches_known_value():
    assert monthly_payment(10_000, 0.12, 36) == pytest.approx(332.14, abs=0.01)
    assert monthly_payment(1_200, 0.0, 12) == pytest.approx(100.0)


@pytest.mark.parametrize(
    "desc,amount,expected",
    [
        ("ACME CORP PAYROLL DIR DEP", 2600, "income_payroll"),
        ("UBER DRIVER PAYOUT", 150, "income_gig"),
        ("SPEEDY CASH LOAN DEPOSIT", 500, "short_term_credit"),
        ("SPEEDY CASH LOAN REPAYMENT", -575, "short_term_credit"),
        ("OAKWOOD APTS RENT", -1650, "housing"),
        ("ALLY AUTO LOAN PMT", -385, "debt_payment"),
        ("NSF FEE", -35, "fees"),
        ("RENT REFUND", 200, "other_income"),
    ],
)
def test_categorize(desc, amount, expected):
    assert categorize(desc, amount) == expected


def test_biweekly_payroll_detected_as_recurring():
    _, stmt = solid_applicant()
    rec = detect_recurring(stmt)
    payroll = rec[rec.source.str.contains("PAYROLL")].iloc[0]
    assert payroll.regular and payroll.median_interval_days == 14


def test_solid_applicant_suggested_for_approval():
    app, stmt = solid_applicant()
    f = UnderwritingCopilot().run(app, stmt)
    assert f.recommendation == "APPROVE-SUGGESTED"
    assert all(r.passed for r in f.rules)
    assert f.metrics["income_verification_ratio"] > 0.9


def test_risky_applicant_flags():
    app, stmt = risky_applicant()
    f = UnderwritingCopilot().run(app, stmt)
    assert f.recommendation == "DECLINE-SUGGESTED"
    failed = {r.rule for r in f.rules if not r.passed}
    assert "Verified vs. stated income" in failed
    assert "NSF / overdraft events (90 days)" in failed
    assert any("payday" in fl for fl in f.flags)


def test_irregular_gig_income_not_counted():
    entries = [
        (pd.Timestamp("2026-08-05"), "UBER DRIVER PAYOUT", 900.0),
        (pd.Timestamp("2026-08-20"), "UBER DRIVER PAYOUT", 900.0),
        (pd.Timestamp("2026-10-28"), "OTHER", 1.0),
    ]
    df = pd.DataFrame(entries, columns=["date", "description", "amount"])
    df["balance"] = df["amount"].cumsum()
    m = analyze(df)
    assert m["gig_income_monthly"] > 0 and not m["gig_income_consistent"]
    assert m["verified_income_monthly"] == 0


def test_copilot_never_decides():
    app, stmt = solid_applicant()
    assert UnderwritingCopilot().run(app, stmt).status == "ready for underwriter decision"


def test_memo_sections():
    app, stmt = risky_applicant()
    memo = UnderwritingCopilot().run(app, stmt).memo()
    for s in ["## Income", "## Obligations and cash flow", "## Policy checks", "## Flags for the underwriter", "## Copilot trace"]:
        assert s in memo
