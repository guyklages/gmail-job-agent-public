#!/usr/bin/env python3
"""One-time Gmail OAuth setup. Opens a browser to authorize the agent."""

from __future__ import annotations

from pathlib import Path

from gmail_client import GmailClient

ROOT = Path(__file__).resolve().parent


def main() -> None:
    credentials = ROOT / "credentials.json"
    token = ROOT / "token.json"

    if not credentials.exists():
        raise SystemExit(
            "Missing credentials.json.\n\n"
            "1. Go to https://console.cloud.google.com/\n"
            "2. Create a project and enable Gmail API\n"
            "3. Create OAuth 2.0 Desktop App credentials\n"
            "4. Download JSON and save it here as credentials.json\n"
            "5. Re-run: python setup_auth.py"
        )

    client = GmailClient(
        credentials_path=credentials,
        token_path=token,
        processed_label="job-agent/processed",
    )
    email = client.get_profile_email()
    print(f"Authenticated successfully as {email}")
    print(f"Token saved to {token}")


if __name__ == "__main__":
    main()
