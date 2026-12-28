"""Build job-reply email body from deterministic rules."""

from __future__ import annotations

import re
from dataclasses import dataclass


# A number such as 65, 120,000, or 1.5, and the separator inside a range.
NUMBER = r"\d[\d,]*(?:\.\d+)?"
RANGE = r"\s*(?:-|–|—|to)\s*"

# Millions and billions are never pay (revenue, funding), so they are removed first,
# whether written as "$20M" or in full as "$20,000,000".
IN_FULL = r"\d{1,3}(?:,\d{3}){2,}(?:\.\d+)?"
NOT_PAY = (
    rf"\$\s*{NUMBER}(?:{RANGE}\$?\s*{NUMBER})?\+?[\s-]*(?:million|billion|mm|bn|m|b)\b"
    rf"|\$\s*{IN_FULL}(?:{RANGE}\$?\s*{IN_FULL})?"
)

PAY_PATTERNS = [
    # A dollar amount or range ending in K, /hr, or DOE, or an amount ending in ,000.
    rf"\$\s*{NUMBER}(?:{RANGE}\$?\s*{NUMBER})?(?:\s*k\b|\+?\s*/\s*hr\b|\+?\s*DOE\b)",
    r"\$\s*(?:\d+,)*\d+,000(?![,\d])",
    r"\$[\d,]+(?:\.\d{2})?\s*[-–—to]+\s*\$[\d,]+",
    r"\$[\d,]+k\s*[-–—to]+\s*\$[\d,]+k",
    r"[\d,]+k\s*[-–—to]+\s*[\d,]+k",
    r"pay\s*range[:\s]+[\d$,k\-–—]+",
    r"salary[:\s]+\$?[\d,]+",
    r"\$[\d,]+(?:\.\d{2})?\s*(?:/|\s+per\s+)(?:year|yr|hour|hr|annually)",
    r"[\d,]+\s*[-–—to]+\s*[\d,]+\s*(?:per year|/year|k)",
]


DEFAULT_GREETING = "Hi, thank you for your email, I have attached my latest resume."
DEFAULT_JOB_ID_REQUEST = "To prevent duplicate submission, please tell me the JOB ID."
DEFAULT_PAY_RANGE_REQUEST = "Please tell me the budgeted pay range for this role."
DEFAULT_CLOSING = "Please email me for any other questions."


@dataclass(frozen=True)
class ReplyConfig:
    """Reply text. Every sentence can be overridden in config.yaml under `reply:`.

    `closing` may use the placeholders {legal_name} and {birth_month_day}.
    """

    legal_name: str = ""
    birth_month_day: str = ""
    greeting: str = DEFAULT_GREETING
    job_id_request: str = DEFAULT_JOB_ID_REQUEST
    pay_range_request: str = DEFAULT_PAY_RANGE_REQUEST
    closing: str = DEFAULT_CLOSING


def has_job_id(subject: str, body: str) -> bool:
    combined = f"{subject}\n{body}"
    return "job id" in combined.lower()


def has_numerical_pay_range(text: str) -> bool:
    text = re.sub(NOT_PAY, " ", text, flags=re.IGNORECASE)
    return any(re.search(pattern, text, re.IGNORECASE) for pattern in PAY_PATTERNS)


def build_reply(subject: str, body: str, config: ReplyConfig) -> str:
    combined = f"{subject}\n{body}"
    parts = [config.greeting]

    if config.job_id_request and not has_job_id(subject, body):
        parts.extend(["", config.job_id_request])

    if config.pay_range_request and not has_numerical_pay_range(combined):
        parts.extend(["", config.pay_range_request])

    if config.closing:
        closing = config.closing.format_map(
            {"legal_name": config.legal_name, "birth_month_day": config.birth_month_day}
        )
        parts.extend(["", closing])

    return "\n".join(parts)
