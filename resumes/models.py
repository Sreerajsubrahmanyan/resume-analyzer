from django.db import models


class ResumeUpload(models.Model):
    file = models.FileField(upload_to="resumes/", max_length=255)
    original_filename = models.CharField(max_length=255)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    extracted_text = models.TextField(blank=True, default="")
    extracted_skills = models.JSONField(default=list, blank=True)

    def __str__(self):
        return self.original_filename
