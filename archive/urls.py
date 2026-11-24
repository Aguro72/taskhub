from django.urls import path
from . import views

urlpatterns = [
    path('<str:group_name>/', views.document_list, name='document_list'),
]
