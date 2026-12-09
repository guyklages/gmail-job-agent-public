"""Gmail API client for reading inbox mail and sending replies."""

from __future__ import annotations

import base64
import re
from dataclasses import dataclass
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import parseaddr
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.modify",
]


@dataclass(frozen=True)
class EmailMessage:
    id: str
    thread_id: str
    subject: str
    body: str
    sender: str
    reply_to: str
    message_id_header: str


class GmailClient:
    def __init__(
        self,
        credentials_path: Path,
        token_path: Path,
        processed_label: str,
        source_label: str | None = None,
    ):
        self.credentials_path = credentials_path
        self.token_path = token_path
        self.processed_label = processed_label
        self.source_label = source_label
        self.service = self._build_service()
        self.processed_label_id = self._ensure_label(processed_label)

    def _build_service(self):
        creds = None
        if self.token_path.exists():
            creds = Credentials.from_authorized_user_file(str(self.token_path), SCOPES)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if not self.credentials_path.exists():
                    raise FileNotFoundError(
                        f"Missing {self.credentials_path}. Download OAuth credentials from "
                        "Google Cloud Console and save them as credentials.json."
                    )
                flow = InstalledAppFlow.from_client_secrets_file(str(self.credentials_path), SCOPES)
                creds = flow.run_local_server(port=0)

            self.token_path.write_text(creds.to_json())

        return build("gmail", "v1", credentials=creds, cache_discovery=False)

    def _ensure_label(self, label_name: str) -> str:
        labels = self.service.users().labels().list(userId="me").execute().get("labels", [])
        for label in labels:
            if label["name"] == label_name:
                return label["id"]

        created = (
            self.service.users()
            .labels()
            .create(
                userId="me",
                body={
                    "name": label_name,
                    "labelListVisibility": "labelShow",
                    "messageListVisibility": "show",
                },
            )
            .execute()
        )
        return created["id"]

    def fetch_unprocessed_messages(self, max_results: int = 20) -> list[EmailMessage]:
        query_parts = []
        if self.source_label:
            quoted_label = self.source_label.replace('"', '\\"')
            query_parts.append(f'label:"{quoted_label}"')
        query_parts.append(f"-label:{self.processed_label}")
        query = " ".join(query_parts)
        response = (
            self.service.users()
            .messages()
            .list(userId="me", q=query, maxResults=max_results)
            .execute()
        )

        messages: list[EmailMessage] = []
        for item in response.get("messages", []):
            raw = (
                self.service.users()
                .messages()
                .get(userId="me", id=item["id"], format="full")
                .execute()
            )
            parsed = self._parse_message(raw)
            if parsed:
                messages.append(parsed)

        return messages

    def _parse_message(self, raw_message: dict) -> EmailMessage | None:
        headers = {h["name"].lower(): h["value"] for h in raw_message["payload"].get("headers", [])}
        subject = headers.get("subject", "")
        sender = parseaddr(headers.get("from", ""))[1]
        reply_to = parseaddr(headers.get("reply-to", ""))[1] or sender
        message_id_header = headers.get("message-id", "")

        if not reply_to:
            return None

        body = self._extract_body(raw_message["payload"])
        return EmailMessage(
            id=raw_message["id"],
            thread_id=raw_message["threadId"],
            subject=subject,
            body=body,
            sender=sender,
            reply_to=reply_to,
            message_id_header=message_id_header,
        )

    def _extract_body(self, payload: dict) -> str:
        if payload.get("body", {}).get("data"):
            return self._decode_base64(payload["body"]["data"])

        parts = payload.get("parts", [])
        plain_text = ""
        html_text = ""

        for part in parts:
            mime_type = part.get("mimeType", "")
            if mime_type == "text/plain" and part.get("body", {}).get("data"):
                plain_text += self._decode_base64(part["body"]["data"])
            elif mime_type == "text/html" and part.get("body", {}).get("data"):
                html_text += self._decode_base64(part["body"]["data"])
            elif part.get("parts"):
                nested = self._extract_body(part)
                if nested:
                    if "html" in mime_type.lower():
                        html_text += nested
                    else:
                        plain_text += nested

        if plain_text.strip():
            return plain_text.strip()

        if html_text.strip():
            return self._html_to_text(html_text)

        return ""

    @staticmethod
    def _decode_base64(data: str) -> str:
        padded = data + "=" * (-len(data) % 4)
        return base64.urlsafe_b64decode(padded.encode("utf-8")).decode("utf-8", errors="replace")

    @staticmethod
    def _html_to_text(html: str) -> str:
        text = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", html)
        text = re.sub(r"(?i)<br\s*/?>", "\n", text)
        text = re.sub(r"(?i)</p>", "\n", text)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\s+\n", "\n", text)
        return re.sub(r"[ \t]+", " ", text).strip()

    def send_reply(
        self,
        message: EmailMessage,
        body: str,
        resume_path: Path,
        mode: str = "draft",
    ) -> str:
        mime = MIMEMultipart()
        mime["To"] = message.reply_to
        mime["Subject"] = self._reply_subject(message.subject)
        if message.message_id_header:
            mime["In-Reply-To"] = message.message_id_header
            mime["References"] = message.message_id_header

        mime.attach(MIMEText(body, "plain"))

        if not resume_path.exists():
            raise FileNotFoundError(f"Resume not found: {resume_path}")

        with resume_path.open("rb") as resume_file:
            attachment = MIMEBase("application", "pdf")
            attachment.set_payload(resume_file.read())
            encoders.encode_base64(attachment)
            attachment.add_header(
                "Content-Disposition",
                f'attachment; filename="{resume_path.name}"',
            )
            mime.attach(attachment)

        raw_message = base64.urlsafe_b64encode(mime.as_bytes()).decode("utf-8")
        request_body = {"raw": raw_message, "threadId": message.thread_id}

        if mode == "draft":
            created = (
                self.service.users()
                .drafts()
                .create(userId="me", body={"message": request_body})
                .execute()
            )
            return created["id"]

        sent = self.service.users().messages().send(userId="me", body=request_body).execute()
        return sent["id"]

    @staticmethod
    def _reply_subject(subject: str) -> str:
        cleaned = subject.strip()
        if cleaned.lower().startswith("re:"):
            return cleaned
        return f"Re: {cleaned}" if cleaned else "Re:"

    def mark_processed(self, message_id: str) -> None:
        self.service.users().messages().modify(
            userId="me",
            id=message_id,
            body={
                "addLabelIds": [self.processed_label_id],
            },
        ).execute()

    def get_profile_email(self) -> str:
        profile = self.service.users().getProfile(userId="me").execute()
        return profile.get("emailAddress", "")
