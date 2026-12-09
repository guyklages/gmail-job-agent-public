"""Build job-reply email body from deterministic rules."""

from __future__ import annotations

import re
from dataclasses import dataclass


PAY_PATTERNS = [
    r"\$[\d,]+(?:\.\d{2})?\s*[-–—to]+\s*\$[\d,]+",
    r"\$[\d,]+k\s*[-–—to]+\s*\$[\d,]+k",
    r"[\d,]+k\s*[-–—to]+\s*[\d,]+k",
    r"pay\s*range[:\s]+[\d$,k\-–—]+",
    r"salary[:\s]+\$?[\d,]+",
    r"\$[\d,]+(?:\.\d{2})?\s*(?:/|\s+per\s+)(?:year|yr|hour|hr|annually)",
    r"[\d,]+\s*[-–—to]+\s*[\d,]+\s*(?:per year|/year|k)",
]


@dataclass(frozen=True)
class ReplyConfig:
    legal_name: str
    birth_month_day: str


def has_job_id(subject: str, body: str) -> bool:
    combined = f"{subject}\n{body}"
    return "job id" in combined.lower()


def has_numerical_pay_range(text: str) -> bool:
    return any(re.search(pattern, text, re.IGNORECASE) for pattern in PAY_PATTERNS)


def build_reply(subject: str, body: str, config: ReplyConfig) -> str:
    combined = f"{subject}\n{body}"
    parts = ["Hi, thank you for your email, I have attached my latest resume."]

    if not has_job_id(subject, body):
        parts.extend(
            [
                "",
                "To prevent duplicate submission, please tell me the JOB ID.",
            ]
        )

    if not has_numerical_pay_range(combined):
        parts.extend(
            [
                "",
                "California state law requires Job Descriptions to include the pay range. "
                "Please tell me their budgeted W2 pay range for this role.",
            ]
        )

    parts.extend(
        [
            "",
            (
                f"I'm a US Citizen, legal name is {config.legal_name}, "
                f"birth month and day are {config.birth_month_day}, "
                "I don't have any vacations planned, I just started round 1 of 3 interviews "
                "with two other companies. Please email me for any other questions or send me the RTR."
            ),
        ]
    )

    return "\n".join(parts)
