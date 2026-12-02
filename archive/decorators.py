from functools import wraps
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import redirect
from .models import Product, UserProductAccess


def require_product(service_slug):
    """
    Universal access decorator.
    Usage: @require_product("document-archive") or @require_product("courier-logistics")
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())

            if request.user.is_superuser:
                return view_func(request, *args, **kwargs)

            # Check if the service itself is configured as completely free
            if Product.objects.filter(service_slug=service_slug, billing_type='free').exists():
                return view_func(request, *args, **kwargs)

            # Check user's single subscription row for this service
            access = UserProductAccess.objects.filter(
                user=request.user,
                service_slug=service_slug,
            ).first()

            if access and access.has_active_access:
                return view_func(request, *args, **kwargs)

            # Redirect to the 3-card pricing page for this service
            return redirect('service_plans', service_slug=service_slug)

        return _wrapped_view
    return decorator
