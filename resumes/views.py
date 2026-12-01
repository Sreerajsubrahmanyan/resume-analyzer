from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect, render

from .forms import ResumeUploadForm


def home(request):
    if request.method == "POST":
        form = ResumeUploadForm(request.POST, request.FILES)
        is_ajax = request.headers.get("x-requested-with") == "XMLHttpRequest"

        if form.is_valid():
            resume = form.save()
            if is_ajax:
                return JsonResponse(
                    {
                        "message": "Your resume was uploaded successfully.",
                        "filename": resume.original_filename,
                    },
                    status=201,
                )

            messages.success(request, "Your resume was uploaded successfully.")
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
