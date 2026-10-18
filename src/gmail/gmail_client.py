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