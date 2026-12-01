from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect, render

from .forms import ResumeUploadForm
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
                message = (
                    (
                        "Your resume was uploaded, its text extracted, and "
                        f"{len(resume.extracted_skills)} skills identified."
                    )
                    if resume.extracted_text
                    else (
                        "Your resume was uploaded, but no readable text was found. "
                        "Scanned PDFs may need OCR."
                    )
                )
                if is_ajax:
                    return JsonResponse(
                        {
                            "message": message,
                            "filename": resume.original_filename,
                            "text_extracted": bool(resume.extracted_text),
                            "skills": resume.extracted_skills,
                        },
                        status=201,
                    )

                if resume.extracted_text:
                    messages.success(request, message)
                else:
                    messages.warning(request, message)
                return redirect("resumes:home")

        if is_ajax:
            return JsonResponse(
                {"errors": form.errors.get("file", [])},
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
