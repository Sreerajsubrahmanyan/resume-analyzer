import tempfile
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from .forms import MAX_RESUME_SIZE
from .models import ResumeUpload

PDF_CONTENT = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"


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
        self.assertContains(response, "Your resume was uploaded successfully.")
        self.assertEqual(ResumeUpload.objects.count(), 1)
