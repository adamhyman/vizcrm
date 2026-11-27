"""The admin's relation pickers stay inside one company, even for superusers."""

from decimal import Decimal as D

from django.contrib import admin
from django.test import TestCase

from apps.accounts.models import User
from apps.catalog.models import PriceList, PriceListItem, Product, Section, StoreProduct, Upcharge
from apps.contacts.models import BusinessAccount, Customer, CustomerGroup
from apps.orders.services import NewItem, create_order

from .admin_scoping import WRONG_COMPANY
from .testing import create_company, create_staff, create_store, form_data


class AdminCompanyLimitTests(TestCase):
    def setUp(self):
        self.store = create_store('Downtown')
        self.company = self.store.company
        self.section = Section.objects.create(company=self.company, name='Dry Cleaning')
        self.suit = Product.objects.create(section=self.section, name='Suit', price=D('10.00'))
        self.our_list = PriceList.objects.create(company=self.company, name='Ours')
        self.customer = Customer.objects.create(company=self.company, first_name='Jane', phone='310 555 0123')

        # A differently named company, so "Elsewhere" in a page can only be the store.
        self.their_store = create_store('Elsewhere', company=create_company('Other Co'))
        theirs = self.their_store.company
        self.their_section = Section.objects.create(company=theirs, name='Dry Cleaning')
        self.their_product = Product.objects.create(section=self.their_section, name='Secret', price=D('1.00'))
        self.their_list = PriceList.objects.create(company=theirs, name='Theirs')
        self.their_group = CustomerGroup.objects.create(company=theirs, name='Their VIPs')
        self.their_business = BusinessAccount.objects.create(company=theirs, name='Their Hotel')

        self.client.force_login(User.objects.create_superuser('boss', 'b@example.com', 'pw'))

    def page(self, url):
        return self.client.get(url).content.decode()

    def submit(self, url, **changes):
        data = form_data(self.page(url))
        data.update(changes)
        return self.client.post(url, data)

    def assert_refused(self, response):
        self.assertEqual(response.status_code, 200)
        self.assertIn(WRONG_COMPANY, response.content.decode())

    # Pickers on existing records only offer the record's company.

    def test_product_list_shows_company_and_stores(self):
        uptown = create_store('Uptown', company=self.company)
        closed = create_store('Closed Branch', company=self.company)
        StoreProduct.objects.create(store=closed, product=self.suit, available=False)
        product_admin = admin.site._registry[Product]
        suit = product_admin.get_queryset(None).get(pk=self.suit.pk)
        self.assertEqual(product_admin.company_name(suit), 'Downtown')
        self.assertEqual(product_admin.store_names(suit), f'{self.store.name}, {uptown.name}')
        page = self.page('/admin/catalog/product/')
        self.assertIn('Other Co', page)
        self.assertIn('Downtown, Uptown', page)

    def test_pickers_offer_only_the_records_company(self):
        cases = [
            (f'/admin/catalog/product/{self.suit.pk}/change/', '>Ours</option>', '>Theirs</option>'),
            (f'/admin/contacts/customer/{self.customer.pk}/change/', '>Downtown</option>', '>Elsewhere</option>'),
            (f'/admin/contacts/customer/{self.customer.pk}/change/', '>Ours</option>', '>Their VIPs</option>'),
        ]
        for url, offered, hidden in cases:
            with self.subTest(url=url, hidden=hidden):
                html = self.page(url)
                self.assertIn(offered, html)
                self.assertNotIn(hidden, html)

    def test_user_stores_are_limited_to_their_company(self):
        user = create_staff('alex', self.store)
        url = f'/admin/accounts/user/{user.pk}/change/'
        self.assertNotIn('>Elsewhere</option>', self.page(url))
        self.assertEqual(self.submit(url, stores=[self.their_store.pk]).status_code, 200)
        self.assertEqual(list(user.stores.all()), [self.store])

    # Saving a value from another company is refused, including on new records.

    def test_new_product_price_lists_must_match_its_section(self):
        url = '/admin/catalog/product/add/'
        fields = {'name': 'Coat', 'section': self.section.pk, 'price': '15.00'}
        self.assert_refused(self.submit(url, price_lists=[self.their_list.pk], **fields))
        self.assertEqual(self.submit(url, price_lists=[self.our_list.pk], **fields).status_code, 302)
        self.assertEqual(list(Product.objects.get(name='Coat').price_lists.all()), [self.our_list])

    def test_new_product_store_availability_must_be_for_its_company(self):
        url = '/admin/catalog/product/add/'
        fields = {'name': 'Coat', 'section': self.section.pk, 'price': '15.00', 'store_settings-TOTAL_FORMS': '1',
                  'store_settings-0-available': 'on'}
        self.assert_refused(self.submit(url, **fields, **{'store_settings-0-store': self.their_store.pk}))
        self.assertEqual(self.submit(url, **fields, **{'store_settings-0-store': self.store.pk}).status_code, 302)
        self.assertEqual(StoreProduct.objects.get(product__name='Coat').store, self.store)

    def test_price_list_items_must_be_the_companys_products(self):
        url = f'/admin/catalog/pricelist/{self.our_list.pk}/change/'
        item = {'items-TOTAL_FORMS': '1', 'items-0-price': '8.00'}
        self.assertEqual(self.submit(url, **item, **{'items-0-product': self.their_product.pk}).status_code, 200)
        self.assertEqual(self.submit(url, **item, **{'items-0-product': self.suit.pk}).status_code, 302)
        self.assertEqual(PriceListItem.objects.get().product, self.suit)

    def test_upcharge_products_must_be_the_companys(self):
        url = '/admin/catalog/upcharge/add/'
        fields = {'company': self.company.pk, 'name': 'Stain', 'amount': '3.00'}
        self.assert_refused(self.submit(url, products=[self.their_product.pk], **fields))
        self.assertEqual(self.submit(url, products=[self.suit.pk], **fields).status_code, 302)
        self.assertEqual(list(Upcharge.objects.get().products.all()), [self.suit])

    def test_customer_business_and_groups_must_be_the_companys(self):
        url = f'/admin/contacts/customer/{self.customer.pk}/change/'
        self.assertEqual(self.submit(url, business=self.their_business.pk).status_code, 200)
        self.assertEqual(self.submit(url, groups=[self.their_group.pk]).status_code, 200)
        self.customer.refresh_from_db()
        self.assertIsNone(self.customer.business)
        self.assertEqual(self.customer.groups.count(), 0)

    def test_new_customer_is_checked_against_the_chosen_company(self):
        url = '/admin/contacts/customer/add/'
        fields = {'company': self.company.pk, 'first_name': 'Ana', 'phone': '555 1234'}
        self.assert_refused(self.submit(url, price_list=self.their_list.pk, **fields))
        self.assertEqual(self.submit(url, price_list=self.our_list.pk, **fields).status_code, 302)

    def test_order_store_and_customer_stay_in_its_company(self):
        order = create_order(self.store, None, self.customer, [NewItem(self.suit)])
        stranger = Customer.objects.create(company=self.their_store.company, first_name='Sam', phone='1')
        url = f'/admin/orders/order/{order.pk}/change/'
        self.assertNotIn('>Elsewhere</option>', self.page(url))
        self.assertEqual(self.submit(url, store=self.their_store.pk).status_code, 200)
        self.assertEqual(self.submit(url, customer=stranger.pk).status_code, 200)
        order.refresh_from_db()
        self.assertEqual((order.store, order.customer), (self.store, self.customer))
