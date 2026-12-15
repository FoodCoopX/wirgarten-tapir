from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest
from tapir.wirgarten.views.member.details.member_details import MemberDetailView


class TestMemberDetailViewLinkCard(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_addLinkCardContext_enabledWithUrl_setsCardContent(self):
        self._set_parameter(ParameterKeys.MEMBER_DASHBOARD_LINK_CARD_ENABLED, True)
        self._set_parameter(
            ParameterKeys.MEMBER_DASHBOARD_LINK_CARD_URL, "https://forum.example"
        )
        self._set_parameter(ParameterKeys.MEMBER_DASHBOARD_LINK_CARD_TITLE, "Forum")
        self._set_parameter(
            ParameterKeys.MEMBER_DASHBOARD_LINK_CARD_TEXT, "Infos und Austausch"
        )
        self._set_parameter(
            ParameterKeys.MEMBER_DASHBOARD_LINK_CARD_BUTTON_TEXT, "Zum Forum"
        )
        self._set_parameter(
            ParameterKeys.MEMBER_DASHBOARD_LINK_CARD_HELP_TEXT, "Login wie in Tapir"
        )

        context = {}
        MemberDetailView.add_link_card_context(context=context, cache={})

        self.assertEqual(
            {
                "link_card": {
                    "url": "https://forum.example",
                    "title": "Forum",
                    "text": "Infos und Austausch",
                    "button_text": "Zum Forum",
                    "help_text": "Login wie in Tapir",
                }
            },
            context,
        )

    def test_addLinkCardContext_enabledWithoutUrl_hidesCard(self):
        self._set_parameter(ParameterKeys.MEMBER_DASHBOARD_LINK_CARD_ENABLED, True)
        self._set_parameter(ParameterKeys.MEMBER_DASHBOARD_LINK_CARD_URL, "")

        context = {}
        MemberDetailView.add_link_card_context(context=context, cache={})

        self.assertEqual({"link_card": None}, context)

    def test_addLinkCardContext_disabledWithUrl_hidesCard(self):
        self._set_parameter(ParameterKeys.MEMBER_DASHBOARD_LINK_CARD_ENABLED, False)
        self._set_parameter(
            ParameterKeys.MEMBER_DASHBOARD_LINK_CARD_URL, "https://forum.example"
        )

        context = {}
        MemberDetailView.add_link_card_context(context=context, cache={})

        self.assertEqual({"link_card": None}, context)
