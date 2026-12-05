from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render

from .wschat_utils import get_taskhub_dm_room, make_wschat_token

User = get_user_model()

DEFAULT_ROOMS = [
    {"slug": "general", "label": "general"},
    # {"slug": "support", "label": "support"},
]


def _base_chat_context(request, room_name, room_title, active_dm_user_id=None):
    token = make_wschat_token(request.user.username, room_name)
    dm_users = User.objects.exclude(id=request.user.id).order_by("username")
    return {
        "room_name": room_name,
        "room_title": room_title,
        "wschat_token": token,
        "wschat_host": settings.WSCHAT_HOST,
        "current_username": request.user.username,
        "rooms": DEFAULT_ROOMS,
        "dm_users": dm_users,
        "active_dm_user_id": active_dm_user_id,
    }


@login_required
def chat_room(request, room_name="general"):
    context = _base_chat_context(
        request,
        room_name=room_name,
        room_title=f"#{room_name}",
    )
    return render(request, "core/chat.html", context)


@login_required
def chat_dm(request, user_id):
    other_user = get_object_or_404(User, id=user_id)
    room_name = get_taskhub_dm_room(request.user.id, other_user.id)
    display_name = other_user.get_full_name() or other_user.username
    context = _base_chat_context(
        request,
        room_name=room_name,
        room_title=f"@ {display_name}",
        active_dm_user_id=other_user.id,
    )
    context["other_user"] = other_user
    return render(request, "core/chat.html", context)
