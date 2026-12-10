from tapir.associations.models import AssociationMembership
from tapir.associations.services.association_membership_price_type_getter import (
    AssociationMembershipTypePriceGetter,
)
from tapir.core.services.organisation_entry_date_annotator import (
    OrganisationEntryDateAnnotator,
)
from tapir.solidarity_contribution.models import SolidarityContribution
from tapir.wirgarten.models import CoopShareTransaction, Member
from tapir.wirgarten.utils import format_currency, format_date, get_today


class TokenBuilderCoopEntry:
    NO_NEW_COOP_SHARES = "Du hast keine neuen Genossenschaftsanteile gezeichnet"

    @classmethod
    def build_mail_tokens_for_coop_entry(
        cls,
        member: Member,
        coop_share_transaction: CoopShareTransaction | None,
        association_membership: AssociationMembership | None,
        cache: dict,
    ):
        tokens = {
            "number_of_coop_shares": cls.NO_NEW_COOP_SHARES,
            "price_of_a_coop_share": cls.NO_NEW_COOP_SHARES,
            "total_cost": cls.NO_NEW_COOP_SHARES,
            "coop_shares_payment_method": cls.NO_NEW_COOP_SHARES,
            "membership_start_date": cls.build_membership_start_date(
                member=member, cache=cache
            ),
            "membership_monthly_price": format_currency(0),
        }
        if coop_share_transaction is not None:
            tokens |= {
                "number_of_coop_shares": coop_share_transaction.quantity,
                "price_of_a_coop_share": format_currency(
                    coop_share_transaction.share_price
                ),
                "total_cost": format_currency(coop_share_transaction.total_price),
                "coop_shares_payment_method": cls.build_payment_method(
                    coop_share_transaction
                ),
            }

        if association_membership is not None:
            tokens |= {
                "membership_monthly_price": format_currency(
                    AssociationMembershipTypePriceGetter.get_price(
                        membership_type=association_membership.type,
                        reference_date=association_membership.start_date,
                        cache=cache,
                    )
                ),
            }

        return tokens

    @staticmethod
    def build_membership_start_date(member: Member, cache: dict) -> str:
        entry_date = (
            OrganisationEntryDateAnnotator.annotate_with_organisation_entry_date(
                queryset=Member.objects.filter(id=member.id), cache=cache
            )
            .values_list(
                OrganisationEntryDateAnnotator.ANNOTATION_ORGANISATION_ENTRY_DATE,
                flat=True,
            )
            .get()
        )
        if entry_date is None:
            return "Kein Datum"
        if entry_date < get_today(cache=cache):
            return f"Du bist bereits seit dem {format_date(entry_date)} Mitglied"
        return format_date(entry_date)

    @classmethod
    def build_mail_tokens_for_solidarity_contribution(
        cls, solidarity_contribution: SolidarityContribution | None
    ):
        if solidarity_contribution is None:
            return {
                "solidarity_contribution_amount": format_currency(0),
                "solidarity_contribution_start_date": "Kein Datum",
            }

        return {
            "solidarity_contribution_amount": format_currency(
                solidarity_contribution.amount
            ),
            "solidarity_contribution_start_date": format_date(
                solidarity_contribution.start_date
            ),
        }

    @staticmethod
    def build_payment_method(coop_share_transaction: CoopShareTransaction):
        instalments = list(
            coop_share_transaction.payments.filter(instalment_number__isnull=False)
        )
        if len(instalments) == 0:
            return "einmalig"
        return f"in {len(instalments)} monatlichen Raten à {format_currency(instalments[0].amount)} €"
