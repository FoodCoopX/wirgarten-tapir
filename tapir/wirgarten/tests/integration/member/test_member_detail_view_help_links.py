from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest
from tapir.wirgarten.views.member.details.member_details import MemberDetailView


class TestMemberDetailViewHelpLinks(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_addHelpLinksContext_bothLinksConfigured_setsBothLinks(self):
        self._set_parameter(
            ParameterKeys.SITE_GENERAL_FAQ_LINK, "https://solawi.example/faq"
        )
        self._set_parameter(
            ParameterKeys.SITE_FAQ_LINK, "https://solawi.example/anleitung"
        )

        context = {}
        MemberDetailView.add_help_links_context(context=context, cache={})

        self.assertEqual(
            {
                "general_faq_link": "https://solawi.example/faq",
                "member_area_guide_link": "https://solawi.example/anleitung",
            },
            context,
        )

    def test_addHelpLinksContext_noLinkConfigured_setsEmptyLinks(self):
        self._set_parameter(ParameterKeys.SITE_GENERAL_FAQ_LINK, "")
        self._set_parameter(ParameterKeys.SITE_FAQ_LINK, "")

        context = {}
        MemberDetailView.add_help_links_context(context=context, cache={})

        self.assertEqual(
            {"general_faq_link": "", "member_area_guide_link": ""}, context
        )
