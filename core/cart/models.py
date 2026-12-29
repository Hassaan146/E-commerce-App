from decimal import Decimal

from django.db import models

from home.models import Products

TAX_RATE = Decimal('0.10')
MAX_QUANTITY = 99


def tax_on(amount):
    return (amount * TAX_RATE).quantize(Decimal('0.01'))


class CartItem(models.Model):
    cart = models.ForeignKey("Cart", related_name="items", on_delete=models.CASCADE)
    product = models.ForeignKey(Products, related_name="cart", on_delete=models.CASCADE)
    quantity = models.IntegerField(default=1)

    def total_price(self):
        return self.product.price * self.quantity


class Cart(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def get_total_price(self):
        return sum((item.total_price() for item in self.items.select_related('product')), Decimal('0'))

    @property
    def get_tax(self):
        return tax_on(self.get_total_price)

    @property
    def get_total_with_tax(self):
        return self.get_total_price + self.get_tax
