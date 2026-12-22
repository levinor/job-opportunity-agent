import base64
from bs4 import BeautifulSoup
from jobs.text_cleaner import TextCleaner
from models.email_model import Email

from googleapiclient.discovery import build

from auth.auth_manager import AuthManager

class GmailClient:

    def __init__(self):

        creds = AuthManager.get_credentials()

        self.service = build(
            "gmail",
            "v1",
            credentials=creds
        )

    def get_label_id(
        self,
        label_name: str
    ):

        labels = self.service.users().labels().list(
            userId="me"
        ).execute()

        for label in labels["labels"]:

            if label["name"] == label_name:
                return label["id"]

        raise ValueError(
            f"Label '{label_name}' not found."
        )

    def get_messages(
        self,
        label_name: str,
        max_results: int = 50
    ):

        label_id = self.get_label_id(
            label_name
        )

        response = self.service.users().messages().list(
            userId="me",
            labelIds=[label_id],
            maxResults=max_results
        ).execute()

        return response.get(
            "messages",
            []
        )

    def mark_as_read(
        self,
        message_id: str
    ) -> None:

        self.service.users().messages().modify(
            userId="me",
            id=message_id,
            body={"removeLabelIds": ["UNREAD"]}
        ).execute()

    def get_all_message_ids(
        self,
        label_name: str
    ) -> list[str]:
        """Every message id of the label, newest first (ids only: cheap)."""

        label_id = self.get_label_id(
            label_name
        )

        ids: list[str] = []
        page_token = None

        while True:

            response = self.service.users().messages().list(
                userId="me",
                labelIds=[label_id],
                maxResults=500,
                pageToken=page_token
            ).execute()

            ids.extend(
                message["id"]
                for message in response.get("messages", [])
            )

            page_token = response.get("nextPageToken")

            if not page_token:
                return ids

    def search_message_ids(
        self,
        label_name: str,
        query: str,
        max_results: int = 10,
    ) -> list[str]:
        label_id = self.get_label_id(label_name)
        response = self.service.users().messages().list(
            userId="me",
            labelIds=[label_id],
            q=query,
            maxResults=max_results,
        ).execute()
        return [message["id"] for message in response.get("messages", [])]

    def get_message_headers(
        self,
        message_id: str
    ):

        msg = self.service.users().messages().get(
            userId="me",
            id=message_id
        ).execute()

        headers = msg["payload"]["headers"]

        result = {}

        for header in headers:

            result[header["name"]] = header["value"]

        return result
    
    def get_email(
        self,
        message_id: str
    ) -> Email:

        msg = self.service.users().messages().get(
            userId="me",
            id=message_id,
            format="full"
        ).execute()

        headers = msg["payload"]["headers"]

        sender = ""
        subject = ""

        for header in headers:

            if header["name"] == "From":
                sender = header["value"]

            if header["name"] == "Subject":
                subject = header["value"]

        body = ""
        plain = self._find_part(msg["payload"], "text/plain")
        html_text = self._find_part(msg["payload"], "text/html")
        html_links = self._extract_html_links(html_text) if html_text else []
        if plain:
            body = TextCleaner.clean(plain)
        elif html_text:
            soup = BeautifulSoup(html_text, "html.parser")
            for tag in soup(["script", "style"]):
                tag.decompose()
            body = TextCleaner.clean(soup.get_text("\n"))

        return Email(
            message_id=message_id,
            sender=sender,
            subject=subject,
            body=body,
            html_links=html_links,
        )

    @staticmethod
    def _extract_html_links(html: str) -> list[tuple[str, str]]:
        soup = BeautifulSoup(html, "html.parser")
        links: list[tuple[str, str]] = []
        seen: set[tuple[str, str]] = set()
        for anchor in soup.find_all("a", href=True):
            href = anchor["href"].strip()
            if not href.lower().startswith(("http://", "https://")):
                continue
            label = " ".join(anchor.stripped_strings)
            link = (label, href)
            if link not in seen:
                seen.add(link)
                links.append(link)
        return links

    @classmethod
    def _find_part(cls, part: dict, mime_type: str) -> str | None:
        """First non-empty body of the given type, searching nested parts."""
        if part.get("mimeType") == mime_type:
            data = part.get("body", {}).get("data")
            if data:
                return base64.urlsafe_b64decode(data).decode("utf-8", errors="ignore")
        for child in part.get("parts", []):
            found = cls._find_part(child, mime_type)
            if found:
                return found
        return None