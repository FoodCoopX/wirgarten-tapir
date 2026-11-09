import datetime


def create_mandate_ref(old_state, member_no: int, ref: str | None = None):
    member = old_state.apps.get_model("wirgarten", "Member").objects.create(
        username=f"migration_member_{member_no}",
        email=f"migration_{member_no}@example.com",
        member_no=member_no,
    )
    return old_state.apps.get_model("wirgarten", "MandateReference").objects.create(
        ref=ref or f"TEST/REF/{member_no}",
        member=member,
        start_ts=datetime.datetime(year=2025, month=1, day=1, tzinfo=datetime.UTC),
    )
