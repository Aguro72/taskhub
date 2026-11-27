from django.urls import path
from . import views

urlpatterns = [
    path("", views.inbox_dashboard, name="inbox_dashboard"),
]
