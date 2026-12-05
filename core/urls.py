from django.urls import path
from . import views

urlpatterns = [
    # ... your existing urls ...
    path("chat/", views.chat_room, name="chat_general"),
    path("chat/room/<str:room_name>/", views.chat_room, name="chat_room"),
    path("chat/dm/<int:user_id>/", views.chat_dm, name="chat_dm"),
]