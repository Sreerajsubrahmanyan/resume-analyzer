from django import forms
from django.core.exceptions import ValidationError

from .models import ResumeUpload

MAX_RESUME_SIZE = 10 * 1024 * 1024
PDF_HEADER_WINDOW = 1024


class ResumeUploadForm(forms.ModelForm):
    job_description = forms.CharField(
        max_length=20000,
        error_messages={
            "required": "Add a job description to compare against your resume.",
            "max_length": "Keep the job description under 20,000 characters.",
        },
    )

    class Meta:
        model = ResumeUpload
        fields = ("file",)

    def clean_file(self):
        uploaded_file = self.cleaned_data["file"]

        if not uploaded_file.name.lower().endswith(".pdf"):
            raise ValidationError("Choose a PDF file to upload.")

        if uploaded_file.size > MAX_RESUME_SIZE:
            raise ValidationError("The PDF must be 10 MB or smaller.")

        try:
            uploaded_file.seek(0)
            header = uploaded_file.read(PDF_HEADER_WINDOW)
            uploaded_file.seek(max(uploaded_file.size - PDF_HEADER_WINDOW, 0))
            trailer = uploaded_file.read(PDF_HEADER_WINDOW)
        except (AttributeError, OSError, ValueError) as error:
            raise ValidationError(
                "We couldn't verify this file. Please choose another PDF."
            ) from error
        finally:
            uploaded_file.seek(0)

        if b"%PDF-" not in header or b"%%EOF" not in trailer:
            raise ValidationError(
                "This file doesn't appear to be a valid PDF. Choose a PDF file."
            )

        return uploaded_file

    def save(self, commit=True):
        instance = super().save(commit=False)
        uploaded_file = self.cleaned_data["file"]
        instance.original_filename = uploaded_file.name.replace("\\", "/").rsplit(
            "/", 1
        )[-1][:255]

        if commit:
            instance.save()

        return instance
