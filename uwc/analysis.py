"""Deterministic bank-statement analysis tools."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

CATEGORY_RULES: list[tuple[str, str, str]] = [
    # (category, regex on description, sign: "+" deposits, "-" debits, "*" either)
    ("short_term_credit", r"SPEEDY CASH|PAYDAY|CASH ADVANCE", "*"),
    ("income_payroll", r"PAYROLL|DIR DEP|SALARY", "+"),
    ("income_gig", r"UBER|LYFT|DOORDASH|INSTACART|GRUBHUB", "+"),
    ("fees", r"NSF|OVERDRAFT|RETURNED ITEM", "-"),
    ("housing", r"RENT|MORTGAGE", "-"),
    ("debt_payment", r"LOAN PMT|CARD PMT|AUTO", "-"),
    ("utilities", r"ELECTRIC|GAS|WATER|TMOBILE|VERIZON|AT&T|COMCAST", "-"),
    ("groceries", r"JEWEL|ALDI|KROGER|WHOLE FOODS|TRADER JOE", "-"),
]


def categorize(description: str, amount: float) -> str:
    d = description.upper()
    for cat, pattern, sign in CATEGORY_RULES:
        if re.search(pattern, d) and (sign == "*" or (sign == "+") == (amount > 0)):
            return cat
    return "other_income" if amount > 0 else "other_spend"


def categorize_statement(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["category"] = [categorize(d, a) for d, a in zip(out["description"], out["amount"])]
    return out


def months_covered(df: pd.DataFrame) -> int:
    """Calendar months in the statement; monthly bills appear once per month."""
    return int(df["date"].dt.to_period("M").nunique())


def recurring_monthly(rec: pd.DataFrame, pattern: str) -> float | None:
    """Monthly amount of regular deposits matching `pattern`, from their actual cadence
    (a biweekly paycheck is 26 per year, not 2 per month)."""
    if rec.empty:
        return None
    hits = rec[rec["regular"] & rec["source"].str.contains(pattern, regex=True)]
    if hits.empty:
        return None
    return float((hits["avg_amount"] * 30.44 / hits["median_interval_days"]).sum())


def detect_recurring(df: pd.DataFrame, min_occurrences: int = 3, max_interval_std: float = 3.0) -> pd.DataFrame:
    """Deposits from the same source arriving on a regular schedule."""
    deps = df[df["amount"] > 0].copy()
    deps["source"] = deps["description"].str.upper().str.replace(r"\d+", "", regex=True).str.strip()
    rows = []
    for src, g in deps.groupby("source"):
        if len(g) < min_occurrences:
            continue
        gaps = g["date"].sort_values().diff().dt.days.dropna()
        regular = gaps.std(ddof=0) <= max_interval_std
        rows.append(
            {
                "source": src,
                "count": len(g),
                "median_interval_days": float(gaps.median()),
                "interval_std_days": float(gaps.std(ddof=0)),
                "regular": bool(regular),
                "avg_amount": float(g["amount"].mean()),
            }
        )
    return pd.DataFrame(rows)


def monthly_payment(principal: float, apr: float, months: int) -> float:
    if apr == 0:
        return principal / months
    r = apr / 12
    return principal * r / (1 - (1 + r) ** -months)


def analyze(df: pd.DataFrame) -> dict:
    """All the numbers an underwriter needs, computed from the statement."""
    df = categorize_statement(df)
    months = months_covered(df)
    by_cat = df.groupby("category")["amount"].sum()
    month_key = df["date"].dt.to_period("M")

    gig_by_month = df[df.category == "income_gig"].groupby(month_key)["amount"].sum()
    gig_consistent = len(gig_by_month) >= 3 and (gig_by_month > 0).all()
    recurring = detect_recurring(df)
    payroll_cadence = recurring_monthly(recurring, r"PAYROLL|DIR DEP|SALARY")
    payroll = payroll_cadence if payroll_cadence is not None else by_cat.get("income_payroll", 0.0) / months
    gig = by_cat.get("income_gig", 0.0) / months
    net_by_month = df.groupby(month_key)["amount"].sum()

    return {
        "months_covered": months,
        "payroll_income_monthly": payroll,
        "gig_income_monthly": gig,
        "gig_income_consistent": bool(gig_consistent),
        # Variable income only counts if it shows up every month.
        "verified_income_monthly": payroll + (gig if gig_consistent else 0.0),
        "housing_monthly": -by_cat.get("housing", 0.0) / months,
        "debt_payments_monthly": -by_cat.get("debt_payment", 0.0) / months,
        "nsf_overdraft_count": int((df.category == "fees").sum()),
        "short_term_credit_events": int((df.category == "short_term_credit").sum()),
        "min_balance": float(df["balance"].min()),
        "days_negative": int(df.groupby(df["date"].dt.date)["balance"].last().lt(0).sum()),
        "avg_balance": float(df.groupby(df["date"].dt.date)["balance"].last().mean()),
        "net_cash_flow_cv": float(net_by_month.std(ddof=0) / abs(net_by_month.mean())) if net_by_month.mean() else float("inf"),
        "recurring_deposits": recurring,
        "categorized": df,
    }
