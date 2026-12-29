from django.db.models import Sum

from .models import CartItem


def cart_count(request):
    """Number of items for the badge in the navigation bar."""
    session = getattr(request, 'session', None)
    cart_id = session.get('cart_id') if session else None
    if not cart_id:
        return {'cart_count': 0}
    total = CartItem.objects.filter(cart_id=cart_id).aggregate(n=Sum('quantity'))['n']
    return {'cart_count': total or 0}
