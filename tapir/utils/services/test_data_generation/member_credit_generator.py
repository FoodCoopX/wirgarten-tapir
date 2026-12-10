import datetime
import random

from tapir.payments.models import MemberCredit
from tapir.payments.services.credit_payout_service import CreditPayoutService
from tapir.wirgarten.models import Member
from tapir.wirgarten.utils import get_today


class MemberCreditGenerator:
    @classmethod
    def generate_member_credits(cls):
        random.seed("wirgarten")
        members = list(
            Member.objects.filter(
                email__endswith="@example.com", subscription__isnull=False
            ).distinct()
        )
        if not members:
            print("No members found, skipping credit generation")
            return

        credits_to_create: list[tuple[MemberCredit, bool]] = []
        today = get_today({})

        for member in members:
            if random.random() < 0.1:
                num_credits = random.randint(1, 3)
                for _ in range(num_credits):
                    due_date = today + datetime.timedelta(days=random.randint(1, 90))
                    amount = random.choice([25, 50, 75, 100, 150])
                    purpose = random.choice(
                        [
                            "Guthaben aus Überzahlung",
                            "Rückerstattung",
                            "Gutschrift für Wartezeit",
                            "Bonus",
                        ]
                    )
                    comment = f"Test-Gutschrift {random.randint(1000, 9999)}"
                    settle = random.random() < 0.25
                    credits_to_create.append(
                        (
                            MemberCredit(
                                due_date=due_date,
                                member=member,
                                amount=amount,
                                purpose=purpose,
                                comment=comment,
                                settled_on=None,
                            ),
                            settle,
                        )
                    )

        MemberCredit.objects.bulk_create([credit for credit, _ in credits_to_create])
        for credit, settle in credits_to_create:
            if settle:
                CreditPayoutService.create_payout(credit=credit, cache={})
