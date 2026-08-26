"""Demo: prepare credit files for two applicants.

Run with:  python -m uwc.demo
"""

from __future__ import annotations

from .copilot import UnderwritingCopilot
from .data import risky_applicant, solid_applicant


def main() -> None:
    copilot = UnderwritingCopilot()
    for app, stmt in [solid_applicant(), risky_applicant()]:
        print(copilot.run(app, stmt).memo())
        print("---\n")


if __name__ == "__main__":
    main()
