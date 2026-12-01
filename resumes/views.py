from django.shortcuts import render


def home(request):
    context = {
        'analysis_notice': (
            'Analysis is coming soon. Your resume has not been uploaded or saved.'
            if request.method == 'POST'
            else ''
        ),
    }
    return render(request, 'resumes/home.html', context)
