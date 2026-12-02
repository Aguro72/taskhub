from django.urls import path
from . import views

urlpatterns = [
    path('', views.archive_dashboard, name='archive_dashboard'),
    path('create-group/', views.create_group, name='create_group'),
    path('upload/', views.upload_document, name='upload_document'),
    path('manage-members/', views.manage_members, name='manage_members'),
    path('document/<int:doc_id>/open/', views.open_document_pdf, name='open_document_pdf'),

    # 1. Universal 3-Card Plan Selector (e.g., /archive/plans/document-archive/)
    path('plans/<slug:service_slug>/', views.service_plans, name='service_plans'),

    # 2. Individual Plan Checkout & Free Trial Activation (by Product ID)
    path('subscribe/webhook/<str:provider>/', views.archive_webhook, name='archive_webhook'),
    path('subscribe/<int:product_id>/', views.archive_checkout, name='archive_checkout'),
    path('subscribe/<int:product_id>/success/', views.archive_checkout_success, name='archive_checkout_success'),
    path('subscribe/<int:product_id>/qr/', views.archive_qr_checkout, name='archive_qr_checkout'),
    path('subscribe/<int:product_id>/qr/status/', views.archive_qr_status, name='archive_qr_status'),

    # Keep catch-all group slug at the very bottom
    path('<str:group_name>/', views.document_list, name='document_list'),
]
