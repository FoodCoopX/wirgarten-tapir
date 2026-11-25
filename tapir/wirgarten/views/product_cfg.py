import itertools
import json
import re

from django.contrib.auth.decorators import permission_required
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.db.models import Q
from django.http import HttpResponseRedirect
from django.urls import reverse_lazy
from django.views import generic
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods

from tapir.wirgarten.constants import Permission, DeliveryCycleDict
from tapir.wirgarten.forms.product_cfg.period_product_cfg_forms import (
    ProductForm,
    GrowingPeriodForm,
)
from tapir.wirgarten.models import (
    ProductType,
    Product,
    ProductCapacity,
    GrowingPeriod,
    TaxRate,
    ProductPrice,
)
from tapir.wirgarten.service.products import (
    delete_product_type_capacity,
    create_product,
    delete_product,
    delete_growing_period_with_capacities,
    copy_growing_period,
    create_growing_period,
    get_active_and_future_subscriptions,
)
from tapir.wirgarten.utils import get_today, legal_status_is_cooperative
from tapir.wirgarten.views.modal import get_form_modal

PAGE_ROOT = "wirgarten:product"
KW_CAPACITY_ID = "capacityId"
KW_PERIOD_ID = "periodId"
KW_PROD_ID = "prodId"


class ProductCfgView(PermissionRequiredMixin, generic.TemplateView):
    template_name = "wirgarten/product/period_product_cfg_view.html"
    permission_required = Permission.Products.VIEW

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.cache = {}

    def get_growing_period_status(self, period: GrowingPeriod) -> str:
        today = get_today(cache=self.cache)
        if period.end_date < today:
            return "old"
        if period.start_date <= today:
            return "active"
        return "upcoming"

    @classmethod
    def build_product_object_for_context(cls, product, product_prices):
        return {
            "id": product.id,
            "name": product.name,
            "type_id": product.type.id,
            "prices": product_prices,
            "deleted": product.deleted,
            "base": product.base,
            "min_coop_shares": product.min_coop_shares,
        }

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # growing periods
        context["growing_periods"] = [
            {
                "id": growing_period.id,
                "status": self.get_growing_period_status(growing_period),
                "start_date": growing_period.start_date,
                "end_date": growing_period.end_date,
            }
            for growing_period in GrowingPeriod.objects.all().order_by("-start_date")
        ]

        product_prices_by_product_id = itertools.groupby(
            ProductPrice.objects.all().order_by("product__id", "-valid_from"),
            lambda product_price: product_price.product.id,
        )
        product_prices_by_product_id = {
            product_id: list(product_prices)[:2]
            for product_id, product_prices in product_prices_by_product_id
        }

        products_ids_with_active_subscriptions = (
            get_active_and_future_subscriptions(cache=self.cache)
            .values_list("product_id", flat=True)
            .distinct()
        )
        # all products
        products = [
            self.build_product_object_for_context(
                product, product_prices_by_product_id.get(product.id, [])
            )
            for product in Product.objects.filter(
                Q(deleted=False) | Q(id__in=products_ids_with_active_subscriptions)
            ).order_by("type")
        ]
        context["products"] = sorted(
            products, key=lambda product: product["prices"][0].price
        )

        # growing_periods->product_types
        context["capacities"] = list(
            ProductCapacity.objects.all().order_by("period", "product_type__name")
        )

        context["pe_c_map"] = json.dumps(
            {
                k: [capacity.id for capacity in v]
                for k, v in itertools.groupby(
                    context["capacities"], lambda capacity: capacity.period.id
                )
            }
        )
        c_p_map = {
            capacity.id: [
                product["id"]
                for product in context["products"]
                if product["type_id"] == capacity.product_type.id
                and any(
                    price.valid_from < capacity.period.end_date
                    for price in product["prices"]
                )
            ]
            for capacity in context["capacities"]
        }
        context["c_p_map"] = json.dumps(c_p_map)

        today = get_today(cache=self.cache)
        context["tax_rates"] = {
            product_type.id: {
                "rate": current_rate.tax_rate,
                "valid_from": current_rate.valid_from,
            }
            for product_type in ProductType.objects.all()
            if (
                current_rate := TaxRate.objects.filter(
                    product_type=product_type, valid_from__lte=today
                )
                .order_by("-valid_from")
                .first()
            )
            is not None
        }
        context["product_tax_categories"] = {
            product_type.id: product_type.tax_category
            for product_type in ProductType.objects.all()
        }

        context["buttons"] = json.dumps(
            {
                "period": {
                    g["id"]: {"delete": g["status"] == "upcoming"}
                    for g in context["growing_periods"]
                },
                "capacity": {
                    c.id: {"delete": len(c_p_map[c.id]) == 0}
                    for c in context["capacities"]
                },
            }
        )

        context["delivery_cycle_names"] = DeliveryCycleDict

        context["show_cooperative_content"] = legal_status_is_cooperative(
            cache=self.cache
        )

        context["cache"] = self.cache

        return context


