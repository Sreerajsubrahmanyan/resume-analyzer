from io import BytesIO
import tempfile
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from .forms import MAX_RESUME_SIZE
from .models import ResumeUpload
from .services.pdf_extractor import PdfExtractionError, extract_pdf_text


def build_pdf(page_texts):
    objects = [
        (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
        (
            2,
            (
                f"<< /Type /Pages /Kids "
                f"[{' '.join(f'{4 + 2 * index} 0 R' for index in range(len(page_texts)))}] "
                f"/Count {len(page_texts)} >>"
            ).encode(),
        ),
        (3, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"),
    ]

    for index, text in enumerate(page_texts):
        page_id = 4 + 2 * index
        content_id = page_id + 1
        escaped_text = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        content = (
            f"BT /F1 12 Tf 72 720 Td ({escaped_text}) Tj ET".encode()
            if text
            else b""
        )
        page = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>"
        ).encode()
        stream = (
            f"<< /Length {len(content)} >>\nstream\n".encode()
            + content
            + b"\nendstream"
        )
        objects.extend(((page_id, page), (content_id, stream)))

    object_count = max((object_id for object_id, _ in objects), default=0)
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0] * (object_count + 1)

    for object_id, body in objects:
        offsets[object_id] = len(pdf)
        pdf.extend(f"{object_id} 0 obj\n".encode())
        pdf.extend(body)
        pdf.extend(b"\nendobj\n")

    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {object_count + 1}\n".encode())
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode())
    pdf.extend(
        (
            f"trailer\n<< /Size {object_count + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode()
    )
    return bytes(pdf)


PDF_CONTENT = build_pdf(["Resume text"])


class ResumeUploadTests(TestCase):
    def setUp(self):
        self.media_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.media_directory.cleanup)
        settings_override = override_settings(MEDIA_ROOT=self.media_directory.name)
        settings_override.enable()
        self.addCleanup(settings_override.disable)

    def make_upload(
        self,
        name="resume.pdf",
        content=PDF_CONTENT,
        content_type="application/pdf",
    ):
        return SimpleUploadedFile(name, content, content_type=content_type)

    def post_upload(self, uploaded_file):
        return self.client.post(
            "/",
            {"file": uploaded_file},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

    def test_home_page_renders_upload_form(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="file"')
        self.assertContains(response, 'accept=".pdf,application/pdf"')

    def test_valid_pdf_is_stored_with_original_filename_and_timestamp(self):
        response = self.post_upload(self.make_upload("portfolio.pdf"))

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["filename"], "portfolio.pdf")

        resume = ResumeUpload.objects.get()
        self.assertEqual(resume.original_filename, "portfolio.pdf")
        self.assertIsNotNone(resume.uploaded_at)
        self.assertTrue(Path(resume.file.path).is_file())
        self.assertTrue(resume.file.name.startswith("resumes/"))
        self.assertEqual(resume.extracted_text, "Resume text")

    def test_extracts_and_normalizes_text_across_all_pages(self):
        response = self.post_upload(
            self.make_upload(
                content=build_pdf(["  Product   designer  ", "Skills: Python"])
            )
        )

        self.assertEqual(response.status_code, 201)
        resume = ResumeUpload.objects.get()
        self.assertEqual(
            resume.extracted_text,
            "Product designer\n\nSkills: Python",
        )
        self.assertEqual(extract_pdf_text(resume.file), resume.extracted_text)

    def test_uploads_valid_pdf_with_no_extractable_text(self):
        response = self.post_upload(
            self.make_upload("blank.pdf", content=build_pdf(["", ""]))
        )

        self.assertEqual(response.status_code, 201)
        self.assertFalse(response.json()["text_extracted"])
        self.assertIn("no readable text", response.json()["message"])
        self.assertEqual(ResumeUpload.objects.get().extracted_text, "")

    def test_empty_file_raises_a_safe_extraction_error(self):
        with self.assertRaises(PdfExtractionError) as error:
            extract_pdf_text(BytesIO(b""))

        self.assertIn("couldn't read this PDF", str(error.exception))

    def test_corrupted_pdf_is_rejected_without_exposing_parser_errors(self):
        response = self.post_upload(
            self.make_upload(
                content=b"%PDF-1.4\nnot a valid PDF structure\n%%EOF\n"
            )
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json()["errors"],
            ["We couldn't read this PDF. Please upload a valid, uncorrupted PDF."],
        )
        self.assertFalse(ResumeUpload.objects.exists())

    def test_rejects_non_pdf_content_even_with_pdf_extension_and_mime_type(self):
        response = self.post_upload(
            self.make_upload(
                content=b"This is not a PDF.",
                content_type="application/pdf",
            )
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("doesn't appear to be a valid PDF", response.json()["errors"][0])
        self.assertFalse(ResumeUpload.objects.exists())

    def test_rejects_pdf_content_with_non_pdf_extension(self):
        response = self.post_upload(self.make_upload("resume.txt"))

        self.assertEqual(response.status_code, 400)
        self.assertIn("Choose a PDF file", response.json()["errors"][0])
        self.assertFalse(ResumeUpload.objects.exists())

    def test_rejects_uploads_larger_than_ten_megabytes(self):
        oversized_pdf = (
            b"%PDF-1.4\n"
            + b"x" * (MAX_RESUME_SIZE + 1)
            + b"\n%%EOF"
        )
        response = self.post_upload(self.make_upload(content=oversized_pdf))

        self.assertEqual(response.status_code, 400)
        self.assertIn("10 MB or smaller", response.json()["errors"][0])
        self.assertFalse(ResumeUpload.objects.exists())

    def test_standard_form_upload_redirects_with_success_message(self):
        response = self.client.post(
            "/",
            {"file": self.make_upload()},
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Your resume was uploaded and its text extracted successfully.",
        )
        self.assertEqual(ResumeUpload.objects.count(), 1)
