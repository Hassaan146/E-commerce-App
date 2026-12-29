from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path

from cart.views import add_cart, cart_detail, cart_remove, update_cart
from home.views import product_detail, product_list
from orders.views import order_create, order_detail, order_pay, payment_success, stripe_webhook

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', product_list, name='product_list'),
    path('<int:id>/<slug:slug>/', product_detail, name='product_detail'),
    path('cart/', cart_detail, name='cart_detail'),
    path('cart/add/<int:product_id>/', add_cart, name='add_cart'),
    path('cart/remove/<int:product_id>/', cart_remove, name='cart_remove'),
    path('cart/update/<int:product_id>/', update_cart, name='update_cart'),
    path('order/create/', order_create, name='order_create'),
    path('order/<int:order_id>/', order_detail, name='order_detail'),
    path('order/<int:order_id>/pay/', order_pay, name='order_pay'),
    path('order/<int:order_id>/success/', payment_success, name='payment_success'),
    path('stripe/webhook/', stripe_webhook, name='stripe_webhook'),
    # Keep this last: it matches any single word, so it would hide the routes below it.
    path('<slug:category_slug>/', product_list, name='product_list_by_category'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
