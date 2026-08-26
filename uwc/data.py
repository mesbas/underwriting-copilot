"""Synthetic 90-day bank statements and loan applications for two applicants."""

from __future__ import annotations

import numpy as np
import pandas as pd

START = pd.Timestamp("2026-08-01")
DAYS = 90


def _statement(entries: list[tuple[pd.Timestamp, str, float]], opening: float) -> pd.DataFrame:
    df = pd.DataFrame(entries, columns=["date", "description", "amount"]).sort_values("date", kind="stable", ignore_index=True)
    df["amount"] = df["amount"].round(2)
    df["balance"] = (opening + df["amount"].cumsum()).round(2)
    return df


def _monthly(day: int):
    return [START + pd.DateOffset(months=m, days=day - 1) for m in range(3)]


def solid_applicant(seed: int = 1) -> tuple[dict, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    e = []
    for k in range(7):
        e.append((START + pd.Timedelta(days=4 + 14 * k), "ACME CORP PAYROLL DIR DEP", 3100.00))
    for d in _monthly(1):
        e.append((d, "OAKWOOD APTS RENT", -1650.00))
    for d in _monthly(8):
        e += [(d, "COMED ELECTRIC", -float(rng.uniform(90, 130))), (d, "NICOR GAS", -float(rng.uniform(40, 70)))]
    for d in _monthly(15):
        e += [(d, "ALLY AUTO LOAN PMT", -385.00), (d, "CHASE CARD PMT", -300.00), (d, "NETFLIX", -15.49)]
    for k in range(13):
        e.append((START + pd.Timedelta(days=2 + 7 * k), "JEWEL OSCO", -float(rng.uniform(80, 160))))
    for _ in range(14):
        e.append((START + pd.Timedelta(days=int(rng.integers(0, DAYS))), "RESTAURANT", -float(rng.uniform(20, 70))))
    app = {
        "applicant": "Jordan Rivera",
        "stated_monthly_income": 6500.0,
        "requested_amount": 12000.0,
        "term_months": 36,
        "apr": 0.119,
        "purpose": "debt consolidation",
    }
    return app, _statement(e, opening=3200.0)


def risky_applicant(seed: int = 2) -> tuple[dict, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    e = []
    for day in sorted(rng.choice(DAYS, size=50, replace=False)):
        src = rng.choice(["UBER DRIVER PAYOUT", "DOORDASH DASHER PAY"])
        e.append((START + pd.Timedelta(days=int(day)), src, float(rng.uniform(90, 260))))
    for d in _monthly(1):
        e.append((d, "MAPLE RIDGE RENT", -1400.00))
    for d in _monthly(10):
        e += [(d, "COMED ELECTRIC", -float(rng.uniform(80, 120))), (d, "TMOBILE", -85.00)]
    for d in _monthly(20):
        e += [(d, "CAPITAL ONE CARD PMT", -150.00), (d, "SANTANDER AUTO LOAN PMT", -320.00)]
    e += [
        (START + pd.Timedelta(days=24), "SPEEDY CASH LOAN DEPOSIT", 500.00),
        (START + pd.Timedelta(days=38), "SPEEDY CASH LOAN REPAYMENT", -575.00),
        (START + pd.Timedelta(days=55), "SPEEDY CASH LOAN DEPOSIT", 500.00),
        (START + pd.Timedelta(days=69), "SPEEDY CASH LOAN REPAYMENT", -575.00),
    ]
    for day in [27, 28, 58, 59, 85]:
        e.append((START + pd.Timedelta(days=day), "NSF FEE" if day % 2 else "OVERDRAFT FEE", -35.00))
    for k in range(13):
        e.append((START + pd.Timedelta(days=3 + 7 * k), "ALDI", -float(rng.uniform(60, 120))))
    app = {
        "applicant": "Sam Patel",
        "stated_monthly_income": 4500.0,
        "requested_amount": 8000.0,
        "term_months": 24,
        "apr": 0.219,
        "purpose": "car repair",
    }
    return app, _statement(e, opening=1800.0)
