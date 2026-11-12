from django.db import migrations


def remove_default_list_prices(apps, schema_editor):
    """The default price list means the products' own prices; prices entered on it were never used."""
    apps.get_model('catalog', 'PriceListItem').objects.filter(price_list__is_default=True).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('catalog', '0006_store_prices_to_price_lists'),
    ]

    operations = [
        migrations.RunPython(remove_default_list_prices, migrations.RunPython.noop),
    ]
