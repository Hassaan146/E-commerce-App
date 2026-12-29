"""Stripe Checkout: open a payment page, and mark an order paid once Stripe confirms the money."""
import stripe
from django.conf import settings
from django.urls import reverse

from .models import Order


def is_configured():
    return bool(settings.STRIPE_SECRET_KEY)


def cents(amount):
    return int(amount * 100)


def line(name, amount, quantity=1):
    return {
        'price_data': {'currency': 'usd', 'unit_amount': cents(amount), 'product_data': {'name': name}},
        'quantity': quantity,
    }


def create_checkout(request, order):
    """Open a Stripe Checkout session for an order and return the address of its payment page."""
    lines = [line(i.product.name, i.price, i.quantity) for i in order.items.select_related('product')]
    if order.tax:
        lines.append(line('Tax', order.tax))
    session = stripe.checkout.Session.create(
        api_key=settings.STRIPE_SECRET_KEY,
        mode='payment',
        line_items=lines,
        customer_email=order.email,
        client_reference_id=str(order.id),
        success_url=request.build_absolute_uri(reverse('payment_success', args=[order.id])),
        cancel_url=request.build_absolute_uri(reverse('order_detail', args=[order.id])),
    )
    order.stripe_session_id = session.id
    order.save(update_fields=['stripe_session_id'])
    return session.url


def confirm(session):
    """Mark the matching order paid, but only for a paid session of the right amount."""
    if session.payment_status != 'paid':
        return False
    order = Order.objects.filter(id=session.client_reference_id).first()
    if order is None or session.currency != 'usd' or session.amount_total != cents(order.get_total_with_tax()):
        return False
    Order.objects.filter(id=order.id).update(paid=True)
    return True


def refresh(order):
    """Ask Stripe about an order whose webhook has not arrived yet."""
    if order.paid or not order.stripe_session_id or not is_configured():
        return
    session = stripe.checkout.Session.retrieve(order.stripe_session_id, api_key=settings.STRIPE_SECRET_KEY)
    if confirm(session):
        order.refresh_from_db()
