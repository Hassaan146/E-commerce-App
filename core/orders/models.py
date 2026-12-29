from decimal import Decimal

from django.db import models

from home.models import Products


class Order(models.Model):
    full_name = models.CharField(max_length=100)
    email = models.EmailField()
    address = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    # Saved at checkout, so a later change to the tax rate cannot change an old order.
    tax = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    paid = models.BooleanField(default=False)
    stripe_session_id = models.CharField(max_length=255, blank=True)

    def __str__(self):
        return f'Order {self.id}'

    def get_total_cost(self):
        return sum((item.get_cost() for item in self.items.all()), Decimal('0'))

    def get_total_with_tax(self):
        return self.get_total_cost() + self.tax


class OrderItem(models.Model):
    order = models.ForeignKey(Order, related_name='items', on_delete=models.CASCADE)
    product = models.ForeignKey(Products, related_name="order_items", on_delete=models.CASCADE)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)

    def get_cost(self):
        return self.price * self.quantity
