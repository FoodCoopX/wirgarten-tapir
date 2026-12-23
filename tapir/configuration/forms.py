from django import forms
from django.core.validators import MaxLengthValidator
from django.forms import Textarea
from django.utils.translation import gettext_lazy as _

from tapir.configuration.models import TapirParameter, TapirParameterDatatype
from tapir.configuration.parameter import (
    get_parameter_meta,
)
from tapir.configuration.templatetags.configuration import tokenize_parameter
from tapir.utils.forms import DateInput
from tapir.wirgarten.utils import is_debug_instance


def create_field(param: TapirParameter, cache: dict):
    description = f"""<span name="param-key" style="display:none">{param.key}</span>{_(param.description)}"""

    param_meta = get_parameter_meta(param.key)
    if param_meta is None:
        return None

    if param_meta.show_only_when is not None and not param_meta.show_only_when(cache):
        return None
    param_value = param.get_value()

    help_text = description
    if param_meta.warning:
        help_text += (
            '<div class="alert alert-warning fw-bold fs-6 mt-2 mb-0" role="alert">'
            f"{_(param_meta.warning)}</div>"
        )
    if param_meta.vars_hint:
        vars_sorted = ["{" + x + "}" for x in sorted(param_meta.vars_hint)]
        if param.description != "":
            help_text += "<br />"
        help_text += (
            f"<small><strong>Variablen:</strong> {", ".join(vars_sorted)}</small>"
        )

    help_text = tokenize_parameter(help_text, cache=cache)

    options = param_meta.options
    if param_meta.options_callable is not None:
        options = param_meta.options_callable(cache=cache)

    if options is not None and len(options) > 0:
        # A choice list that offers an empty value (for example "Kein fester Produkttyp") must
        # accept it: ``required=True`` would reject the empty value before the choices are checked.
        has_empty_option = any(str(value) == "" for value, _label in options)
        return forms.ChoiceField(
            label=_(param.label),
            help_text=help_text,
            choices=options,
            required=not has_empty_option,
            initial=param_value,
            validators=param_meta.validators,
            disabled=not param.enabled,
        )
    elif param.datatype == TapirParameterDatatype.STRING.value:
        return forms.CharField(
            label=_(param.label),
            help_text=help_text,
            required=False,
            initial=param_value,
            validators=[
                *param_meta.validators,
                MaxLengthValidator(TapirParameter._meta.get_field("value").max_length),
            ],
            widget=Textarea if param_meta.textarea else None,
            disabled=not param.enabled,
        )
    elif param.datatype == TapirParameterDatatype.INTEGER.value:
        return forms.IntegerField(
            label=_(param.label),
            help_text=help_text,
            required=True,
            initial=param_value,
            validators=param_meta.validators,
            disabled=not param.enabled,
        )
    elif param.datatype == TapirParameterDatatype.DECIMAL.value:
        return forms.DecimalField(
            label=_(param.label),
            help_text=help_text,
            required=True,
            initial=param_value,
            validators=param_meta.validators,
            disabled=not param.enabled,
        )
    elif param.datatype == TapirParameterDatatype.BOOLEAN.value:
        return forms.BooleanField(
            label=_(param.label),
            help_text=help_text,
            required=False,
            initial=param_value,
            validators=param_meta.validators,
            disabled=not param.enabled,
        )
    elif param.datatype == TapirParameterDatatype.DATE.value:
        return forms.DateField(
            label=_(param.label),
            help_text=help_text,
            required=False,
            initial=param_value,
            validators=param_meta.validators,
            disabled=not param.enabled,
            widget=DateInput,
        )
    else:
        raise NotImplementedError(
            """Unknown ParameterDatatype for parameter {param.key}: {param.datatype}""".format(
                param=param
            )
        )


class ParameterForm(forms.Form):
    def __init__(self, *args, **kwargs):
        super(ParameterForm, self).__init__(*args, **kwargs)

        params = TapirParameter.objects.order_by("category", "-order_priority", "key")

        if not is_debug_instance():
            params = params.filter(debug=False)

        self.cache = {}

        categories = set()
        for param in params:
            field = create_field(param, cache=self.cache)
            if field is not None:
                self.fields[param.key] = field
                categories.add(param.category)

        self.categories = sorted(
            categories,
            key=lambda category: tokenize_parameter(category, cache=self.cache),
        )

        def get_category(name):
            for p in params:
                if p.key == name:
                    return p.category

        for visible in self.visible_fields():
            visible.category = get_category(visible.name)

    def clean(self):
        cleaned_data = super().clean()
        # Browsers submit textarea line breaks as \r\n
        for key, value in cleaned_data.items():
            if isinstance(value, str):
                cleaned_data[key] = value.replace("\r\n", "\n").replace("\r", "\n")
        return cleaned_data
