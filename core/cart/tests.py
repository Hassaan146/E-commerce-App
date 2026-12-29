from decimal import Decimal

from django.test import TestCase

from home.models import Products

from .models import Cart, CartItem


class CartTests(TestCase):
    fixtures = ['catalog.json']

    def setUp(self):
        # Two products whose ids differ from their cart item ids.
        self.dress = Products.objects.get(name='Blue Dress')
        self.shorts = Products.objects.get(name='Shorts')

    def add(self, product, quantity=1):
        return self.client.post(f'/cart/add/{product.id}/', {'quantity': quantity})

    def test_add_uses_the_chosen_quantity_and_adds_up(self):
        self.assertEqual(self.add(self.dress, 3).json()['count'], 3)
        self.assertEqual(self.add(self.dress, 2).json()['count'], 5)
        self.assertEqual(CartItem.objects.get().quantity, 5)

    def test_add_rejects_bad_quantities(self):
        for quantity in ('0', '-4', 'many', ''):
            self.assertEqual(self.add(self.dress, quantity).status_code, 400, quantity)
        self.assertFalse(Cart.objects.exists())

    def test_quantity_never_passes_99(self):
        self.add(self.dress, 98)
        self.add(self.dress, 50)
        self.assertEqual(CartItem.objects.get().quantity, 99)

    def test_cart_page_buttons_point_at_the_right_product(self):
        self.add(self.dress)
        response = self.client.get('/cart/')
        self.assertContains(response, f'action="/cart/update/{self.dress.id}/"')
        self.assertContains(response, f'action="/cart/remove/{self.dress.id}/"')

    def test_update_and_remove(self):
        self.add(self.dress)
        self.add(self.shorts)
        self.client.post(f'/cart/update/{self.dress.id}/', {'quantity': 4})
        self.assertEqual(CartItem.objects.get(product=self.dress).quantity, 4)
        self.client.post(f'/cart/update/{self.dress.id}/', {'quantity': 'x'})
        self.assertEqual(CartItem.objects.get(product=self.dress).quantity, 4)
        self.client.post(f'/cart/update/{self.dress.id}/', {'quantity': 0})
        self.client.post(f'/cart/remove/{self.shorts.id}/')
        self.assertFalse(CartItem.objects.exists())

    def test_a_link_cannot_remove_an_item(self):
        self.add(self.dress)
        self.assertEqual(self.client.get(f'/cart/remove/{self.dress.id}/').status_code, 405)

    def test_visitors_cannot_change_each_others_carts(self):
        self.add(self.dress)
        other = self.client_class()
        other.post(f'/cart/remove/{self.dress.id}/')
        other.post(f'/cart/update/{self.dress.id}/', {'quantity': 9})
        self.assertEqual(CartItem.objects.get().quantity, 1)

    def test_totals_include_ten_percent_tax(self):
        self.add(self.dress, 2)
        cart = Cart.objects.get()
        self.assertEqual(cart.get_total_price, Decimal('558.00'))
        self.assertEqual(cart.get_tax, Decimal('55.80'))
        self.assertEqual(cart.get_total_with_tax, Decimal('613.80'))

    def test_deleted_cart_shows_an_empty_cart(self):
        self.add(self.dress)
        Cart.objects.all().delete()
        self.assertContains(self.client.get('/cart/'), 'Your cart is empty')
        self.assertEqual(self.add(self.dress).status_code, 200)
