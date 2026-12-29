from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from home.models import Products

from .models import MAX_QUANTITY, Cart, CartItem


def get_cart(request):
    """The visitor's cart, or None. A cart id that no longer exists counts as no cart."""
    return Cart.objects.filter(id=request.session.get('cart_id')).first()


def read_quantity(request):
    """The posted quantity limited to 0-99, or None if it is not a number."""
    try:
        return max(0, min(int(request.POST.get('quantity', 1)), MAX_QUANTITY))
    except ValueError:
        return None


@require_POST
def add_cart(request, product_id):
    product = get_object_or_404(Products, id=product_id, available=True)
    quantity = read_quantity(request)
    if not quantity:
        return JsonResponse({'success': False, 'message': 'Choose a quantity from 1 to 99'}, status=400)
    cart = get_cart(request)
    if cart is None:
        cart = Cart.objects.create()
        request.session['cart_id'] = cart.id
    item, created = CartItem.objects.get_or_create(cart=cart, product=product, defaults={'quantity': quantity})
    if not created:
        item.quantity = min(item.quantity + quantity, MAX_QUANTITY)
        item.save()
    count = sum(i.quantity for i in cart.items.all())
    return JsonResponse({'success': True, 'message': f'Added {product.name} to cart', 'count': count})


def cart_detail(request):
    cart = get_cart(request)
    if cart and not cart.items.exists():
        cart = None
    return render(request, 'cart/details.html', {'cart': cart})


@require_POST
def cart_remove(request, product_id):
    CartItem.objects.filter(cart=get_cart(request), product_id=product_id).delete()
    return redirect('cart_detail')


@require_POST
def update_cart(request, product_id):
    items = CartItem.objects.filter(cart=get_cart(request), product_id=product_id)
    quantity = read_quantity(request)
    if quantity:
        items.update(quantity=quantity)
    elif quantity == 0:
        items.delete()
    return redirect('cart_detail')
