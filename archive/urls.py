from django.urls import path
from . import views

urlpatterns = [
    path('', views.archive_dashboard, name='archive_dashboard'),
    path('create-group/', views.create_group, name='create_group'),
    path('upload/', views.upload_document, name='upload_document'),
    path('manage-members/', views.manage_members, name='manage_members'),
    path('document/<int:doc_id>/open/', views.open_document_pdf, name='open_document_pdf'),
    path('subscribe/<slug:product_slug>/', views.archive_checkout, name='archive_checkout'),
    path('subscribe/<slug:product_slug>/success/', views.archive_checkout_success, name='archive_checkout_success'),
    path('subscribe/webhook/<str:provider>/', views.archive_webhook, name='archive_webhook'),
    path('<str:group_name>/', views.document_list, name='document_list'),
]
