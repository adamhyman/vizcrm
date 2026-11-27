from django.contrib import admin

from apps.stores.admin_scoping import CompanyLimitedAdmin

from .models import BusinessAccount, Customer, CustomerGroup


@admin.register(Customer)
class CustomerAdmin(CompanyLimitedAdmin, admin.ModelAdmin):
    company_fields = {'home_store': 'company', 'business': 'company', 'price_list': 'company', 'groups': 'company'}
    list_display = ('id', 'full_name', 'phone', 'email', 'city', 'business', 'company', 'created_at')
    list_display_links = ('id', 'full_name')
    list_filter = ('company', 'home_store', 'business', 'groups', 'marketing_opt_in')
    search_fields = ('first_name', 'last_name', 'phone_digits', 'email', 'street_address')
    autocomplete_fields = ('business',)
    filter_horizontal = ('groups',)
    fieldsets = (
        ('General', {'fields': (
            ('company', 'home_store'), ('first_name', 'last_name'), 'phone', 'email', 'notification_method', 'marketing_opt_in',
        )}),
        ('Address', {'fields': (
            'street_address', 'unit', ('city', 'region', 'postal_code'), ('latitude', 'longitude'),
            'driver_instructions',
        )}),
        ('Billing', {'fields': ('business', 'price_list', 'discount_percent', 'groups')}),
        ('Preferences & notes', {'fields': ('preferences', 'notes', 'private_notes')}),
    )


@admin.register(BusinessAccount)
class BusinessAccountAdmin(CompanyLimitedAdmin, admin.ModelAdmin):
    company_fields = {'price_list': 'company'}
    list_display = ('name', 'contact_name', 'phone', 'company', 'active')
    list_filter = ('company', 'active')
    search_fields = ('name', 'contact_name')


@admin.register(CustomerGroup)
class CustomerGroupAdmin(admin.ModelAdmin):
    list_display = ('name', 'company')
    list_filter = ('company',)