@require_http_methods(["GET"])
@permission_required(Permission.Products.MANAGE)
@csrf_protect
def delete_product_type(request, **kwargs):
    delete_product_type_capacity(kwargs[KW_CAPACITY_ID])

    return HttpResponseRedirect(
        reverse_lazy(PAGE_ROOT) + "?" + request.environ["QUERY_STRING"]
    )


@require_http_methods(["GET", "POST"])
@permission_required(Permission.Products.MANAGE)
@csrf_protect
def get_product_add_form(request, **kwargs):
    def redirect_url(data):
        new_query_string = (
            re.sub(KW_PROD_ID + r"=([\d\w]*)&?", "", request.environ["QUERY_STRING"])
            + f"&{KW_PROD_ID}={data.id}"
        )
        return f"{reverse_lazy(PAGE_ROOT)}?{new_query_string}"

    return get_form_modal(
        request=request,
        form_class=ProductForm,
        handler=lambda form: create_product(
            name=form.cleaned_data["name"],
            price=form.cleaned_data["price"],
            capacity_id=kwargs[KW_CAPACITY_ID],
            base=form.cleaned_data["base"],
            size=form.cleaned_data["size"],
        ),
        redirect_url_resolver=redirect_url,
        **kwargs,
    )


@require_http_methods(["GET"])
@permission_required(Permission.Products.MANAGE)
@csrf_protect
def delete_product_handler(request, **kwargs):
    delete_product(kwargs[KW_PROD_ID])

    return HttpResponseRedirect(
        reverse_lazy(PAGE_ROOT) + "?" + request.environ["QUERY_STRING"]
    )


@require_http_methods(["GET", "POST"])
@permission_required(Permission.Coop.MANAGE)
@csrf_protect
def get_period_add_form(request, **kwargs):
    return get_form_modal(
        request=request,
        form_class=GrowingPeriodForm,
        handler=lambda form: create_growing_period(
            start_date=form.cleaned_data["start_date"],
            end_date=form.cleaned_data["end_date"],
            max_jokers_per_member=form.cleaned_data.get("max_jokers_per_member", 0),
            joker_restrictions="disabled",
        ),
        redirect_url_resolver=lambda data: f"{reverse_lazy(PAGE_ROOT)}?{KW_PERIOD_ID}={data.id}",
        **kwargs,
    )


@require_http_methods(["GET", "POST"])
@permission_required(Permission.Coop.MANAGE)
@csrf_protect
def get_period_copy_form(request, **kwargs):
    return get_form_modal(
        request=request,
        form_class=GrowingPeriodForm,
        handler=lambda form: copy_growing_period(
            growing_period_id=form.cleaned_data["id"],
            start_date=form.cleaned_data["start_date"],
            end_date=form.cleaned_data["end_date"],
        ),
        redirect_url_resolver=lambda data: f"{reverse_lazy(PAGE_ROOT)}?{KW_PERIOD_ID}={data.id}",
        **kwargs,
    )


@require_http_methods(["GET"])
@permission_required(Permission.Coop.MANAGE)
@csrf_protect
def delete_period(request, **kwargs):
    delete_growing_period_with_capacities(kwargs[KW_PERIOD_ID])
    return HttpResponseRedirect(reverse_lazy(PAGE_ROOT))
