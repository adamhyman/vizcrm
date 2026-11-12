from django.db import migrations
from django.db.models import Q


def list_name(PriceList, store):
    name = base = store.name[:60]
    n = 2
    while PriceList.objects.filter(company_id=store.company_id, name=name).exists():
        suffix = f' ({n})'
        name = base[:60 - len(suffix)] + suffix
        n += 1
    return name


def move_store_prices(apps, schema_editor):
    """Turn each store's own product prices into a price list that becomes the store's default.

    A store that already had a default price list gets a copy of it with the store's
    prices added (the list's own prices win, as they did before), so other stores and
    customers on the original list are unaffected.
    """
    Store = apps.get_model('stores', 'Store')
    Order = apps.get_model('orders', 'Order')
    Product = apps.get_model('catalog', 'Product')
    PriceList = apps.get_model('catalog', 'PriceList')
    PriceListItem = apps.get_model('catalog', 'PriceListItem')
    StoreProduct = apps.get_model('catalog', 'StoreProduct')

    priced = StoreProduct.objects.exclude(price=None, express_price=None).select_related('product')
    for store in Store.objects.filter(pk__in=priced.values('store')).select_related('default_price_list'):
        old = store.default_price_list
        # The company's default list never held prices of its own.
        base = old if old is not None and not old.is_default else None
        new = PriceList.objects.create(company_id=store.company_id, name=list_name(PriceList, store))

        prices = {}
        if base is not None:
            prices = {item.product_id: (item.price, item.express_price) for item in base.items.all()}
        for setting in priced.filter(store=store):
            product = setting.product
            prices.setdefault(product.pk, (
                setting.price if setting.price is not None else product.price,
                setting.express_price if setting.express_price is not None else product.express_price,
            ))
        PriceListItem.objects.bulk_create([
            PriceListItem(price_list=new, product_id=product_id, price=price, express_price=express_price)
            for product_id, (price, express_price) in prices.items()
        ])

        # Products limited to certain price lists stay orderable wherever they were.
        limited = Product.objects.filter(section__company_id=store.company_id).exclude(price_lists=None)
        if base is not None:
            limited = limited.filter(price_lists=base)
        for product in limited.distinct():
            product.price_lists.add(new)

        # Orders priced with the store's prices keep them if they are edited later.
        on_old = Q(price_list=base) if base is not None else Q(price_list=None) | Q(price_list__is_default=True)
        store.orders.filter(on_old).update(price_list=new)
        store.default_price_list = new
        store.save(update_fields=['default_price_list'])

    # What's left only says "this store sells it", which is the default.
    StoreProduct.objects.filter(available=True).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('catalog', '0005_company_catalog_store_products'),
        ('orders', '0006_company_order_numbers'),
        ('stores', '0013_remove_company_express_multiplier_and_more'),
    ]

    operations = [
        migrations.RunPython(move_store_prices, migrations.RunPython.noop),
        migrations.RemoveField(model_name='storeproduct', name='price'),
        migrations.RemoveField(model_name='storeproduct', name='express_price'),
    ]
