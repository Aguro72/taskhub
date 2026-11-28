from django.urls import path
from . import views

urlpatterns = [
    path("", views.sms_dashboard, name="sms_dashboard"),
    path("receive/", views.receive_sms, name="receive_sms"),
]
