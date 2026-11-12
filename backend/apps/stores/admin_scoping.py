"""Admin mixins that keep relation pickers inside one company.

The API scopes everything to the current company; the admin is used by superusers who
can see every company, so its pickers are limited here instead.
"""

from django.db import models

WRONG_COMPANY = 'Must belong to the same company as this record.'


def _company_id(obj, data=None):
    company = (data or {}).get('company') or getattr(obj, 'company', None)
    return company.pk if company else None


def _check(form, data, fields, company_id):
    """Add an error to each of `fields` whose chosen value is outside `company_id`."""
    for name, path in fields.items():
        value = data.get(name)
        if value is None or name in form.errors:
            continue
        if isinstance(value, models.Model):
            ok = type(value)._default_manager.filter(pk=value.pk, **{path: company_id}).exists()
        else:  # a queryset, from a many-to-many field
            ok = not value.exclude(**{path: company_id}).exists()
        if not ok:
            form.add_error(name, WRONG_COMPANY)


def _limit(base_fields, fields, company_id):
    for name, path in fields.items():
        if name in base_fields:
            base_fields[name].queryset = base_fields[name].queryset.filter(**{path: company_id})


class CompanyLimitedAdmin:
    """For a ModelAdmin: `company_fields` maps a relation field to the ORM path from the
    related model to its Company. Those pickers only offer the edited record's company,
    and saving a value from another company is refused.
    """

    company_fields = {}

    def get_company_id(self, obj, data=None):
        """The record's company: from the submitted form if it is being set there."""
        return _company_id(obj, data)

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        model_admin = self
        fields = {name: path for name, path in self.company_fields.items() if name in form.base_fields}

        class CompanyLimitedForm(form):
            def clean(self):
                data = super().clean()
                company_id = model_admin.get_company_id(self.instance, data)
                if company_id is not None or not self.errors:
                    _check(self, data, fields, company_id)
                return data

        if obj is not None:
            _limit(CompanyLimitedForm.base_fields, fields, self.get_company_id(obj))
        return CompanyLimitedForm


class CompanyLimitedInline:
    """The same for an inline; the company is the parent record's."""

    company_fields = {}

    def get_parent_company_id(self, parent):
        return _company_id(parent)

    def get_formset(self, request, obj=None, **kwargs):
        inline = self

        class CompanyLimitedFormSet(kwargs.get('formset', self.formset)):
            def clean(self):
                super().clean()
                company_id = inline.get_parent_company_id(self.instance)
                if company_id is None:
                    return
                for form in self.forms:
                    data = getattr(form, 'cleaned_data', None)
                    if data and not data.get('DELETE'):
                        _check(form, data, inline.company_fields, company_id)

        formset = super().get_formset(request, obj, **{**kwargs, 'formset': CompanyLimitedFormSet})
        if obj is not None:
            _limit(formset.form.base_fields, self.company_fields, self.get_parent_company_id(obj))
        return formset
