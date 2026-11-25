from django import template
from archive.models import Product

register = template.Library()


@register.filter(name="has_product")
def has_product(user, product_slug):
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    product = Product.objects.filter(slug=product_slug).first()
    return product.user_has_access(user) if product else False
