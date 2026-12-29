from django.db.models import Q
from django.shortcuts import get_object_or_404, render

from .models import Category, Products


def product_list(request, category_slug=None):
    category = None
    products = Products.objects.filter(available=True).order_by('-created', '-id')
    if category_slug:
        category = get_object_or_404(Category, slug=category_slug)
        products = products.filter(category=category)
    query = request.GET.get('q', '').strip()
    if query:
        products = products.filter(Q(name__icontains=query) | Q(description__icontains=query))
    return render(request, 'home/list.html', {
        'category': category,
        'products': products,
        'categories': Category.objects.order_by('name'),
        'query': query,
    })


def product_detail(request, id, slug):
    product = get_object_or_404(Products, id=id, slug=slug, available=True)
    return render(request, 'home/detail.html', {'product': product})
