from uuid import uuid4

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .forms import ResumeUploadForm
from .models import ResumeUpload
from .services.analyzer import analyze_resume
from .services.pdf_extractor import PdfExtractionError, extract_pdf_text
from .services.skill_extractor import extract_skills


def home(request):
    if request.method == "POST":
        form = ResumeUploadForm(request.POST, request.FILES)
        is_ajax = request.headers.get("x-requested-with") == "XMLHttpRequest"

        if form.is_valid():
            resume = form.save(commit=False)
            try:
                resume.extracted_text = extract_pdf_text(resume.file)
                resume.extracted_skills = extract_skills(resume.extracted_text)
            except PdfExtractionError as error:
                form.add_error("file", str(error))
            else:
                resume.save()
                result_token = uuid4()
                result_data = _prepare_result(
                    resume.original_filename,
                    resume.extracted_text,
                    form.cleaned_data["job_description"],
                    resume.extracted_skills,
                )
                result_data["resume_upload_id"] = resume.pk
                request.session[f"resume_analysis_{result_token}"] = result_data
                result_url = reverse(
                    "resumes:results",
                    kwargs={"token": result_token},
                )
                if is_ajax:
                    return JsonResponse(
                        {"result_url": result_url},
                        status=201,
                    )
                return redirect(result_url)

        if is_ajax:
            field_errors = {
                field: [str(error) for error in errors]
                for field, errors in form.errors.items()
            }
            return JsonResponse(
                {
                    "errors": [
                        error
                        for errors in field_errors.values()
                        for error in errors
                    ],
                    "field_errors": field_errors,
                },
                status=400,
            )
    else:
        form = ResumeUploadForm()

    return render(
        request,
        "resumes/home.html",
        {"form": form},
        status=400 if request.method == "POST" else 200,
    )


def results(request, token):
    result_data = request.session.get(f"resume_analysis_{token}")
    if result_data is None:
        return render(
            request,
            "resumes/results.html",
            {"unavailable": True},
            status=404,
        )

    return render(request, "resumes/results.html", {**result_data, "token": token})


@require_POST
def delete_analysis(request, token):
    session_key = f"resume_analysis_{token}"
    result_data = request.session.pop(session_key, None)
    resume_id = result_data.get("resume_upload_id") if result_data else None
    if resume_id:
        resume = ResumeUpload.objects.filter(pk=resume_id).first()
        if resume:
            resume.file.delete(save=False)
            resume.delete()
        messages.success(request, "Your uploaded resume and analysis were deleted.")
    else:
        messages.info(request, "That analysis was already deleted or has expired.")
    return redirect("resumes:home")


def _prepare_result(filename, resume_text, job_description, resume_skills):
    if not resume_text:
        return {
            "unavailable": False,
            "empty_state": True,
            "resume_filename": filename,
            "resume_skills": resume_skills,
            "empty_title": "We couldn't read text in this PDF.",
            "empty_message": (
                "This file may be scanned or image-based. Try a text-based PDF "
                "so we can compare its contents with the role."
            ),
        }

    analysis = analyze_resume(resume_text, job_description)
    if not analysis["total_keywords"]:
        return {
            "unavailable": False,
            "empty_state": True,
            "resume_filename": filename,
            "resume_skills": resume_skills,
            "empty_title": "We couldn't find role-specific terms.",
            "empty_message": (
                "Add more detail to the job description, especially its skills "
                "and responsibilities, then try again."
            ),
        }

    overall_score = analysis["overall_score"]
    if overall_score >= 75:
        score_state = "strong"
        score_label = "Strong match"
        score_summary = (
            "Your resume aligns with many of the role's key terms. "
            "Use the gaps below to make your fit even clearer."
        )
    elif overall_score >= 45:
        score_state = "moderate"
        score_label = "Moderate match"
        score_summary = (
            "There is a useful foundation here, with a few clear gaps "
            "to address."
        )
    else:
        score_state = "weak"
        score_label = "Weak match"
        score_summary = (
            "There is limited overlap so far. Review the missing terms "
            "and highlight relevant experience where it is accurate."
        )

    return {
        "unavailable": False,
        "empty_state": False,
        "resume_filename": filename,
        "resume_skills": resume_skills,
        "analysis": analysis,
        "score_state": score_state,
        "score_label": score_label,
        "score_summary": score_summary,
        "missing_count": len(analysis["missing_keywords"]),
    }
