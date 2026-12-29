from django.test import TestCase

from .models import Category, Products


class CatalogTests(TestCase):
    fixtures = ['catalog.json']

    def test_lists_available_products_only(self):
        Products.objects.filter(name='Shorts').update(available=False)
        response = self.client.get('/')
        self.assertContains(response, 'Blue Dress')
        self.assertNotContains(response, 'Shorts')

    def test_filters_by_category(self):
        response = self.client.get('/dress/')
        self.assertEqual({p.name for p in response.context['products']}, {'Blue Dress', 'Green Dress'})
        self.assertEqual(self.client.get('/no-such-category/').status_code, 404)

    def test_search(self):
        response = self.client.get('/', {'q': 'leather'})
        self.assertEqual({p.name for p in response.context['products']}, {'Leather Jacket'})
        self.assertContains(self.client.get('/', {'q': 'zzz'}), 'Nothing matches')

    def test_product_page_shows_the_description(self):
        product = Products.objects.get(name='Blue Dress')
        response = self.client.get(product.get_absolute_url())
        self.assertContains(response, product.description[:30])

    def test_unavailable_product_is_hidden(self):
        category = Category.objects.first()
        product = Products.objects.create(category=category, name='Old', slug='old', price=1, available=False)
        self.assertEqual(self.client.get(product.get_absolute_url()).status_code, 404)
