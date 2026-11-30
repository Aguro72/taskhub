from django import template

register = template.Library()

@register.filter
def can_access_logistics(user):
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return (
        user.groups.filter(name__iexact='logistics').exists()
        or user.groups.filter(profile__isnull=False).exists()
    )
