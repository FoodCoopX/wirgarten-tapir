from django import forms
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from localflavor.generic.validators import IBANValidator

from tapir.configuration.parameter import get_parameter_value
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import legal_status_is_cooperative


class PaymentDataForm(forms.Form):
    account_owner = forms.CharField(label=_("Kontoinhaber*in"))
    iban = forms.CharField(label=_("IBAN"))

    def __init__(self, *args, instance=None, **kwargs):
        super(PaymentDataForm, self).__init__(*args, **kwargs)

        self.instance = instance
        self.fields["sepa_consent"] = forms.BooleanField(
            label=self.get_sepa_consent_label(cache={}),
            required=True,
        )

    @staticmethod
    def get_sepa_consent_label(cache: dict) -> str:
        coop_shares_part = ""
        if legal_status_is_cooperative(cache=cache):
            coop_shares_part = "die gezeichneten Geschäftsanteile sowie "
        return _(
            "Ich ermächtige die {site_name}, {coop_shares_part}die monatlichen "
            "Beträge für den Ernteanteil und ggf. weitere Produkte mittels "
            "Lastschrift von meinem Bankkonto einzuziehen. Zugleich weise ich "
            "mein Kreditinstitut an, die gezogene Lastschrift einzulösen."
        ).format(
            site_name=get_parameter_value(ParameterKeys.SITE_NAME, cache=cache),
            coop_shares_part=coop_shares_part,
        )

    colspans = {"sepa_consent": 2}
    n_columns = 2

    def get_initial_for_field(self, field, field_name):
        if not hasattr(self, "instance") or self.instance is None:
            return

        if field_name in ["account_owner", "iban"]:
            return getattr(self.instance, field_name)
        else:
            return super().get_initial_for_field(field, field_name)

    def clean_iban(self):
        # Théo 17.03.22 : I tried just putting iban and bic as fields in the Meta class,
        # I was getting django errors that I didn't manage to solve, so I made them manually.
        iban = self.cleaned_data["iban"]
        try:
            IBANValidator()(iban)
        except ValidationError:
            self.add_error("iban", _("Ungültige IBAN"))
        return iban
