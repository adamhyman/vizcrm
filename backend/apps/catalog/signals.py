from decimal import Decimal

from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.stores.models import Company, Store

from .models import Product, Section

DEFAULT_STORE_NAME = 'Store 1'

# The catalog every new company starts with: (section, [(product, price, pieces_per_unit, pricing_unit)]).
# Retail is for goods sold as-is.
DEFAULT_CATALOG = [
    ('Dry Cleaning', [
        ('Shirt', '4.25', 1, 'piece'), ('Blouse', '6.00', 1, 'piece'), ('Trousers', '6.50', 1, 'piece'),
        ('Skirt', '6.50', 1, 'piece'), ('Dress', '12.00', 1, 'piece'), ('Jacket', '8.50', 1, 'piece'),
        ('Two-Piece Suit', '14.00', 2, 'piece'), ('Three-Piece Suit', '18.00', 3, 'piece'),
        ('Coat', '16.00', 1, 'piece'), ('Sweater', '7.00', 1, 'piece'), ('Tie', '4.50', 1, 'piece'),
    ]),
    ('Laundry', [
        ('Wash & Fold', '2.10', 1, 'weight'), ('Comforter', '28.00', 1, 'piece'),
        ('Duvet Cover', '14.00', 1, 'piece'), ('Pillowcase', '2.50', 1, 'piece'),
        ('Tablecloth', '9.00', 1, 'piece'), ('Bath Towel', '3.00', 1, 'piece'),
    ]),
    ('Pressed Only', [
        ('Shirt (press)', '2.50', 1, 'piece'), ('Trousers (press)', '4.00', 1, 'piece'),
        ('Dress (press)', '7.00', 1, 'piece'),
    ]),
    ('Alterations', [
        ('Hem Trousers', '15.00', 1, 'piece'), ('Take In Waist', '20.00', 1, 'piece'),
        ('Shorten Sleeves', '22.00', 1, 'piece'), ('Replace Zipper', '18.00', 1, 'piece'),
        ('Shorten Skirt', '10.00', 1, 'piece'),
    ]),
    ('Repairs', [
        ('Sew Button', '2.00', 1, 'piece'), ('Patch Hole', '10.00', 1, 'piece'),
        ('Heel Tips', '12.00', 1, 'piece'),
    ]),
    ('Retail', [
        ('Lint Roller', '5.00', 1, 'piece'), ('Garment Bag', '8.00', 1, 'piece'),
    ]),
]


@receiver(post_save, sender=Company)
def set_up_new_company(sender, instance, created, raw, **kwargs):
    """Give a new company its first store and the default sections and products."""
    if not created or raw:
        return
    Store.objects.create(company=instance, name=DEFAULT_STORE_NAME)
    for position, (section_name, products) in enumerate(DEFAULT_CATALOG, start=1):
        section = Section.objects.create(
            company=instance, name=section_name, position=position, retail=section_name == 'Retail'
        )
        Product.objects.bulk_create(
            Product(
                section=section, name=name, price=Decimal(price), pieces_per_unit=pieces,
                pricing_unit=unit, position=product_position,
            )
            for product_position, (name, price, pieces, unit) in enumerate(products, start=1)
        )
