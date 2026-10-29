"""Extracts plain text from an uploaded CV (PDF, DOCX or text).

Why it exists: the AI evaluator needs the candidate's CV as context, but the
user should just upload the file. Only the extracted text is stored, never the
file itself.
"""
import io

MAX_CV_BYTES = 5 * 1024 * 1024
MAX_CV_CHARS = 20_000


class CvError(ValueError):
    pass


def extract_cv_text(filename: str, data: bytes) -> str:
    if len(data) > MAX_CV_BYTES:
        raise CvError("The file is larger than 5 MB.")
    extension = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    try:
        if extension == "pdf":
            from pypdf import PdfReader

            text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages)
        elif extension == "docx":
            from docx import Document

            document = Document(io.BytesIO(data))
            text = "\n".join(paragraph.text for paragraph in document.paragraphs)
        elif extension in ("txt", "md"):
            text = data.decode("utf-8", errors="replace")
        else:
            raise CvError("Unsupported file type. Upload a PDF, DOCX, TXT or MD file.")
    except CvError:
        raise
    except Exception as error:  # corrupt or encrypted files raise many library-specific errors
        raise CvError(f"The file could not be read ({type(error).__name__}).") from error

    text = "\n".join(line.rstrip() for line in text.splitlines()).strip()
    if len(text) < 100:
        raise CvError("No readable text found (a scanned PDF needs OCR first).")
    return text[:MAX_CV_CHARS]
