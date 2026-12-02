from io import BytesIO
import tempfile
from pathlib import Path
from uuid import uuid4

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from .forms import MAX_RESUME_SIZE
from .models import ResumeUpload
from .services.analyzer import analyze_resume
from .services.pdf_extractor import PdfExtractionError, extract_pdf_text
from .services.skill_extractor import SKILL_ALIASES, extract_skills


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

    def post_upload(
        self,
        uploaded_file,
        job_description="Python Django AWS backend developer",
    ):
        return self.client.post(
            "/",
            {
                "file": uploaded_file,
                "job_description": job_description,
            },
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
        result_response = self.client.get(response.json()["result_url"])
        self.assertContains(result_response, "portfolio.pdf")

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

    def test_extracts_canonical_skills_from_aliases_without_substring_matches(self):
        skills = extract_skills(
            "Python, JS, Django, and Amazon Web Services. "
            "JavaScript experience; GitHub and NoSQL are mentioned too."
        )

        self.assertEqual(skills, ["Python", "JavaScript", "Django", "AWS"])

    def test_upload_persists_detected_skills_for_results_page(self):
        response = self.post_upload(
            self.make_upload(
                content=build_pdf(["Built applications with Python, Django, and AWS."])
            )
        )

        self.assertEqual(response.status_code, 201)
        expected_skills = ["Python", "Django", "AWS"]
        self.assertEqual(
            ResumeUpload.objects.get().extracted_skills,
            expected_skills,
        )
        result_response = self.client.get(response.json()["result_url"])
        self.assertContains(result_response, "Skills we recognized")
        for skill in expected_skills:
            with self.subTest(skill=skill):
                self.assertContains(result_response, skill)

    def test_uploads_valid_pdf_with_no_extractable_text(self):
        response = self.post_upload(
            self.make_upload("blank.pdf", content=build_pdf(["", ""]))
        )

        self.assertEqual(response.status_code, 201)
        result_response = self.client.get(response.json()["result_url"])
        self.assertContains(result_response, "We couldn&#x27;t read text in this PDF.")
        self.assertContains(result_response, "image-based")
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

    def test_standard_form_submission_redirects_to_results_page(self):
        response = self.client.post(
            "/",
            {
                "file": self.make_upload(),
                "job_description": "Python Django AWS backend developer",
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "A clearer read")
        self.assertContains(response, "Analyze another resume")
        self.assertEqual(ResumeUpload.objects.count(), 1)

    def test_analysis_results_show_score_and_matched_and_missing_keywords(self):
        response = self.post_upload(
            self.make_upload(
                content=build_pdf(
                    ["Python and Django developer with AWS experience."]
                )
            ),
            job_description="Python Django AWS Kubernetes",
        )

        self.assertEqual(response.status_code, 201)
        result_response = self.client.get(response.json()["result_url"])

        self.assertEqual(result_response.status_code, 200)
        self.assertContains(result_response, "Overall compatibility")
        self.assertContains(
            result_response,
            result_response.context["score_label"],
        )
        self.assertIn(
            result_response.context["score_state"],
            {"strong", "moderate", "weak"},
        )
        self.assertContains(result_response, "TF-IDF Similarity")
        self.assertContains(result_response, "Keyword Match")
        self.assertContains(result_response, "Matched keywords")
        self.assertContains(result_response, "Missing keywords")
        self.assertContains(result_response, "python")
        self.assertContains(result_response, "kubernetes")
        self.assertContains(result_response, "Analyze another resume")
        self.assertEqual(
            result_response.context["analysis"]["matched_keywords"],
            ["aws", "django", "python"],
        )
        self.assertEqual(
            result_response.context["analysis"]["missing_keywords"],
            ["kubernetes"],
        )
        self.assertEqual(result_response.context["missing_count"], 1)

    def test_analysis_requires_a_job_description(self):
        response = self.client.post(
            "/",
            {"file": self.make_upload(), "job_description": "   "},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn(
            "Add a job description to compare against your resume.",
            response.json()["field_errors"]["job_description"],
        )
        self.assertFalse(ResumeUpload.objects.exists())

    def test_unavailable_result_shows_recovery_action(self):
        response = self.client.get(
            reverse("resumes:results", kwargs={"token": uuid4()})
        )

        self.assertContains(
            response,
            "This analysis is no longer available.",
            status_code=404,
        )
        self.assertContains(response, "Analyze another resume", status_code=404)


class ResumeAnalyzerTests(SimpleTestCase):
    def test_highly_similar_resume_and_job_description_score_high(self):
        result = analyze_resume(
            (
                "Python developer with Django and PostgreSQL experience. "
                "Built scalable web applications, REST APIs, and Docker services."
            ),
            (
                "Seeking a Python developer to build scalable web applications "
                "and REST APIs with Django, PostgreSQL, and Docker."
            ),
        )

        self.assertGreaterEqual(result["similarity_score"], 50)
        self.assertGreaterEqual(result["overall_score"], 70)
        self.assertIn("python", result["matched_keywords"])

    def test_unrelated_resume_and_job_description_have_zero_overlap(self):
        result = analyze_resume(
            "Classical violinist with orchestral performance and music teaching experience.",
            "Python backend engineer with Kubernetes, Django, and PostgreSQL experience.",
        )

        self.assertEqual(result["similarity_score"], 0)
        self.assertEqual(result["keyword_score"], 0)
        self.assertEqual(result["matched_keywords"], [])
        self.assertGreater(result["total_keywords"], 0)

    def test_partial_keyword_overlap_reports_matches_and_missing_terms(self):
        result = analyze_resume(
            "Python and Django developer.",
            "Python Django AWS Kubernetes",
        )

        self.assertEqual(result["matched_keywords"], ["django", "python"])
        self.assertEqual(result["missing_keywords"], ["aws", "kubernetes"])
        self.assertEqual(result["matched_count"], 2)
        self.assertEqual(result["total_keywords"], 4)
        self.assertEqual(result["keyword_score"], 50)

    def test_score_orders_full_partial_and_unrelated_resume_matches(self):
        job_description = (
            "Python backend engineer with Django, PostgreSQL, AWS, Docker, "
            "REST APIs, and scalable services."
        )
        resume_texts = (
            (
                "Python backend engineer with Django, PostgreSQL, AWS, Docker, "
                "REST APIs, and scalable services."
            ),
            "Python developer with Django.",
            "Classical violinist with orchestral performance and music teaching.",
        )

        scores = [
            analyze_resume(resume_text, job_description)["overall_score"]
            for resume_text in resume_texts
        ]

        self.assertGreater(scores[0], scores[1])
        self.assertGreater(scores[1], scores[2])
        self.assertEqual(scores[2], 0)

    def test_matches_dynamic_terms_not_present_in_skill_aliases(self):
        result = analyze_resume(
            "Developed background jobs using Celery and RabbitMQ.",
            "Build background jobs using Celery and RabbitMQ.",
        )

        self.assertNotIn("Celery", SKILL_ALIASES)
        self.assertNotIn("RabbitMQ", SKILL_ALIASES)
        self.assertEqual(result["matched_keywords"], ["celery", "rabbitmq"])
        self.assertEqual(result["missing_keywords"], [])
        self.assertEqual(
            result["detected_job_terms"],
            ["celery", "rabbitmq"],
        )

    def test_generic_job_description_words_are_not_returned_as_terms(self):
        result = analyze_resume(
            "Celery fintech",
            (
                "The successful candidate should have strong experience in Celery "
                "and RabbitMQ in fintech. Responsibilities include role requirements. "
                "Ability, advantage, automated, bachelor, collaborate, create, "
                "degree, effectively, modern, practical, solutions, testing, "
                "and understanding."
            ),
        )

        for generic_term in (
            "candidate",
            "experience",
            "responsibilities",
            "role",
            "requirements",
            "successful",
            "strong",
            "ability",
            "advantage",
            "automated",
            "bachelor",
            "collaborate",
            "create",
            "degree",
            "effectively",
            "modern",
            "practical",
            "solutions",
            "testing",
            "understanding",
        ):
            with self.subTest(term=generic_term):
                self.assertNotIn(generic_term, result["detected_job_terms"])
        self.assertEqual(
            result["detected_job_terms"],
            ["celery", "fintech", "rabbitmq"],
        )

    def test_dynamic_terms_keep_unlisted_technical_and_domain_terms(self):
        terms = [
            "celery",
            "elasticsearch",
            "fintech",
            "kubernetes",
            "microservices",
            "rabbitmq",
            "rest-api",
            "sidekiq",
        ]
        resume_text = (
            "Celery, RabbitMQ, Sidekiq, Elasticsearch, fintech, Kubernetes, "
            "microservices, and REST API."
        )
        job_description = (
            "Experience with Celery, RabbitMQ, Sidekiq, Elasticsearch, fintech, "
            "Kubernetes, microservices, and RESTful APIs."
        )

        result = analyze_resume(resume_text, job_description)

        self.assertEqual(result["detected_job_terms"], terms)
        self.assertEqual(result["matched_keywords"], terms)
        self.assertEqual(result["missing_keywords"], [])

    def test_common_wording_variations_normalize_to_matching_terms(self):
        equivalent_phrases = (
            ("frontend", "front-end", "frontend"),
            ("backend", "back-end", "backend"),
            ("back end", "backend", "backend"),
            ("backend", "server-side", "backend"),
            ("server side", "backend", "backend"),
            ("JavaScript", "javascript", "javascript"),
            ("REST API", "RESTful APIs", "rest-api"),
            ("CSS", "Cascading Style Sheets", "css"),
            ("API", "APIs", "api"),
            ("problem solving", "problem-solving", "problem-solving"),
            ("Action Cable", "ActionCable", "action-cable"),
            ("Action Mailer", "ActionMailer", "action-mailer"),
            ("Active Record", "ActiveRecord", "active-record"),
            ("Active Support", "ActiveSupport", "active-support"),
            ("object-oriented programming", "OOP", "object-oriented"),
            ("rate limiting", "rate-limiting", "rate-limiting"),
            ("deep learning", "deep-learning", "deep-learning"),
            ("knowledge graphs", "knowledge-graph", "knowledge-graph"),
            ("architecture", "architecting", "architecture"),
            ("design", "designing", "design"),
        )

        for resume_text, job_description, expected_term in equivalent_phrases:
            with self.subTest(expected_term=expected_term):
                result = analyze_resume(resume_text, job_description)

                self.assertEqual(result["matched_keywords"], [expected_term])
                self.assertEqual(result["missing_keywords"], [])

    def test_github_does_not_automatically_match_git(self):
        result = analyze_resume(
            "Contributed to repositories on GitHub.",
            "Git",
        )

        self.assertEqual(result["detected_job_terms"], ["git"])
        self.assertEqual(result["matched_keywords"], [])
        self.assertEqual(result["missing_keywords"], ["git"])

    def test_framework_category_is_not_reported_as_a_missing_specific_skill(self):
        result = analyze_resume(
            "Built web applications with React and Flask.",
            "Experience building modern frameworks.",
        )

        self.assertNotIn("framework", result["detected_job_terms"])
        self.assertNotIn("frameworks", result["detected_job_terms"])
        self.assertEqual(result["detected_job_terms"], [])
        self.assertEqual(result["missing_keywords"], [])

    def test_generic_report_terms_are_filtered_but_role_terms_are_kept(self):
        generic_terms = (
            "application applications building computer control engineering "
            "practices product science services software teams technical web "
            "domains equivalent field prior proficiency related solid translate "
            "version working user-friendly"
        )
        meaningful_terms = (
            "architecture backend CSS cross-functional database end-to-end "
            "financial fintech frontend full-stack Git interfaces "
            "JavaScript responsive scalable secure server-side API APIs"
        )

        result = analyze_resume("", f"{generic_terms} {meaningful_terms}")

        for generic_term in generic_terms.split():
            with self.subTest(term=generic_term):
                self.assertNotIn(generic_term, result["detected_job_terms"])
        self.assertEqual(
            result["detected_job_terms"],
            [
                "api",
                "architecture",
                "backend",
                "cross-functional",
                "css",
                "database",
                "end-to-end",
                "financial",
                "fintech",
                "frontend",
                "full-stack",
                "git",
                "interfaces",
                "javascript",
                "responsive",
                "scalable",
                "secure",
            ],
        )

    def test_screenshot_style_prose_is_filtered_without_dropping_job_terms(self):
        result = analyze_resume(
            "Architecture AWS caching CloudFormation deployment Docker Git "
            "infrastructure pipelines security versioning",
            (
                "Deep knowledge and familiarity with AWS, caching, CloudFormation, "
                "Docker, deployment, Git, "
                "infrastructure, pipelines, security, and versioning. "
                "Architecting, conventions, entire process, nuances, "
                "particularly, proven strategies, successfully track tools, "
                "syntax, hands, and limiting are not requirements."
            ),
        )

        self.assertEqual(
            result["detected_job_terms"],
            [
                "architecture",
                "aws",
                "caching",
                "cloudformation",
                "deployment",
                "docker",
                "git",
                "infrastructure",
                "pipelines",
                "security",
                "versioning",
            ],
        )
        self.assertEqual(
            result["matched_keywords"],
            result["detected_job_terms"],
        )
        self.assertEqual(result["missing_keywords"], [])

    def test_dynamic_terms_preserve_common_technical_punctuation(self):
        technologies = ("C++", "C#", ".NET", "CI/CD", "Node.js")
        resume_text = f"Used {', '.join(technologies)} in production."
        job_description = f"Experience with {', '.join(technologies)}."

        result = analyze_resume(resume_text, job_description)

        self.assertEqual(
            set(result["matched_keywords"]),
            {".net", "c++", "c#", "ci/cd", "node.js"},
        )
        self.assertEqual(result["missing_keywords"], [])

    def test_empty_resume_returns_zero_scores_and_missing_keywords(self):
        result = analyze_resume("", "Python developer with Django experience")

        self.assertEqual(result["overall_score"], 0)
        self.assertEqual(result["similarity_score"], 0)
        self.assertEqual(result["keyword_score"], 0)
        self.assertEqual(result["matched_keywords"], [])
        self.assertGreater(result["total_keywords"], 0)
        self.assertEqual(result["matched_count"], 0)

    def test_empty_job_description_returns_zero_scores(self):
        result = analyze_resume("Python developer with Django experience", "")

        self.assertEqual(result["overall_score"], 0)
        self.assertEqual(result["similarity_score"], 0)
        self.assertEqual(result["keyword_score"], 0)
        self.assertEqual(result["missing_keywords"], [])
        self.assertEqual(result["total_keywords"], 0)

    def test_stop_words_punctuation_and_very_short_text_are_safe(self):
        for resume_text, job_description in (
            ("the and if or", "to of for with"),
            ("!!! ??? ...", ":: ; ."),
            ("a I", "an to"),
        ):
            with self.subTest(resume_text=resume_text):
                result = analyze_resume(resume_text, job_description)

                self.assertEqual(result["overall_score"], 0)
                self.assertEqual(result["similarity_score"], 0)
                self.assertEqual(result["keyword_score"], 0)
                self.assertEqual(result["total_keywords"], 0)

    def test_analyzer_returns_expected_structured_data_with_bounded_scores(self):
        expected_keys = {
            "overall_score",
            "similarity_score",
            "keyword_score",
            "matched_keywords",
            "missing_keywords",
            "detected_job_terms",
            "total_keywords",
            "matched_count",
        }
        inputs = (
            (
                "Python developer with Django experience.",
                "Python backend developer with Django and AWS.",
            ),
            ("", "Python backend developer"),
            ("Python backend developer", ""),
            ("the and !!!", "to or ???"),
        )

        for resume_text, job_description in inputs:
            with self.subTest(
                resume_text=resume_text,
                job_description=job_description,
            ):
                result = analyze_resume(resume_text, job_description)
                self.assertEqual(set(result), expected_keys)

                for score_name in (
                    "overall_score",
                    "similarity_score",
                    "keyword_score",
                ):
                    self.assertGreaterEqual(result[score_name], 0)
                    self.assertLessEqual(result[score_name], 100)
