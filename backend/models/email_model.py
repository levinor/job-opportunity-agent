from dataclasses import dataclass


@dataclass
class Email:

    message_id: str
    sender: str
    subject: str
    body: str