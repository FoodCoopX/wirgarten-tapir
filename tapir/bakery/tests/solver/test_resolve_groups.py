from dataclasses import replace

from django.test import SimpleTestCase

from tapir.bakery.solver.dataclasses import BreadInfo
from tapir.bakery.solver.groups import resolve_groups


class TestResolveGroups(SimpleTestCase):
    @staticmethod
    def _bread(name, **values):
        return replace(
            BreadInfo(
                bread_id=name,
                name=name,
                pieces_per_stove_layer=[12],
                can_span_sessions=True,
                min_pieces=None,
                max_pieces=None,
                min_remaining_pieces=0,
                group_id="Teig",
                group_name="Teig",
            ),
            **values,
        )

    def test_resolveGroups_fixedAmountWithAPartnerInTheOven_sharesItsLayers(self):
        resolved = resolve_groups([self._bread("A", fixed_pieces=5), self._bread("B")])

        self.assertIsNone(resolved[0].fixed_pieces)
        self.assertEqual((resolved[0].min_pieces, resolved[0].max_pieces), (5, 5))

    def test_resolveGroups_onlyPartnerSetToZero_keepsTheFixedAmountOutsideTheOven(self):
        for partner in (
            self._bread("B", fixed_pieces=0),
            self._bread("B", max_pieces=0),
        ):
            with self.subTest(partner=partner):
                resolved = resolve_groups([self._bread("A", fixed_pieces=5), partner])

                self.assertEqual(resolved[0].fixed_pieces, 5)

    def test_resolveGroups_aloneWithAMaximumBelowItsOwnMinimum_followsTheMaximum(self):
        (bread,) = resolve_groups(
            [self._bread("A", group_min_pieces=24, max_pieces=12)]
        )

        self.assertEqual((bread.min_pieces, bread.max_pieces), (12, 12))
