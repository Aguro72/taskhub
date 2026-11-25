from functools import wraps
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect
from .models import Product, UserProductAccess


def require_product(product_slug):
    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def _wrapped_view(request, *args, **kwargs):
            # Superusers bypass all product paywalls and trials
            if request.user.is_superuser:
                return view_func(request, *args, **kwargs)

            product = get_object_or_404(Product, slug=product_slug)
            access, _ = UserProductAccess.objects.get_or_create(
                user=request.user,
                product=product
            )

            # Start free trial on first visit if eligible
            if not access.has_active_access and not access.trial_used and product.trial_days > 0:
                access.start_trial()

            # Allow entry if active
            if access.has_active_access:
                return view_func(request, *args, **kwargs)

            # Otherwise send to checkout
            request.session["post_checkout_url"] = request.get_full_path()
            return redirect('archive_checkout', product_slug=product.slug)

        return _wrapped_view
    return decorator
