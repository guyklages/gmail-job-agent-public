#!/usr/bin/env python3
"""Gmail job-description auto-reply agent using local Mistral via Ollama."""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

import yaml

from classifier import ClassifierError, JobDescriptionClassifier
from gmail_client import GmailClient
from reply_builder import ReplyConfig, build_reply

ROOT = Path(__file__).resolve().parent
DEFAULT_CONFIG = ROOT / "config.yaml"


def load_config(config_path: Path) -> dict:
    if not config_path.exists():
        raise FileNotFoundError(
            f"Missing {config_path}. Copy config.example.yaml to config.yaml and edit it."
        )
    with config_path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def process_once(config: dict) -> int:
    logger = logging.getLogger("agent")

    resume_path = Path(config["resume"]["path"]).expanduser()
    reply_settings = dict(config.get("reply") or {})
    if "birth_month_day" in reply_settings:
        reply_settings["birth_month_day"] = str(reply_settings["birth_month_day"])
    reply_config = ReplyConfig(**reply_settings)

    gmail = GmailClient(
        credentials_path=ROOT / "credentials.json",
        token_path=ROOT / "token.json",
        processed_label=config["gmail"]["processed_label"],
        source_label=config["gmail"].get("source_label"),
    )

    profile_email = gmail.get_profile_email().lower()
    expected_email = config["gmail"]["account"].lower()
    if profile_email and profile_email != expected_email:
        logger.warning(
            "Authenticated as %s but config expects %s",
            profile_email,
            expected_email,
        )

    classifier = JobDescriptionClassifier(
        base_url=config["ollama"]["base_url"],
        model=config["ollama"]["model"],
    )
    classifier.health_check()

    messages = gmail.fetch_unprocessed_messages()
    if not messages:
        source = config["gmail"].get("source_label", "inbox")
        logger.info("No unprocessed messages with label %r.", source)
        return 0

    processed_count = 0
    mode = config.get("mode", "draft")

    for message in messages:
        if message.reply_to.lower() == profile_email:
            logger.info("Skipping self-sent message %s", message.id)
            gmail.mark_processed(message.id)
            continue

        logger.info("Evaluating message %s from %s: %s", message.id, message.reply_to, message.subject)

        try:
            is_job = classifier.is_job_description(message.subject, message.body)
        except ClassifierError as exc:
            logger.error("Classifier failed for message %s: %s", message.id, exc)
            continue

        if not is_job:
            logger.info("Not a job description; leaving unread for manual review.")
            continue

        reply_body = build_reply(message.subject, message.body, reply_config)
        sent_id = gmail.send_reply(
            message=message,
            body=reply_body,
            resume_path=resume_path,
            mode=mode,
        )

        gmail.mark_processed(message.id)
        processed_count += 1
        action = "Draft created" if mode == "draft" else "Reply sent"
        logger.info("%s for message %s (result id: %s)", action, message.id, sent_id)

    logger.info("Done. Processed %d job-description message(s).", processed_count)
    return processed_count


def main() -> int:
    parser = argparse.ArgumentParser(description="Gmail job-description auto-reply agent")
    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG,
        help="Path to config.yaml",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Process inbox once and exit",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable debug logging",
    )
    args = parser.parse_args()
    configure_logging(args.verbose)

    try:
        config = load_config(args.config)
    except FileNotFoundError as exc:
        print(exc, file=sys.stderr)
        return 1

    if args.once:
        try:
            process_once(config)
        except ClassifierError as exc:
            print(exc, file=sys.stderr)
            return 1
        except FileNotFoundError as exc:
            print(exc, file=sys.stderr)
            return 1
        return 0

    interval = int(config.get("poll_interval_seconds", 300))
    logger = logging.getLogger("agent")
    logger.info("Starting poll loop every %s seconds (mode=%s)", interval, config.get("mode", "draft"))

    while True:
        try:
            process_once(config)
        except ClassifierError as exc:
            logger.error("%s Retrying in %s seconds.", exc, interval)
        except FileNotFoundError as exc:
            logger.error("%s Retrying in %s seconds.", exc, interval)
        except Exception:
            logger.exception("Unexpected error during processing. Retrying in %s seconds.", interval)

        time.sleep(interval)


if __name__ == "__main__":
    raise SystemExit(main())
