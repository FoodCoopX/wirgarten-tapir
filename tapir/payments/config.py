PAYMENT_TYPE_COOP_SHARES = "Genossenschaftsanteile"
PAYMENT_TYPE_ASSOCIATION_DEPOSIT = "payment_type_association_deposit"

# Credits are paid out as a negative Payment of this type. The direction is the negative amount;
# the type keeps the payout separable from the direct debits in the lists and the export.
PAYMENT_TYPE_CREDIT_PAYOUT = "Auszahlung"

ONE_OFF_TRANSACTION_TYPES = (
    PAYMENT_TYPE_COOP_SHARES,
    PAYMENT_TYPE_ASSOCIATION_DEPOSIT,
    PAYMENT_TYPE_CREDIT_PAYOUT,
)

# A MemberCredit's source: who created the credit. The invoice builder and the credit producers
# share these values so a credit is labelled consistently in the credit note.
CREDIT_SOURCE_JOKER = "Joker"
CREDIT_SOURCE_ADMIN = "Admin"
CREDIT_SOURCE_CANCELLATION = "Storno"
PAYMENT_TRANSACTION_TYPE_CREDIT_PAYOUT = "Auszahlungen"


class IntendedUseTokens:
    SITE_NAME = "betriebsname"
    FIRST_NAME = "vorname"
    LAST_NAME = "nachname"
    MEMBER_NUMBER_SHORT = "mitgliedsnummer_kurz"
    MEMBER_NUMBER_LONG = "mitgliedsnummer_lang"
    MEMBER_NUMBER_WITHOUT_PREFIX = "mitgliedsnummer_ohne_prefix"
    CREDIT_PAYOUT_MONTH = "monat"
    CREDIT_PAYOUT_YEAR = "jahr"
    CREDIT_PAYOUT_DESCRIPTION = "gutschrift"
    NUMBER_OF_COOP_SHARES = "anzahl_geno_anteile"
    COOP_ENTRY_DATE = "beitrittsdatum"
    COOP_SHARE_VALID_AT = "geno_anteilte_gueltigkeitsdatum"
    PRICE_SINGLE_SHARE = "preis_einzelne_geno_anteil"
    MANDATE_REFERENCE = "mandatsreferenz"
    INSTALMENT_NUMBER = "ratennummer"
    NUMBER_OF_INSTALMENTS = "anzahl_raten"
    MONTHLY_PRICE_CONTRACTS_WITHOUT_SOLI = "monatsbeitrag_ohne_soli"
    MONTHLY_PRICE_CONTRACTS_WITH_SOLI = "monatsbeitrag_mit_soli"
    MONTHLY_PRICE_JUST_SOLI = "monatsbeitrag_nur_soli"
    TOTAL_PRICE_CONTRACTS_WITHOUT_SOLI = "gesamtbeitrag_ohne_soli"
    TOTAL_PRICE_CONTRACTS_WITH_SOLI = "gesamtbeitrag_mit_soli"
    TOTAL_PRICE_JUST_SOLI = "gesamtbeitrag_nur_soli"
    CONTRACT_LIST = "vertragsliste"
    PAYMENT_RHYTHM = "zahlungsintervall"
    PAYMENT_PERIOD = "zeitraum"
    NUMBER_OF_JOKERS = "anzahl_an_joker"
    VALUES_OF_JOKERS = "wert_der_joker"
    DATES_OF_JOKERS = "daten_der_joker"

    # Sorted so that the tokens are displayed alphabetically in the intended use editor
    COMMON_TOKENS = sorted(
        [
            SITE_NAME,
            FIRST_NAME,
            LAST_NAME,
            MEMBER_NUMBER_SHORT,
            MEMBER_NUMBER_LONG,
            MEMBER_NUMBER_WITHOUT_PREFIX,
        ]
    )

    COOP_SHARE_TOKENS = sorted(
        [
            NUMBER_OF_COOP_SHARES,
            COOP_ENTRY_DATE,
            COOP_SHARE_VALID_AT,
            PRICE_SINGLE_SHARE,
            MANDATE_REFERENCE,
        ]
    )

    COOP_SHARE_INSTALMENT_TOKENS = sorted([INSTALMENT_NUMBER, NUMBER_OF_INSTALMENTS])

    CONTRACT_TOKENS = sorted(
        [
            MONTHLY_PRICE_CONTRACTS_WITHOUT_SOLI,
            MONTHLY_PRICE_CONTRACTS_WITH_SOLI,
            MONTHLY_PRICE_JUST_SOLI,
            TOTAL_PRICE_CONTRACTS_WITHOUT_SOLI,
            TOTAL_PRICE_CONTRACTS_WITH_SOLI,
            TOTAL_PRICE_JUST_SOLI,
            CONTRACT_LIST,
            PAYMENT_RHYTHM,
            PAYMENT_PERIOD,
        ]
    )

    JOKER_TOKENS = sorted([NUMBER_OF_JOKERS, VALUES_OF_JOKERS, DATES_OF_JOKERS])

    CREDIT_PAYOUT_TOKENS = sorted(
        [CREDIT_PAYOUT_MONTH, CREDIT_PAYOUT_YEAR, CREDIT_PAYOUT_DESCRIPTION]
    )
