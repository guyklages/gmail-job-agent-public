"""Classify emails as job descriptions using local Mistral via Ollama."""

from __future__ import annotations

import re

import requests


class ClassifierError(RuntimeError):
    pass


class JobDescriptionClassifier:
    def __init__(self, base_url: str = "http://localhost:11434", model: str = "mistral"):
        self.base_url = base_url.rstrip("/")
        self.model = model

    def health_check(self) -> None:
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            response.raise_for_status()
        except requests.RequestException as exc:
            raise ClassifierError(
                "Ollama is not running. Install with `brew install ollama`, then run "
                "`ollama pull mistral` and `ollama serve`."
            ) from exc

        models = {item["name"].split(":")[0] for item in response.json().get("models", [])}
        base_model = self.model.split(":")[0]
        if base_model not in models:
            raise ClassifierError(
                f"Model '{self.model}' is not installed locally. Run: ollama pull {self.model}"
            )

    def is_job_description(self, subject: str, body: str) -> bool:
        user_content = (
            f"Subject: {subject.strip() or '(empty)'}\n\n"
            "Body:\n"
            f"{body[:4000]}\n\n"
            "Is this email primarily about a job opening or job description?"
        )

        try:
            response = requests.post(
                f"{self.base_url}/api/chat",
                json={
                    "model": self.model,
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "You classify incoming emails. Respond with exactly one word: "
                                "YES if the email is about a job opening or job description, "
                                "otherwise NO. Do not explain."
                            ),
                        },
                        {"role": "user", "content": user_content},
                    ],
                    "stream": False,
                    "options": {"temperature": 0},
                },
                timeout=120,
            )
            response.raise_for_status()
        except requests.RequestException as exc:
            raise ClassifierError(f"Ollama request failed: {exc}") from exc

        answer = response.json().get("message", {}).get("content", "").strip().upper()
        return self._parse_yes_no(answer)

    @staticmethod
    def _parse_yes_no(answer: str) -> bool:
        normalized = answer.strip().upper()
        # Compare the whole first word, so "NOTE: ..." is not mistaken for "NO".
        match = re.search(r"[A-Z]+", normalized)
        first_word = match.group() if match else ""

        if first_word in {"YES", "Y"}:
            return True
        if first_word in {"NO", "N", "NOPE", "NOT"}:
            return False

        positive_markers = ("JOB OPENING", "JOB DESCRIPTION", "RECRUIT", "HIRING")
        negative_markers = ("NOT A JOB", "NOT JOB", "UNRELATED", "SPAM", "NEWSLETTER")

        if any(marker in normalized for marker in negative_markers):
            return False
        if any(marker in normalized for marker in positive_markers):
            return True

        return False
