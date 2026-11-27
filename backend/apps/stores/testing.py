"""Test helpers for creating stores and staff."""

from apps.accounts.models import User

from .models import Company, Store


def create_company(name):
    """A company with nothing in it: no starter store, sections or products."""
    # bulk_create sends no signals, so the new-company setup doesn't run.
    return Company.objects.bulk_create([Company(name=name)])[0]


def create_store(name='Main St', company=None, **fields):
    """A store, in a new empty company of the same name unless `company` is given."""
    company = company or create_company(name)
    return Store.objects.create(company=company, name=name, **fields)


def create_staff(username, *stores, **fields):
    """A staff member of the stores' company, allowed at `stores`."""
    user = User.objects.create_user(username, password='pw', company=stores[0].company, **fields)
    user.stores.add(*stores)
    return user


def form_data(html):
    """The fields a browser would submit for the page's form, as {name: value(s)}."""
    from html.parser import HTMLParser

    class Fields(HTMLParser):
        def __init__(self):
            super().__init__()
            self.data, self.select, self.textarea = {}, None, None

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            name = attrs.get('name')
            if tag == 'input' and name and attrs.get('type') not in ('submit', 'file', 'button'):
                if attrs.get('type') in ('checkbox', 'radio') and 'checked' not in attrs:
                    return
                self.data[name] = attrs.get('value', 'on' if attrs.get('type') == 'checkbox' else '')
            elif tag == 'select' and name:
                self.select = name
                self.data.setdefault(name, [] if 'multiple' in attrs else '')
            elif tag == 'option' and self.select and 'selected' in attrs:
                if isinstance(self.data[self.select], list):
                    self.data[self.select].append(attrs.get('value', ''))
                else:
                    self.data[self.select] = attrs.get('value', '')
            elif tag == 'textarea' and name:
                self.textarea = name
                self.data[name] = ''

        def handle_data(self, text):
            if self.textarea:
                self.data[self.textarea] += text

        def handle_endtag(self, tag):
            if tag == 'select':
                self.select = None
            elif tag == 'textarea':
                self.textarea = None

    parser = Fields()
    parser.feed(html)
    return {name: value.strip('\n') if isinstance(value, str) else value for name, value in parser.data.items()}

