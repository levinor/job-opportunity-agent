from dataclasses import dataclass, field


@dataclass
class Email:

    message_id: str
    sender: str
    subject: str
    body: str
    html_links: list[tuple[str, str]] = field(default_factory=list)