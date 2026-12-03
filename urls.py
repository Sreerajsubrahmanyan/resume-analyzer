from django.urls import path

from . import views

app_name = 'resumes'

urlpatterns = [
    path('', views.home, name='home'),
    path('analysis/<uuid:token>/', views.results, name='results'),
    path('analysis/<uuid:token>/delete/', views.delete_analysis, name='delete_analysis'),
]
