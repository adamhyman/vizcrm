from django.contrib import admin

from apps.stores.admin_scoping import CompanyLimitedAdmin, CompanyLimitedInline

from .models import PriceList, PriceListItem, Product, Section, StoreProduct, Upcharge


@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display = ('name', 'company', 'position', 'retail', 'active')
    list_filter = ('company', 'active')
    list_editable = ('position', 'retail', 'active')


class StoreProductInline(CompanyLimitedInline, admin.TabularInline):
    model = StoreProduct
    extra = 0
    verbose_name = 'store price / availability'
    verbose_name_plural = 'store prices / availability'
    # Only the product's own company's stores can price or hide it.
    company_fields = {'store': 'company'}


@admin.register(Product)
class ProductAdmin(CompanyLimitedAdmin, admin.ModelAdmin):
    company_fields = {'price_lists': 'company'}

    list_display = ('name', 'section', 'pricing_unit', 'price', 'express_price', 'pieces_per_unit', 'active')
    list_filter = ('section__company', 'section', 'pricing_unit', 'active', 'available_online')
    list_editable = ('price', 'express_price', 'active')
    search_fields = ('name', 'sku')
    filter_horizontal = ('price_lists',)
    inlines = [StoreProductInline]

    def get_company_id(self, obj, data=None):
        # A product's company is its section's.
        section = (data or {}).get('section') or getattr(obj, 'section', None)
        return section.company_id if section else None


class PriceListItemInline(CompanyLimitedInline, admin.TabularInline):
    model = PriceListItem
    extra = 0
    autocomplete_fields = ('product',)
    company_fields = {'product': 'section__company'}


@admin.register(PriceList)
class PriceListAdmin(admin.ModelAdmin):
    list_display = ('name', 'company', 'is_default')
    inlines = [PriceListItemInline]


@admin.register(Upcharge)
class UpchargeAdmin(CompanyLimitedAdmin, admin.ModelAdmin):
    list_display = ('name', 'company', 'kind', 'amount', 'active')
    filter_horizontal = ('products',)
    company_fields = {'products': 'section__company'}
