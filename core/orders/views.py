import logging

import stripe
from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.http import Http404, HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from cart.views import get_cart

from . import payments
from .forms import OrderCreateform
from .models import Order, OrderItem

logger = logging.getLogger(__name__)


def get_own_order(request, order_id):
    """Only the browser that placed an order may open it: the page shows a name, email and address."""
    if order_id not in request.session.get('order_ids', []):
        raise Http404
    return get_object_or_404(Order, id=order_id)


def go_to_payment(request, order):
    if order.paid or not payments.is_configured():
        return redirect('order_detail', order_id=order.id)
    try:
        return redirect(payments.create_checkout(request, order))
    except stripe.StripeError:
        logger.exception('Could not open Stripe Checkout for order %s', order.id)
        messages.error(request, 'Your order is saved, but the payment page did not open. Please try again.')
        return redirect('order_detail', order_id=order.id)


def order_create(request):
    cart = get_cart(request)
    if cart is None or not cart.items.exists():
        return redirect('cart_detail')

    form = OrderCreateform(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            order = form.save(commit=False)
            order.tax = cart.get_tax
            order.save()
            OrderItem.objects.bulk_create(
                OrderItem(order=order, product=item.product, price=item.product.price, quantity=item.quantity)
                for item in cart.items.select_related('product')
            )
            cart.delete()
        del request.session['cart_id']
        request.session['order_ids'] = [*request.session.get('order_ids', []), order.id]
        return go_to_payment(request, order)

    return render(request, 'orders/order_create.html', {'cart': cart, 'form': form})


def order_detail(request, order_id):
    order = get_own_order(request, order_id)
    return render(request, 'orders/order_confirmation.html', {
        'order': order,
        'can_pay': payments.is_configured() and not order.paid,
    })


@require_POST
def order_pay(request, order_id):
    return go_to_payment(request, get_own_order(request, order_id))


def payment_success(request, order_id):
    """Stripe sends the buyer here. Opening this address is not proof of payment, so ask Stripe."""
    order = get_own_order(request, order_id)
    try:
        payments.refresh(order)
    except stripe.StripeError:
        logger.exception('Could not check the payment of order %s', order.id)
    return render(request, 'orders/payment_success.html', {'order': order})


@csrf_exempt
@require_POST
def stripe_webhook(request):
    """Stripe reports payments here, even if the buyer closes the browser before returning."""
    if not settings.STRIPE_WEBHOOK_SECRET:
        raise Http404
    try:
        event = stripe.Webhook.construct_event(
            request.body, request.headers.get('Stripe-Signature', ''), settings.STRIPE_WEBHOOK_SECRET
        )
    except (ValueError, stripe.SignatureVerificationError):
        return HttpResponseBadRequest('Invalid webhook')
    if event.type in ('checkout.session.completed', 'checkout.session.async_payment_succeeded'):
        payments.confirm(event.data.object)
    return HttpResponse(status=200)
