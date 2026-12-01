# SEPA XML export

The monthly payment export produces a pain.008.001.08 direct debit file, built in
`tapir/payments/services/pain_008_xml_string_generator.py`. Banks reject a whole file over a single
invalid character or field, so the generator follows the EPC rules strictly.

## Schema

`tapir/payments/services/` contains three schema files:

- `pain.008.001.08.xsd`: the generic ISO 20022 schema.
- `pain.008.001.12.xsd`: a newer ISO version, unused.
- `pain.008.001.08_GBIC_5.xsd`: the Technical Validation Subset of the Deutsche Kreditwirtschaft (DK),
  from [ebics.de](https://www.ebics.de/de/datenformate/ergaenzende-dokumente)
  (`DK-TVS_SEPA_GBIC_5zzglISO_Originale.zip`).

The generator validates against the DK schema. It is a restriction of the ISO schema implementing the
EPC rules: names max 70 characters, amount at least 0.01, EUR only, patterns for identifiers, IBAN, BIC
and creditor identifier. Nothing in it is German-only, so it fits Austrian instances too.

The schema does **not** check:

- characters in free text (`Nm`, `Ustrd`),
- the slash rules of identifiers (no leading or trailing `/`, no `//`).

The generator handles both itself, see below.

## Free text vs identifiers

Free text (`InitgPty/Nm`, `Cdtr/Nm`, `Dbtr/Nm`, `Ustrd`) goes through `sanitize_text`: German umlauts
are transcribed, other characters transliterated with `unidecode`, everything outside the EPC character
set (`a-z A-Z 0-9 / - ? : ( ) . , ' +` and space) replaced by a space, whitespace collapsed. Names are
then truncated to 70 characters (`sanitize_name`).

The DK allows a few more characters (umlauts, `ß`, `&`, `*`, `$`, `%`) that Tapir doesn't allow.

Identifiers are never altered: the mandate reference must match the signed mandate. IBANs and the BIC
are only normalized (`AccountIdentifierNormalizer`: spaces and hyphens removed, upper case). Member
IBANs are also normalized when saved.

## Purpose text length

`Ustrd` is limited to 140 characters. `IntendedUsePatternExpander` makes every expanded purpose text
fit, measured after `sanitize_text`:

1. Contract payments: if the text is too long, contracts are dropped from the end of `{vertragsliste}`
   and replaced by `u.a.`, until the text fits.
2. If it is still too long (the fixed template text alone exceeds 140 characters), the sanitized text
   is truncated to 140. The expander reports this, and the Verwendungszweck editor shows a warning.

The export never fails over length.

## Errors

- **Per-payment errors** (`Pain008XmlSinglePaymentException`, raised by `validate_single_payment`):
  missing or invalid IBAN, missing account owner, no SEPA consent, amount below 0.01, invalid mandate
  reference. The payment is left out of the file, the error is reported, the rest is exported.
- **Global errors** (`Pain008XmlGlobalException`): missing or invalid organisation config (IBAN, creditor
  identifier) and any schema violation. The whole file fails. A schema violation for a single payment
  should be caught by `validate_single_payment` first; if one isn't, add a check there.

## Sources

- EPC SEPA Direct Debit Customer-to-PSP Implementation Guidelines, 2025: section 1.4 (character set),
  section 1.5.3 (mandate reference), field tables (name max 70, `Ustrd` max 140). Read from the B2B
  version (EPC131-08); the Core version (EPC130-08) has the same rules.
- DK, Anlage 3 des DFÜ-Abkommens (Spezifikation der Datenformate), Version 3.9 of 12 March 2025,
  chapter 2 (SEPA direct debits): character set including the German additions, pain.008 field rules.
