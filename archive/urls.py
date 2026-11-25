from django.urls import path
from . import views

urlpatterns = [
    path('', views.archive_dashboard, name='archive_dashboard'),
    path('create-group/', views.create_group, name='create_group'),
    path('upload/', views.upload_document, name='upload_document'),
    path('manage-members/', views.manage_members, name='manage_members'),
    path('<str:group_name>/', views.document_list, name='document_list'),
]
