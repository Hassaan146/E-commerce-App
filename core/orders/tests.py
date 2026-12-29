import hashlib
import hmac
import json
import time
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

import stripe
from django.test import TestCase, override_settings

from cart.models import Cart
from home.models import Products

from .models import Order

BUYER = {'full_name': 'Test Buyer', 'email': 'buyer@example.com', 'address': '1 Test Street'}
CREATE = 'stripe.checkout.Session.create'
RETRIEVE = 'stripe.checkout.Session.retrieve'


class OrderTestCase(TestCase):
    fixtures = ['catalog.json']

    def checkout(self, quantity=2):
        self.dress = Products.objects.get(name='Blue Dress')
        self.client.post(f'/cart/add/{self.dress.id}/', {'quantity': quantity})
        return self.client.post('/order/create/', BUYER)


@override_settings(STRIPE_SECRET_KEY='')
class OrderTests(OrderTestCase):
    def test_empty_cart_cannot_check_out(self):
        self.assertRedirects(self.client.get('/order/create/'), '/cart/')

    def test_checkout_saves_the_order_and_empties_the_cart(self):
        response = self.checkout()
        order = Order.objects.get()
        self.assertRedirects(response, f'/order/{order.id}/')
        self.assertEqual(order.get_total_with_tax(), Decimal('613.80'))
        self.assertFalse(order.paid)
        self.assertFalse(Cart.objects.exists())

    def test_bad_form_keeps_the_cart(self):
        self.dress = Products.objects.get(name='Blue Dress')
        self.client.post(f'/cart/add/{self.dress.id}/')
        response = self.client.post('/order/create/', {**BUYER, 'email': 'wrong'})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Order.objects.exists())
        self.assertTrue(Cart.objects.exists())

    def test_failure_while_saving_items_rolls_everything_back(self):
        with patch('orders.views.OrderItem.objects.bulk_create', side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.checkout()
        self.assertFalse(Order.objects.exists())
        self.assertTrue(Cart.objects.exists())

    def test_old_orders_keep_their_price(self):
        self.checkout()
        Products.objects.update(price=1)
        self.assertEqual(Order.objects.get().get_total_with_tax(), Decimal('613.80'))

    def test_only_the_buyer_can_open_an_order(self):
        self.checkout()
        url = f'/order/{Order.objects.get().id}/'
        self.assertContains(self.client.get(url), 'buyer@example.com')
        stranger = self.client_class()
        self.assertEqual(stranger.get(url).status_code, 404)
        self.assertEqual(stranger.get(url + 'success/').status_code, 404)
        self.assertEqual(stranger.post(url + 'pay/').status_code, 404)


@override_settings(STRIPE_SECRET_KEY='unit-test', STRIPE_WEBHOOK_SECRET='unit-test')
class PaymentTests(OrderTestCase):
    def setUp(self):
        with patch(CREATE, return_value=SimpleNamespace(id='cs_1', url='https://checkout.stripe.com/x')) as create:
            self.response = self.checkout()
        self.created = create.call_args.kwargs
        self.order = Order.objects.get()

    def session(self, **changes):
        return {'object': 'checkout.session', 'id': 'cs_1', 'payment_status': 'paid', 'currency': 'usd',
                'amount_total': 61380, 'client_reference_id': str(self.order.id), **changes}

    def send_webhook(self, session, secret='unit-test'):
        body = json.dumps({'id': 'evt_1', 'object': 'event', 'type': 'checkout.session.completed',
                           'data': {'object': session}})
        now = int(time.time())
        signature = hmac.new(secret.encode(), f'{now}.{body}'.encode(), hashlib.sha256).hexdigest()
        return self.client_class().post('/stripe/webhook/', body, content_type='application/json',
                                        headers={'Stripe-Signature': f't={now},v1={signature}'})

    def is_paid(self):
        self.order.refresh_from_db()
        return self.order.paid

    def test_buyer_is_sent_to_stripe_with_the_full_amount(self):
        self.assertRedirects(self.response, 'https://checkout.stripe.com/x', fetch_redirect_response=False)
        total = sum(i['price_data']['unit_amount'] * i['quantity'] for i in self.created['line_items'])
        self.assertEqual(total, 61380)
        self.assertEqual(self.created['client_reference_id'], str(self.order.id))

    def test_signed_webhook_marks_the_order_paid(self):
        self.assertEqual(self.send_webhook(self.session()).status_code, 200)
        self.assertTrue(self.is_paid())

    def test_forged_webhook_is_refused(self):
        self.assertEqual(self.send_webhook(self.session(), secret='guess').status_code, 400)
        self.assertFalse(self.is_paid())

    def test_wrong_amount_or_unpaid_session_changes_nothing(self):
        for changes in ({'amount_total': 100}, {'currency': 'pkr'}, {'payment_status': 'unpaid'},
                        {'client_reference_id': '999999'}, {'client_reference_id': None}):
            self.assertEqual(self.send_webhook(self.session(**changes)).status_code, 200)
            self.assertFalse(self.is_paid(), changes)

    def test_success_page_asks_stripe_instead_of_trusting_the_visit(self):
        url = f'/order/{self.order.id}/success/'
        with patch(RETRIEVE, return_value=SimpleNamespace(**self.session(payment_status='unpaid'))):
            self.assertContains(self.client.get(url), 'Waiting for Stripe')
        self.assertFalse(self.is_paid())
        with patch(RETRIEVE, return_value=SimpleNamespace(**self.session())):
            self.assertContains(self.client.get(url), 'Payment received')
        self.assertTrue(self.is_paid())

    def test_stripe_outage_keeps_the_order_and_offers_a_retry(self):
        with patch(CREATE, side_effect=stripe.APIConnectionError('down')), self.assertLogs('orders.views', 'ERROR'):
            response = self.client.post(f'/order/{self.order.id}/pay/', follow=True)
        self.assertContains(response, 'Pay now')
        self.assertContains(response, 'did not open')

    def test_paid_order_cannot_be_paid_twice(self):
        Order.objects.update(paid=True)
        with patch(CREATE) as create:
            self.client.post(f'/order/{self.order.id}/pay/')
        create.assert_not_called()
