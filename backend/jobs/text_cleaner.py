import re


class TextCleaner:

    @staticmethod
    def clean(text: str) -> str:

        text = re.sub(
            r"<a[^>]*>",
            "",
            text
        )

        text = text.replace(
            "</a>",
            ""
        )

        text = re.sub(
            r"\n\s*\n\s*\n+",
            "\n\n",
            text
        )

        return text.strip()