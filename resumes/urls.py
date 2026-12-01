from django.urls import path

from . import views

app_name = 'resumes'

urlpatterns = [
    path('', views.home, name='home'),
    path('analysis/<uuid:token>/', views.results, name='results'),
]
