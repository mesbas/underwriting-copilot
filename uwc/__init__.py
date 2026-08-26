"""Underwriting copilot: reads bank statements, verifies income, checks policy, drafts the credit memo."""

from .copilot import CreditFile, UnderwritingCopilot
from .analysis import monthly_payment

__all__ = ["CreditFile", "UnderwritingCopilot", "monthly_payment"]
__version__ = "0.1.0"
