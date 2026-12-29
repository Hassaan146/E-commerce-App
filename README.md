# E-commerce App

An online shop built with Django: product catalog, search, cart, checkout, and Stripe payments.

![Product list](docs/list.jpg)

## What it does

- **Catalog:** categories, search, and product pages, managed from the Django admin.
- **Cart:** kept in the visitor's session, no account needed. Quantities are limited to 1-99.
- **Checkout:** the order, its items, prices, and tax are saved in one database transaction.
- **Payment:** Stripe Checkout. An order is marked paid only when Stripe confirms it, through a signed webhook or a direct check, and only if the amount matches.
- **Privacy:** an order page opens only in the browser that placed the order.

![Cart](docs/cart.jpg)

## Run it

Needs Python 3.10 or newer.

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
cd core
python manage.py migrate
python manage.py loaddata catalog      # 4 categories, 8 sample products
python manage.py createsuperuser       # optional, for /admin/
python manage.py runserver
```

Open http://localhost:8000.

### Turn on payments (test mode)

1. Put your Stripe **test** secret key in `.env` as `STRIPE_SECRET_KEY`.
2. Run `stripe listen --forward-to localhost:8000/stripe/webhook/` and put the `whsec_...` value it prints in `STRIPE_WEBHOOK_SECRET`.
3. Pay with the card `4242 4242 4242 4242`.

Without keys the shop still works. Orders are saved as unpaid.

## Tests

```bash
cd core && DEBUG=true python manage.py test
```

27 tests cover the catalog, cart, order privacy, rollback, and payments (forged webhooks, wrong amounts, Stripe outages). Stripe is replaced by a stand-in, so no key is needed. GitHub Actions runs them on every push.

## Code map

| Folder | Holds |
| --- | --- |
| `core/home` | Categories, products, search |
| `core/cart` | Session cart, totals, tax |
| `core/orders` | Orders, `payments.py` (Stripe), webhook |
| `core/templates` | Page layout and navigation |

## Limits

- No customer accounts, stock counts, shipping costs, or emails.
- Uses SQLite and serves uploaded images only while `DEBUG=true`. A real deployment needs a production database and file storage.
- Tax is a fixed 10% example.
