import re

from pypdf import PdfReader
from pypdf.errors import FileNotDecryptedError, PyPdfError


class PdfExtractionError(Exception):
    pass


def _normalize_page_text(text):
    lines = (re.sub(r"\s+", " ", line).strip() for line in text.splitlines())
    return "\n".join(line for line in lines if line)


def extract_pdf_text(pdf_file):
    try:
        pdf_file.seek(0)
        reader = PdfReader(pdf_file)

        if reader.is_encrypted and not reader.decrypt(""):
            raise PdfExtractionError(
                "This PDF is password-protected. Upload an unlocked PDF."
            )

        pages = []
        for page in reader.pages:
            page_text = _normalize_page_text(page.extract_text() or "")
            if page_text:
                pages.append(page_text)
    except PdfExtractionError:
        raise
    except FileNotDecryptedError as error:
        raise PdfExtractionError(
            "This PDF is password-protected. Upload an unlocked PDF."
        ) from error
    except (PyPdfError, OSError, ValueError, TypeError, KeyError, IndexError) as error:
        raise PdfExtractionError(
            "We couldn't read this PDF. Please upload a valid, uncorrupted PDF."
        ) from error
    finally:
        pdf_file.seek(0)

    return "\n\n".join(pages)
