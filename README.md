# Resume Analyzer

A Django app that compares a PDF resume with a job description. It extracts text and common skills, then reports keyword overlap and TF-IDF similarity as prompts for review. Scores are heuristic and are not an ATS result or a hiring decision.

## Features

- Upload a text-based PDF up to 10 MB
- Extract resume text and recognize common skill names
- Compare resume terms with a job description
- Review matched and missing terms with a compatibility summary
- Delete the uploaded PDF and its saved analysis from the results page

## Built with

- Python
- Django 6.1
- pypdf
- scikit-learn

## Run locally

Create an environment and install dependencies:

```sh
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Open <http://127.0.0.1:8000>.

## Configuration

Local development defaults to debug mode and generates a temporary secret key when `DJANGO_SECRET_KEY` is not set. For deployment, set a long random `DJANGO_SECRET_KEY`, set `DJANGO_DEBUG=false`, and provide the comma-separated hostnames in `DJANGO_ALLOWED_HOSTS` (for example, `analyzer.example.com`). The app refuses to start with debug disabled and no secret key.

## Resume data and deletion

Uploaded PDFs are saved under `media/resumes/`; extracted resume text and the original filename are stored in the database. The analysis result is kept in the visitor's Django session. Use **Delete this resume and analysis** on the results page to remove that upload and its result from the current session. An operator can preview and purge abandoned uploads older than 30 days with:

```sh
python manage.py purge_resume_uploads --dry-run
python manage.py purge_resume_uploads --older-than-days 30
```

Schedule the cleanup command to match your retention policy. Run `python manage.py clearsessions` periodically to remove expired Django session records; those records may still contain the analysis summary until they expire. Configure host backups and storage retention separately.

The app processes resumes locally and does not send them to a third-party AI service. Avoid uploading documents you do not have permission to process.

## Tests

Run the Django test suite with:

```sh
python manage.py test
```
