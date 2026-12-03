from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from resumes.models import ResumeUpload


class Command(BaseCommand):
    help = "Delete resume uploads older than a retention period."

    def add_arguments(self, parser):
        parser.add_argument(
            "--older-than-days",
            type=int,
            default=30,
            help="Delete uploads older than this many days (default: 30).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Show how many uploads match without deleting them.",
        )

    def handle(self, *args, **options):
        days = options["older_than_days"]
        if days < 1:
            raise CommandError("--older-than-days must be at least 1.")

        cutoff = timezone.now() - timedelta(days=days)
        uploads = ResumeUpload.objects.filter(uploaded_at__lt=cutoff)
        count = uploads.count()
        if options["dry_run"]:
            self.stdout.write(f"{count} resume upload(s) would be deleted.")
            return

        for upload in uploads.iterator():
            upload.file.delete(save=False)
            upload.delete()

        self.stdout.write(self.style.SUCCESS(f"Deleted {count} old resume upload(s)."))
