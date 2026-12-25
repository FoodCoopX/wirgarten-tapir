PREFIX = "wirgarten"


class ParameterKeys:
    ASSOCIATION_DEPOSIT_ENABLED = "wirgarten.associations.deposit.enabled"
    ASSOCIATION_DEPOSIT_ALLOW_INDIVIDUAL_AGREEMENT = (
        "wirgarten.associations.deposit.allow_individual_agreement"
    )
    ASSOCIATION_DEPOSIT_INDIVIDUAL_AGREEMENT_LABEL = (
        "wirgarten.associations.deposit.individual_agreement_label"
    )
    ASSOCIATION_DEPOSIT_SUPPORTING_MEMBERS_MUST_DEPOSIT = (
        "wirgarten.associations.deposit.supporting_members_must_deposit"
    )
    ASSOCIATION_DEPOSIT_ALLOW_LARGER_SIGNUP = (
        "wirgarten.associations.deposit.allow_larger_signup"
    )
    ASSOCIATION_DEPOSIT_ALLOW_MEMBER_INCREASE = (
        "wirgarten.associations.deposit.allow_member_increase"
    )
    ASSOCIATION_DEPOSIT_SIGNUP_TEXT = "wirgarten.associations.deposit.signup_text"
    ASSOCIATION_DEPOSIT_NAME = "wirgarten.associations.deposit.name"
    ASSOCIATION_DEPOSIT_MINIMUM = "wirgarten.associations.deposit.minimum"
    ASSOCIATION_DEPOSIT_INCREMENT = "wirgarten.associations.deposit.increment"
    MEMBER_PICKUP_LOCATION_CHANGE_UNTIL = (
        f"{PREFIX}.member.pickup_location_change_until"
    )
    SITE_NAME = f"{PREFIX}.site.name"
    SITE_STREET = f"{PREFIX}.site.street"
    SITE_POSTCODE = f"{PREFIX}.site.postcode"
    SITE_CITY = f"{PREFIX}.site.city"
    SITE_EMAIL = f"{PREFIX}.site.email"
    SITE_ADMIN_EMAIL = f"{PREFIX}.site.admin_email"
    SITE_ADMIN_NAME = f"{PREFIX}.site.admin_name"
    SITE_ADMIN_TELEPHONE = f"{PREFIX}.site.admin_telephone"
    SITE_ADMIN_IMAGE = f"{PREFIX}.site.admin_image"
    SITE_PRIVACY_LINK = f"{PREFIX}.site.privacy_link"
    SITE_FAQ_LINK = f"{PREFIX}.site.faq_link"
    SITE_GENERAL_FAQ_LINK = f"{PREFIX}.site.general_faq_link"
    SITE_WEBSITE_LINK = f"{PREFIX}.site.website_link"
    COOP_MIN_SHARES = f"{PREFIX}.coop.min_shares"
    COOP_SHARE_PRICE = f"{PREFIX}.coop.share_price"
    COOP_STATUTE_LINK = f"{PREFIX}.coop.statute_link"
    COOP_INFO_LINK = f"{PREFIX}.coop.info_link"
    COOP_SHARES_INDEPENDENT_FROM_HARVEST_SHARES = f"{PREFIX}.coop.shares_independent"
    COOP_THRESHOLD_WARNING_ON_MANY_COOP_SHARES_BOUGHT = (
        f"{PREFIX}.coop.threshold_warning_on_many_coop_shares_bought"
    )
    COOP_SHARES_INSTALMENTS_ENABLED = f"{PREFIX}.coop.instalments_enabled"
    COOP_SHARES_INSTALMENT_AMOUNT = f"{PREFIX}.coop.instalment_amount"
    CHICKEN_MAX_SHARES = f"{PREFIX}.chicken.max_shares"
    SUPPLIER_LIST_PRODUCT_TYPES = f"{PREFIX}.supplier_list.product_types"
    SUPPLIER_LIST_SEND_ADMIN_EMAIL = f"{PREFIX}.supplier_list.admin_email_enabled"
    PICKING_SEND_ADMIN_EMAIL = f"{PREFIX}.pick_list.admin_email_enabled"
    PICKING_PRODUCT_TYPES = f"{PREFIX}.pick_list.product_types"
    PICKING_MODE = f"{PREFIX}.picking.picking_mode"
    PICKING_BASKET_SIZES = f"{PREFIX}.picking.basket_sizes"
    PAYMENT_DUE_DAY = f"{PREFIX}.payment.due_date"
    PAYMENT_DEFAULT_RHYTHM = f"{PREFIX}.payment.default_rhythm"
    PAYMENT_ALLOWED_RHYTHMS = f"{PREFIX}.payment.allowed_rhythms"
    PAYMENT_START_DATE = f"{PREFIX}.payment.start_date"
    PAYMENT_PARTIAL_MONTH_PROPORTIONAL_START_DATE = (
        f"{PREFIX}.payment.partial_month_proportional_start_date"
    )
    PAYMENT_ORGANISATION_IBAN = f"{PREFIX}.payment.organisation_iban"
    PAYMENT_ORGANISATION_BIC = f"{PREFIX}.payment.organisation_bic"
    PAYMENT_ORGANISATION_BANK_NAME = f"{PREFIX}.payment.organisation_bank_name"
    PAYMENT_CREDITOR_IDENTIFIER = f"{PREFIX}.payment.creditor_identifier"
    PAYMENT_MANDATE_REFERENCE_PATTERN = f"{PREFIX}.payment.mandate_reference.pattern"
    PAYMENT_INTENDED_USE_ENABLE_CUSTOM = f"{PREFIX}.payment.intended_use.enable_custom"
    PAYMENT_INTENDED_USE_COOP_SHARES = f"{PREFIX}.payment.intended_use.coop_shares"
    PAYMENT_INTENDED_USE_COOP_SHARES_INSTALMENT = (
        f"{PREFIX}.payment.intended_use.coop_shares_instalment"
    )
    PAYMENT_INTENDED_USE_MONTHLY_INVOICE = (
        f"{PREFIX}.payment.intended_use.monthly_invoice"
    )
    PAYMENT_INTENDED_USE_MONTHLY_INVOICE_SOLIDARITY_SUPPORTED = (
        f"{PREFIX}.payment.intended_use.monthly_invoice_solidarity_supported"
    )
    PAYMENT_INTENDED_USE_SOLI_CONTRIBUTION_ONLY = (
        f"{PREFIX}.payment.intended_use.soli_contribution_only"
    )
    PAYMENT_INTENDED_USE_MULTIPLE_MONTH_INVOICE = (
        f"{PREFIX}.payment.intended_use.multiple_month_invoice"
    )
    PAYMENT_INTENDED_USE_LAST_INVOICE = f"{PREFIX}.payment.intended_use.last_invoice"
    PAYMENT_INTENDED_USE_JOKER_CREDIT = f"{PREFIX}.payment.intended_use.joker_credit"
    PAYMENT_INTENDED_USE_CREDIT_PAYOUT = f"{PREFIX}.payment.intended_use.credit_payout"
    PAYMENT_SEND_CSV_FILE_PER_MAIL = f"{PREFIX}.payment.send_csv_file_per_mail"
    PAYMENT_SEND_XML_FILE_PER_MAIL = f"{PREFIX}.payment.send_xml_file_per_mail"
    PAYMENT_EXPORT_EXCLUSION_ENABLED = f"{PREFIX}.payment.export_exclusion_enabled"
    INVOICE_ENABLED = f"{PREFIX}.invoice.enabled"
    INVOICE_MAIL_SEND_ENABLED = f"{PREFIX}.invoice.mail.send_enabled"
    INVOICE_MAIL_SEND_DAY = f"{PREFIX}.invoice.mail.send_day"
    INVOICE_MAIL_SEND_TIME = f"{PREFIX}.invoice.mail.send_time"
    INVOICE_RECONCILIATION_ENABLED = f"{PREFIX}.invoice.reconciliation.enabled"
    INVOICE_TAX_REGIME = f"{PREFIX}.invoice.tax_regime"
    INVOICE_SECTION_19_EXEMPTION_REASON = (
        f"{PREFIX}.invoice.section_19.exemption_reason"
    )
    INVOICE_COOP_SHARES_TAX_CATEGORY = f"{PREFIX}.invoice.coop_shares.tax_category"
    INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_CATEGORY = (
        f"{PREFIX}.invoice.solidarity_contribution.without_product.tax_category"
    )
    INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_RATE_PERCENT = (
        f"{PREFIX}.invoice.solidarity_contribution.without_product.tax_rate_percent"
    )
    INVOICE_DELIVERY_CHARGE_TAX_CATEGORY = (
        f"{PREFIX}.invoice.delivery_charge.tax_category"
    )
    INVOICE_DELIVERY_CHARGE_TAX_RATE_PERCENT = (
        f"{PREFIX}.invoice.delivery_charge.tax_rate_percent"
    )
    INVOICE_SOLIDARITY_CONTRIBUTION_TAX_PRODUCT_TYPE = (
        f"{PREFIX}.invoice.solidarity_contribution.tax_product_type"
    )
    INVOICE_TAX_EXEMPTION_REASON = f"{PREFIX}.invoice.tax_exemption.reason"
    INVOICE_TAX_EXEMPTION_REASON_CODE = f"{PREFIX}.invoice.tax_exemption.reason_code"
    INVOICE_NUMBER_PATTERN = f"{PREFIX}.invoice.number.pattern"
    INVOICE_NUMBER_ZERO_PAD_LENGTH = f"{PREFIX}.invoice.number.zero_pad_length"
    INVOICE_NUMBER_START_VALUE = f"{PREFIX}.invoice.number.start_value"
    INVOICE_NUMBER_RESET_YEARLY = f"{PREFIX}.invoice.number.reset_yearly"
    INVOICE_CREDIT_NOTE_NUMBER_PATTERN = f"{PREFIX}.invoice.credit_note.number.pattern"
    INVOICE_PAYMENT_TERM_DAYS = f"{PREFIX}.invoice.payment_term_days"
    INVOICE_PDF_TITLE = f"{PREFIX}.invoice.pdf.title"
    INVOICE_PDF_INTRO_TEXT = f"{PREFIX}.invoice.pdf.intro_text"
    INVOICE_PDF_FOOTER_TEXT = f"{PREFIX}.invoice.pdf.footer_text"
    INVOICE_PDF_LEGAL_FOOTER_TEXT = f"{PREFIX}.invoice.pdf.legal_footer_text"
    INVOICE_PDF_PAYMENT_TERMS_TEXT = f"{PREFIX}.invoice.pdf.payment_terms_text"
    INVOICE_PDF_CREDIT_TITLE = f"{PREFIX}.invoice.pdf.credit_title"
    INVOICE_PDF_CREDIT_INTRO_TEXT = f"{PREFIX}.invoice.pdf.credit_intro_text"
    INVOICE_PDF_CREDIT_PAYMENT_TERMS_TEXT = (
        f"{PREFIX}.invoice.pdf.credit_payment_terms_text"
    )
    INVOICE_VAT_ID = f"{PREFIX}.invoice.vat_id"
    INVOICE_TAX_NUMBER = f"{PREFIX}.invoice.tax_number"
    INVOICE_PDF_KIND = f"{PREFIX}.invoice.pdf.kind"
    INVOICE_VALIDATE_RENDERED_PDF = f"{PREFIX}.invoice.pdf.validate_rendered_pdf"
    INVOICE_BUYER_REFERENCE_ENABLED = f"{PREFIX}.invoice.buyer_reference.enabled"
    INVOICE_BUYER_REFERENCE = f"{PREFIX}.invoice.buyer_reference"
    MEMBERS_CAN_SEE_OWN_PAYMENTS = (
        f"{PREFIX}.member.dashboard.members_can_see_own_payments"
    )
    MEMBERS_CAN_UPDATE_THEIR_CONTRACTS = (
        f"{PREFIX}.member.dashboard.members_can_update_their_contracts"
    )
    MEMBERS_CAN_CHANGE_PICKUP_LOCATION = (
        f"{PREFIX}.member.dashboard.members_can_change_pickup_location"
    )
    MEMBER_DASHBOARD_PICKUP_LOCATION_LABEL = (
        f"{PREFIX}.member.dashboard.pickup_location_label"
    )
    MEMBER_DELIVERY_ADDRESS_CHANGE_WARNING_TEXT = (
        f"{PREFIX}.member.dashboard.delivery_address_change_warning_text"
    )
    MEMBER_DASHBOARD_LINK_CARD_ENABLED = f"{PREFIX}.member.dashboard.link_card.enabled"
    MEMBER_DASHBOARD_LINK_CARD_TITLE = f"{PREFIX}.member.dashboard.link_card.title"
    MEMBER_DASHBOARD_LINK_CARD_TEXT = f"{PREFIX}.member.dashboard.link_card.text"
    MEMBER_DASHBOARD_LINK_CARD_BUTTON_TEXT = (
        f"{PREFIX}.member.dashboard.link_card.button_text"
    )
    MEMBER_DASHBOARD_LINK_CARD_URL = f"{PREFIX}.member.dashboard.link_card.url"
    MEMBER_DASHBOARD_LINK_CARD_HELP_TEXT = (
        f"{PREFIX}.member.dashboard.link_card.help_text"
    )
    DELIVERY_DAY = f"{PREFIX}.delivery.weekday"
    DELIVERY_CHARGE_PER_PICKUP_LOCATION_ENABLED = (
        f"{PREFIX}.delivery.charge_per_pickup_location.enabled"
    )
    MEMBER_RENEWAL_ALERT_UNKOWN_HEADER = (
        f"{PREFIX}.member.dashboard.renewal_alert.unkown.header"
    )
    MEMBER_RENEWAL_ALERT_UNKOWN_CONTENT = (
        f"{PREFIX}.member.dashboard.renewal_alert.unkown.content"
    )
    MEMBER_RENEWAL_ALERT_CANCELLED_HEADER = (
        f"{PREFIX}.member.dashboard.renewal_alert.cancelled.header"
    )
    MEMBER_RENEWAL_ALERT_CANCELLED_CONTENT = (
        f"{PREFIX}.member.dashboard.renewal_alert.cancelled.content"
    )
    MEMBER_RENEWAL_ALERT_RENEWED_HEADER = (
        f"{PREFIX}.member.dashboard.renewal_alert.renewed.header"
    )
    MEMBER_RENEWAL_ALERT_RENEWED_CONTENT = (
        f"{PREFIX}.member.dashboard.renewal_alert.renewed.content"
    )
    MEMBER_RENEWAL_ALERT_WAITLIST_HEADER = (
        f"{PREFIX}.member.dashboard.renewal_alert.waitlist.header"
    )
    MEMBER_RENEWAL_ALERT_WAITLIST_CONTENT = (
        f"{PREFIX}.member.dashboard.renewal_alert.waitlist.content"
    )
    MEMBER_CANCELLATION_REASON_CHOICES = f"{PREFIX}.member.cancellation_reason.choices"
    JOKERS_ENABLED = f"{PREFIX}.jokers.enabled"
    JOKERS_TERM = f"{PREFIX}.jokers.term"
    JOKERS_CREATE_MEMBER_CREDITS = f"{PREFIX}.jokers.create_member_credits"
    JOKERS_SOLIDARITY_CONTRIBUTION_PRODUCT_TYPE = (
        f"{PREFIX}.jokers.solidarity_contribution_product_type"
    )
    JOKERS_CREDIT_CALCULATION_MODE = f"{PREFIX}.jokers.credit_calculation_mode"
    DELIVERY_DONATION_MODE = f"{PREFIX}.delivery_donation.mode"
    DELIVERY_DONATION_FORWARD_TO_PICKUP_LOCATION = (
        f"{PREFIX}.delivery_donation.forward_to_pickup_location"
    )
    EXPLANATION_TEXT_FOR_JOKERS_AND_DONATIONS = f"{PREFIX}.jokers.explanation_text"
    SUBSCRIPTION_AUTOMATIC_RENEWAL = f"{PREFIX}.subscriptions.automatic_renewal"
    SUBSCRIPTION_DEFAULT_NOTICE_PERIOD = f"{PREFIX}.subscriptions.default_notice_period"
    SUBSCRIPTION_DEFAULT_NOTICE_PERIOD_UNIT = (
        f"{PREFIX}.subscriptions.default_notice_period_unit"
    )
    SUBSCRIPTION_WAITING_LIST_CATEGORIES = (
        f"{PREFIX}.subscriptions.waiting_list_categories"
    )
    SUBSCRIPTION_BUFFER_TIME_BEFORE_START = (
        f"{PREFIX}.subscriptions.buffer_time_before_start"
    )
    SUBSCRIPTION_FOUR_WEEK_CYCLE_START_POINT = (
        f"{PREFIX}.subscriptions.four_week_cycle_start_point"
    )
    ENABLE_GROWING_PERIOD_CHOICE_DAYS_BEFORE = (
        f"{PREFIX}.subscriptions.days_before_growing_period_choice"
    )

    BIDDING_ROUND_ENABLED = f"{PREFIX}.bidding_round.enabled"
    BIDDING_ROUND_URL_ENABLED = f"{PREFIX}.bidding_round.url_enabled"
    BIDDING_ROUND_STATUS_ENABLED = f"{PREFIX}.bidding_round.status_enabled"
    BIDDING_ROUND_STATUS_PUBLIC_ENABLED = (
        f"{PREFIX}.bidding_round.status_public_enabled"
    )
    BIDDING_ROUND_SEPA_ENABLED = f"{PREFIX}.bidding_round.sepa_enabled"
    BIDDING_ROUND_FEEDBACK_ENABLED = f"{PREFIX}.bidding_round.feedback_enabled"
    BIDDING_ROUND_BID_PRODUCT_INTRO_ENABLED = (
        f"{PREFIX}.bidding_round.bid.product_intro_enabled"
    )
    BIDDING_ROUND_PUBLIC_INTRO_TITLE = f"{PREFIX}.bidding_round.public.intro_title"
    BIDDING_ROUND_PUBLIC_INTRO_TEXT = f"{PREFIX}.bidding_round.public.intro_text"
    BIDDING_ROUND_PUBLIC_ENDED_TEXT = f"{PREFIX}.bidding_round.public.ended_text"
    BIDDING_ROUND_PUBLIC_LOGIN_TITLE = f"{PREFIX}.bidding_round.public.login_title"
    BIDDING_ROUND_PUBLIC_LOGIN_TEXT = f"{PREFIX}.bidding_round.public.login_text"
    BIDDING_ROUND_PUBLIC_STATUS_TITLE = f"{PREFIX}.bidding_round.public.status_title"
    BIDDING_ROUND_PUBLIC_SUMMARY_TITLE = f"{PREFIX}.bidding_round.public.summary_title"
    BIDDING_ROUND_PUBLIC_PRIVACY_TITLE = f"{PREFIX}.bidding_round.public.privacy_title"
    BIDDING_ROUND_PUBLIC_PICKUP_LOCATION_TITLE = (
        f"{PREFIX}.bidding_round.public.pickup_location_title"
    )
    BIDDING_ROUND_PUBLIC_PICKUP_LOCATION_HINT = (
        f"{PREFIX}.bidding_round.public.pickup_location_hint"
    )
    BIDDING_ROUND_PUBLIC_PRICE_NOTE = f"{PREFIX}.bidding_round.public.price_note"
    BIDDING_ROUND_PUBLIC_FINAL_SUBMIT_LABEL = (
        f"{PREFIX}.bidding_round.public.final_submit_label"
    )
    BIDDING_ROUND_PUBLIC_EDIT_BID_LABEL = (
        f"{PREFIX}.bidding_round.public.edit_bid_label"
    )
    BIDDING_ROUND_PUBLIC_DELIVERY_CHARGE_LABEL = (
        f"{PREFIX}.bidding_round.public.delivery_charge_label"
    )
    BIDDING_ROUND_PUBLIC_MEMBERSHIP_LABEL = (
        f"{PREFIX}.bidding_round.public.membership_label"
    )
    BIDDING_ROUND_BID_AMOUNT_LABEL = f"{PREFIX}.bidding_round.bid.amount_label"
    BIDDING_ROUND_BID_REFERENCE_VALUE_LABEL = (
        f"{PREFIX}.bidding_round.bid.reference_value_label"
    )
    BIDDING_ROUND_BID_REFERENCE_VALUE_HINT = (
        f"{PREFIX}.bidding_round.bid.reference_value_hint"
    )
    BIDDING_ROUND_BID_MIN_AMOUNT_HINT = f"{PREFIX}.bidding_round.bid.min_amount_hint"
    BIDDING_ROUND_BID_MIN_AMOUNT_ERROR = f"{PREFIX}.bidding_round.bid.min_amount_error"
    BIDDING_ROUND_BID_RANGE_EXPLANATION = (
        f"{PREFIX}.bidding_round.bid.bid_range_explanation"
    )
    BIDDING_ROUND_BID_LEVEL_1_LABEL = f"{PREFIX}.bidding_round.bid.level_1_label"
    BIDDING_ROUND_BID_LEVEL_2_LABEL = f"{PREFIX}.bidding_round.bid.level_2_label"
    BIDDING_ROUND_BID_LEVEL_3_LABEL = f"{PREFIX}.bidding_round.bid.level_3_label"
    BIDDING_ROUND_BID_GREEN_LABEL = f"{PREFIX}.bidding_round.bid.green_label"
    BIDDING_ROUND_BID_RED_LABEL = f"{PREFIX}.bidding_round.bid.red_label"
    BIDDING_ROUND_BID_LIVE_YEARLY_LABEL = (
        f"{PREFIX}.bidding_round.bid.live_yearly_label"
    )
    BIDDING_ROUND_BID_MONTHLY_HINT = f"{PREFIX}.bidding_round.bid.monthly_hint"
    BIDDING_ROUND_BID_MONTHLY_UNIT = f"{PREFIX}.bidding_round.bid.monthly_unit"
    BIDDING_ROUND_BID_YEARLY_UNIT = f"{PREFIX}.bidding_round.bid.yearly_unit"
    BIDDING_ROUND_BID_CONFIRM_TEXT = f"{PREFIX}.bidding_round.bid.confirm_text"
    BIDDING_ROUND_BID_SUCCESS_TEXT = f"{PREFIX}.bidding_round.bid.success_text"
    BIDDING_ROUND_BID_ERROR_TEXT = f"{PREFIX}.bidding_round.bid.error_text"
    BIDDING_ROUND_BID_SHARES_ENABLED = f"{PREFIX}.bidding_round.bid.shares_enabled"
    BIDDING_ROUND_BID_CAROUSEL_ENABLED = f"{PREFIX}.bidding_round.bid.carousel_enabled"

    TESTS_OVERRIDE_DATE_PRESET = f"{PREFIX}.tests.override_date_preset"
    TESTS_OVERRIDE_DATE = f"{PREFIX}.tests.override_date"

    TRIAL_PERIOD_ENABLED = f"{PREFIX}.trial_period.enabled"
    TRIAL_PERIOD_DURATION = f"{PREFIX}.trial_period.duration"
    TRIAL_PERIOD_CAN_BE_CANCELLED_BEFORE_END = (
        f"{PREFIX}.trial_period.can_be_cancelled_before_end"
    )

    ORGANISATION_LEGAL_STATUS = f"{PREFIX}.organisation.legal_status"
    ORGANISATION_THEME = "organisation.theme"
    ORGANISATION_QUESTIONAIRE_SOURCES = f"{PREFIX}.organisation.questionaire_sources"

    SOLIDARITY_CHOICES = f"{PREFIX}.solidarity.choices"
    SOLIDARITY_DEFAULT = f"{PREFIX}.solidarity.default"
    SOLIDARITY_MINIMUM = f"{PREFIX}.solidarity.minimum"
    # the following two are still named "HARVEST_" for backward compatibility but now belong to the category SOLIDARITY
    HARVEST_NEGATIVE_SOLIPRICE_ENABLED = f"{PREFIX}.harvest.negative_soliprice_enabled"
    HARVEST_MEMBERS_ARE_ALLOWED_TO_CHANGE_SOLIPRICE = (
        f"{PREFIX}.harvest.members_are_allowed_to_change_soliprice"
    )
    BESTELLWIZARD_FORCE_WAITING_LIST = f"{PREFIX}.bestellwizard.force_waiting_list"
    BESTELLWIZARD_SHOW_INTRO = f"{PREFIX}.bestellwizard.show_intro"
    BESTELL_WIZARD_SOLIDARITY_STEP_POSITION = (
        f"{PREFIX}.bestellwizard.solidarity_step_position"
    )
    BESTELLWIZARD_SEPA_MANDAT_CHECKBOX_LABEL = (
        f"{PREFIX}.bestellwizard.sepa_mandat_checkbox_label"
    )
    BESTELLWIZARD_SEPA_MANDAT_CHECKBOX_TEXT = (
        f"{PREFIX}.bestellwizard.sepa_mandat_checkbox_text"
    )
    BESTELLWIZARD_CONTRACT_POLICY_CHECKBOX_LABEL = (
        f"{PREFIX}.bestellwizard.contract_policy_checkbox_label"
    )
    BESTELLWIZARD_CONTRACT_POLICY_CHECKBOX_TEXT = (
        f"{PREFIX}.bestellwizard.contract_policy_checkbox_text"
    )
    BESTELLWIZARD_PRIVACY_POLICY_LABEL = f"{PREFIX}.bestellwizard.privacy_policy_label"
    BESTELLWIZARD_PRIVACY_POLICY_EXPLANATION = (
        f"{PREFIX}.bestellwizard.privacy_policy_explanation"
    )
    BESTELLWIZARD_REVOCATION_RIGHTS_LABEL = (
        f"{PREFIX}.bestellwizard.revocation_rights_label"
    )
    BESTELLWIZARD_REVOCATION_RIGHTS_EXPLANATION = (
        f"{PREFIX}.bestellwizard.revocation_rights_explanation"
    )
    BESTELLWIZARD_BACKGROUND_COLOR = f"{PREFIX}.bestellwizard.background_color"
    BESTELLWIZARD_BACKGROUND_IMAGE = f"{PREFIX}.bestellwizard.background_image"
    BESTELLWIZARD_STEP1A_TITLE = f"{PREFIX}.bestellwizard.step1a.title"
    BESTELLWIZARD_STEP1A_TEXT = f"{PREFIX}.bestellwizard.step1a.text"
    BESTELLWIZARD_STEP1_BACKGROUND_IMAGE = (
        f"{PREFIX}.bestellwizard.step1.background_image"
    )
    BESTELLWIZARD_STEP1B_TITLE = f"{PREFIX}.bestellwizard.step1b.title"
    BESTELLWIZARD_STEP1B_TEXT = f"{PREFIX}.bestellwizard.step1b.text"
    BESTELLWIZARD_STEP2_TITLE = f"{PREFIX}.bestellwizard.step2.title"
    BESTELLWIZARD_STEP2_TEXT = f"{PREFIX}.bestellwizard.step2.text"
    BESTELLWIZARD_STEP2_BACKGROUND_IMAGE = (
        f"{PREFIX}.bestellwizard.step2.background_image"
    )
    BESTELLWIZARD_STEP3_TITLE = f"{PREFIX}.bestellwizard.step3.title"
    BESTELLWIZARD_STEP3_TEXT = f"{PREFIX}.bestellwizard.step3.text"
    BESTELLWIZARD_STEP3_NAME_SUPPORTING_MEMBERSHIP = (
        f"{PREFIX}.bestellwizard.step3.name_supporting_membership"
    )
    BESTELLWIZARD_STEP3_HELP_TEXT_SUPPORTING_MEMBERSHIP = (
        f"{PREFIX}.bestellwizard.step3.help_text_supporting_membership"
    )
    BESTELLWIZARD_STEP3_BACKGROUND_IMAGE = (
        f"{PREFIX}.bestellwizard.step3.background_image"
    )
    BESTELLWIZARD_STEP3B_TITLE = f"{PREFIX}.bestellwizard.step3b.title"
    BESTELLWIZARD_STEP3B_TEXT = f"{PREFIX}.bestellwizard.step3b.text"
    BESTELL_WIZARD_STEP4B_WAITING_LIST_MODAL_HEADER = (
        f"{PREFIX}.bestellwizard.step4b.waiting_list_modal.header"
    )
    BESTELL_WIZARD_STEP4B_WAITING_LIST_MODAL_TEXT = (
        f"{PREFIX}.bestellwizard.step4b.waiting_list_modal.text"
    )
    BESTELLWIZARD_STEP4B_BASE_PRICE_LABEL = (
        f"{PREFIX}.bestellwizard.step4b.base_price_label"
    )
    BESTELLWIZARD_STEP4D_TITLE = f"{PREFIX}.bestellwizard.step4d.title"
    BESTELLWIZARD_STEP4D_TEXT = f"{PREFIX}.bestellwizard.step4d.text"
    BESTELLWIZARD_STEP4D_TEXT_SUPPORTING_MEMBER = (
        f"{PREFIX}.bestellwizard.step4d.text_supporting_member"
    )
    BESTELLWIZARD_STEP4D_BACKGROUND_IMAGE = (
        f"{PREFIX}.bestellwizard.step4d.background_image"
    )
    BESTELLWIZARD_STEP5A_TITLE = f"{PREFIX}.bestellwizard.step5a.title"
    BESTELLWIZARD_STEP5A_TEXT = f"{PREFIX}.bestellwizard.step5a.text"
    BESTELLWIZARD_STEP5B_TITLE = f"{PREFIX}.bestellwizard.step5b.title"
    BESTELLWIZARD_STEP5B_HOME_DELIVERY_TITLE = (
        f"{PREFIX}.bestellwizard.step5b.home_delivery_title"
    )
    BESTELLWIZARD_STEP5_BACKGROUND_IMAGE = (
        f"{PREFIX}.bestellwizard.step5.background_image"
    )
    BESTELLWIZARD_STEP5C_TITLE = f"{PREFIX}.bestellwizard.step5c.title"
    BESTELLWIZARD_STEP5C_TEXT = f"{PREFIX}.bestellwizard.step5c.text"
    BESTELLWIZARD_HOME_DELIVERY_CHOICE_TEXT = (
        f"{PREFIX}.bestellwizard.home_delivery_choice.text"
    )
    BESTELLWIZARD_STEP6A_TITLE = f"{PREFIX}.bestellwizard.step6a.title"
    BESTELLWIZARD_STEP6A_TEXT = f"{PREFIX}.bestellwizard.step6a.text"
    BESTELLWIZARD_STEP6_BACKGROUND_IMAGE = (
        f"{PREFIX}.bestellwizard.step6.background_image"
    )
    BESTELLWIZARD_STEP6B_TITLE = f"{PREFIX}.bestellwizard.step6b.title"
    BESTELLWIZARD_STEP6B_TEXT = f"{PREFIX}.bestellwizard.step6b.text"
    BESTELLWIZARD_STEP6B_CHECKBOX_STATUTE_ASSOCIATIONS = (
        f"{PREFIX}.bestellwizard.step6b.checkbox_statute_associations"
    )
    BESTELLWIZARD_STEP6C_TITLE = f"{PREFIX}.bestellwizard.step6c.title"
    BESTELLWIZARD_STEP6C_TEXT = f"{PREFIX}.bestellwizard.step6c.text"
    BESTELLWIZARD_STEP6C_CHECKBOX_STATUTE = (
        f"{PREFIX}.bestellwizard.step6c.checkbox_statute"
    )
    BESTELLWIZARD_STEP6C_CHECKBOX_COMMITMENT = (
        f"{PREFIX}.bestellwizard.step6c.checkbox_commitment"
    )
    BESTELLWIZARD_STEP8_TITLE = f"{PREFIX}.bestellwizard.step8.title"
    BESTELLWIZARD_STEP8_TEXT = f"{PREFIX}.bestellwizard.step8.text"
    BESTELLWIZARD_STEP8_BACKGROUND_IMAGE = (
        f"{PREFIX}.bestellwizard.step8.background_image"
    )
    BESTELLWIZARD_STEP8B_DELIVERY_AREA_IMAGE = (
        f"{PREFIX}.bestellwizard.step8b.delivery_area_image"
    )
    BESTELLWIZARD_STEP9_TITLE = f"{PREFIX}.bestellwizard.step9.title"
    BESTELLWIZARD_STEP9_BACKGROUND_IMAGE = (
        f"{PREFIX}.bestellwizard.step9.background_image"
    )
    BESTELLWIZARD_STEP9_PAYMENT_RHYTHM_MODAL_TEXT = (
        f"{PREFIX}.bestellwizard.step9.payment_rhythm_modal_text"
    )
    BESTELLWIZARD_STEP10_TITLE = f"{PREFIX}.bestellwizard.step10.title"
    BESTELLWIZARD_STEP10_TITLE_WAITING_LIST = (
        f"{PREFIX}.bestellwizard.step10.title_waiting_list"
    )
    BESTELLWIZARD_STEP10_BACKGROUND_IMAGE = (
        f"{PREFIX}.bestellwizard.step10.background_image"
    )
    BESTELLWIZARD_STEP10_SINGLE_PRODUCT_TYPE_HINT = (
        f"{PREFIX}.bestellwizard.step10.single_product_type_hint"
    )
    BESTELLWIZARD_STEP11_TITLE = f"{PREFIX}.bestellwizard.step11.title"
    BESTELLWIZARD_STEP11_BACKGROUND_IMAGE = (
        f"{PREFIX}.bestellwizard.step11.background_image"
    )
    BESTELLWIZARD_STEP12_TITLE = f"{PREFIX}.bestellwizard.step12.title"
    BESTELLWIZARD_STEP12_BACKGROUND_IMAGE = (
        f"{PREFIX}.bestellwizard.step12.background_image"
    )
    BESTELLWIZARD_STEP13_ENABLED = f"{PREFIX}.bestellwizard.step13.enabled"
    BESTELLWIZARD_STEP13_TITLE = f"{PREFIX}.bestellwizard.step13.title"
    BESTELLWIZARD_STEP13_TEXT = f"{PREFIX}.bestellwizard.step13.text"
    BESTELLWIZARD_STEP13_BACKGROUND_IMAGE = (
        f"{PREFIX}.bestellwizard.step13.background_image"
    )
    BESTELLWIZARD_STEP14_TITLE = f"{PREFIX}.bestellwizard.step14.title"
    BESTELLWIZARD_STEP14_TEXT = f"{PREFIX}.bestellwizard.step14.text"
    BESTELLWIZARD_STEP14_BACKGROUND_IMAGE = (
        f"{PREFIX}.bestellwizard.step14.background_image"
    )
    BESTELLWIZARD_STEP14B_TITLE = f"{PREFIX}.bestellwizard.step14b.title"
    BESTELLWIZARD_STEP14B_TEXT = f"{PREFIX}.bestellwizard.step14b.text"
    BESTELLWIZARD_STEP14_BACK_TO_WEBSITE_BUTTON_TEXT = (
        f"{PREFIX}.bestellwizard.step14.back_to_website_button_text"
    )
    ALLOW_STUDENT_TO_ORDER_WITHOUT_COOP_SHARES = (
        f"{PREFIX}.coop.allow_students_to_order_without_coop_shares"
    )
    LABEL_STUDENT_CHECKBOX = f"{PREFIX}.coop.label_student_checkbox"
    STUDENT_CHECKBOX_EXPLANATION_TEXT = (
        f"{PREFIX}.coop.student_checkbox_explanation_text"
    )
    BESTELLWIZARD_STEP10_FLAG_STUDENT = f"{PREFIX}.bestellwizard.step10.flag_student"
    BESTELLWIZARD_STEP10_TEXT_STUDENT = f"{PREFIX}.bestellwizard.step10.text_student"
    ENABLE_EXTRA_MAIL_ADDRESSES = f"{PREFIX}.emails.enable_extra_mail_addresses"
    EXPLANATION_TEXT_EXTRA_MAIL_ADDRESSES = (
        f"{PREFIX}.emails.explanation_text_extra_mail_addresses"
    )
    EXTRA_MAIL_ADDRESSES_RECEIVE_DIRECT_MAILS_BY_DEFAULT = (
        f"{PREFIX}.emails.extra_mail_addresses_receive_direct_mails_by_default"
    )
    ENABLE_BCC_FOR_MAIL_MODULE = f"{PREFIX}.emails.enable_bcc_for_mail_module"
    BCC_MAIL_MODULE_MASS_MAILS = f"{PREFIX}.emails.bcc_mail_module_mass_mails"
    BCC_MAIL_MODULE_TRANSACTIONAL_MAILS = (
        f"{PREFIX}.emails.bcc_mail_module_transactional_mails"
    )
    BAKERY_BAKING_DAY_BEFORE_DELIVERY_DAY = (
        f"{PREFIX}.bakery.baking_day_before_delivery_day"
    )
    BAKERY_LAST_CHOOSING_DAY_BEFORE_BAKING_DAY = (
        f"{PREFIX}.bakery.last_choosing_day_before_baking_day"
    )
    BAKERY_MEMBERS_CAN_REDUCE_BREAD_SHARES = (
        f"{PREFIX}.bakery.members_can_reduce_bread_shares"
    )
    BAKERY_PICKUP_LOCATIONS_CAN_BE_CHOSEN_PER_SHARE = (
        f"{PREFIX}.bakery.pickup_locations_can_be_chosen_per_share"
    )
    BAKERY_MEMBERS_CAN_CHOOSE_BREAD_SORTS = (
        f"{PREFIX}.bakery.members_can_choose_bread_sorts"
    )
    BAKERY_STOVE_LAYERS = f"{PREFIX}.bakery.stove_layers"
    BAKERY_SOLVER_EXTRAPOLATE_PREFERENCES = (
        f"{PREFIX}.bakery.solver_extrapolate_preferences"
    )
    BAKERY_SOLVER_EXTRAPOLATION_THRESHOLD_PERCENT = (
        f"{PREFIX}.bakery.solver_extrapolation_threshold_percent"
    )
    BAKERY_SOLVER_EVEN_DISTRIBUTION_WEIGHT = (
        f"{PREFIX}.bakery.solver_even_distribution_weight"
    )
    MEMBER_NUMBER_PREFIX = f"{PREFIX}.member.number.prefix"
    MEMBER_NUMBER_ZERO_PAD_LENGTH = f"{PREFIX}.member.number.zero_pad_length"
    MEMBER_NUMBER_START_VALUE = f"{PREFIX}.member.number.start_value"
    MEMBER_NUMBER_ONLY_AFTER_TRIAL = f"{PREFIX}.member.number.only_after_trial"
    MEMBER_PHONE_NUMBER_REQUIRED = f"{PREFIX}.member.phone_number_required"
    ASSOCIATIONS_ALLOW_SUPPORTING_MEMBERSHIP = (
        f"{PREFIX}.associations.allow_supporting_membership"
    )
    ASSOCIATIONS_ENABLE_ASSOCIATION_MEMBERSHIPS = (
        f"{PREFIX}.associations.enable_supporting_membership"
    )
    ASSOCIATIONS_MEMBERSHIP_FEE_WAIVED_WITH_PRODUCTS = (
        f"{PREFIX}.associations.membership_fee_waived_with_products"
    )
