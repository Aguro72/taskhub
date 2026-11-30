from django.urls import path
from . import views

urlpatterns = [
    path('', views.logistics_entry, name='logistics_entry'),
    path('<str:group_name>/', views.logistics_hub, name='logistics_hub'),
    path('dispatch/<int:dispatch_id>/print/', views.dispatch_pdf_viewer, name='dispatch_pdf_viewer'),
    path('dispatch/<int:dispatch_id>/pdf/', views.dispatch_pdf_file, name='dispatch_pdf_file'),
]
