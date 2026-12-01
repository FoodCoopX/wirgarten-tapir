# SEPA XML export: EPC compliance

## Context

Support ticket 278 (Solawi OderSchwalbe): the Sparkasse rejected the December pain.008 file because
`\r` from the config page textareas ended up as `und#13;` in every `Ustrd`. That is fixed
(`sanitize_text` runs on element texts before validation). The underlying gap remains: Tapir validates
against the generic ISO schema, banks check the stricter EPC/DK rules.

Schema files in `tapir/payments/services/`, all kept:

- `pain.008.001.08.xsd`: generic ISO 20022 schema.
- `pain.008.001.08_GBIC_5.xsd`: DK Technical Validation Subset (from
  https://www.ebics.de/de/datenformate/ergaenzende-dokumente, `DK-TVS_SEPA_GBIC_5zzglISO_Originale.zip`).
  A restriction of the ISO schema implementing the EPC rules: names max 70, amount ≥ 0.01, EUR only,
  identifier and creditor ID patterns, code lists. Nothing German-only, so it fits Austrian instances
  too. It does **not** restrict characters in free text (`Nm`, `Ustrd`) and does not encode the slash
  rules.
- `pain.008.001.12.xsd`: newer ISO version, unused.

Rules that apply to every SEPA bank (EPC131-08 IG 2025 §1.4, §1.5.3, 1.7, 2.77, 2.207; DK Anlage 3
v3.9 p. 79–81, 121, 246):

- Character set: `a-z A-Z 0-9 / - ? : ( ) . , ' +` and space. Banks may replace other characters or
  reject the whole file. DK additionally allows umlauts, ß, `&`, `*`, `$`, `%` — German only, so not
  relied upon (Austrian instances).
- Names (`Dbtr/Nm`, `Cdtr/Nm`, `InitgPty/Nm`): max 70 characters.
- `Ustrd`: one occurrence, max 140 characters.
- `InstdAmt`: 0.01 to 999999999.99.
- Identifiers (`MsgId`, `PmtInfId`, `EndToEndId`, `MndtId`): `([A-Za-z0-9]|[+?/\-:().,' ]){1,35}`,
  not starting or ending with `/`, no `//`. Mandate IDs are case-insensitive; spaces are allowed.

## Decisions

1. **Debtor name = account owner.** `Dbtr/Nm` uses `member.account_owner` (already required by
   `validate_single_payment`) instead of `first_name last_name`.
2. **Names over 70 characters** are truncated to 70 after sanitizing.
3. **Invalid mandate references** produce a per-payment error ("Mitglied X: Mandatsreferenz '…'
   enthält ungültige Zeichen"), same handling as missing IBANs. They are never altered at export, to
   keep the link to the signed mandate.
4. **Purpose texts over 140 characters** are shortened by dropping whole contracts from the end of
   `{vertragsliste}` and appending a marker (` u.a.`), never by cutting the end of the text: the fixed
   template text, member number and name stay intact. Only if the text is still too long with the
   contract list reduced to the marker, it is truncated to 140 as a last resort. The export never fails
   over length.

## Part A — this PR

One step = one reviewable commit, each with its tests, test suite green after each. Files are in
`tapir/payments/services/` and tests in `tapir/payments/tests/services/pain_008_xml_generator/` unless
noted. Steps 1–6 touch `pain_008_xml_string_generator.py`, steps 7–8 the purpose text.

1. **DK schema.** `_get_schema` loads `pain.008.001.08_GBIC_5.xsd`. Comment above it: which schema
   files exist, that the DK one is used because it encodes the EPC rules and every file valid against
   it is also valid against the generic ISO schema.
   - Tests: existing tests pass once fixtures use a valid creditor ID (`DE98ZZZ09999999999`) and a
     mandate reference pattern without `_`; a file with an amount of 0 fails schema validation.
2. **Character set for free text.** Replace the loop over all elements in `build_xml_string` with
   sanitizing at the places that set `Nm` and `Ustrd`. `sanitize_text`: German replacements,
   `unidecode`, every character outside the EPC set → space, collapse whitespace. Identifiers are set
   as-is, never transliterated.
   - Tests: characters outside the set replaced in `Nm` and `Ustrd`; mandate reference exported
     unchanged; every `Nm`/`Ustrd` of a file built from hostile input contains only allowed characters.
3. **Names.** `Dbtr/Nm` from `member.account_owner` (decision 1). `sanitize_name` = `sanitize_text`
   plus truncation to 70 (decision 2), used for all `Nm`.
   - Tests: debtor name is the account owner; 71-character name exported with 70.
4. **IBAN/BIC normalization.** Debtor IBAN, creditor IBAN and BIC written as
   `value.replace(" ", "").upper()`; `validate_single_payment` checks the normalized IBAN.
   - Tests: IBAN with spaces / lowercase exported normalized and accepted by validation.
5. **Per-payment checks** in `validate_single_payment`. Needed although the schema covers some of
   them: schema errors raise `Pain008XmlGlobalException`, which fails the whole file, and the message
   doesn't name the member.
   - amount `< Decimal("0.01")` → error (replaces the `< 0` check);
   - `MndtId` must match the identifier pattern and the slash rules (decision 3).
   - Tests (`test_validate_single_payment.py`): amount 0 rejected, 0.01 accepted; invalid mandate
     reference rejected with full message (one case each: bad character, leading `/`, `//`); mandate
     reference with space and `'` accepted.
6. **Creditor ID check** in `_add_payments_header`: creditor identifier matches the DK creditor ID
   pattern, otherwise `Pain008XmlGlobalException` with a config hint instead of the raw schema message.
   - Tests: invalid creditor ID → exception with full message.
7. **Purpose text shortening** in `IntendedUsePatternExpander` (`intended_use_pattern_expander.py`,
   decision 4). `_validate_length` is called from `_apply_replacements`, so it applies to all three
   expanders: contracts and coop shares (monthly export via `PaymentExportIntendedUseBuilder`) and
   jokers (`MemberCredit.purpose` in `JokerCreditCreator`, generic export column; not in a pain.008
   file, but paid out by bank transfer, where 140 applies too).
   - `_validate_length` is removed: its `ValidationError` escapes from
     `PaymentExportBuilder.build_csv_string` (built before the XML, not caught) and rolls back the
     whole monthly export; for jokers it fails the credit creation.
   - Last-resort truncation to 140 (measured after `sanitize_text`) in `_apply_replacements`, so all
     expanders get it.
   - Contracts only: `expand_pattern_contracts` expands with the full contract list; if the result
     exceeds 140, it expands again with one contract fewer plus the marker, until it fits; then the
     last-resort truncation.
   - Tests: text within 140 unchanged; too many contracts → trailing contracts dropped, marker
     appended, fixed text after `{vertragsliste}` kept; length measured after sanitizing (umlauts);
     fixed parts alone over 140 → truncated to 140, for contracts, coop shares and jokers.
8. **Editor preview warning.** The three preview views in `tapir/payments/views.py` (contracts, coop
   shares, joker) return a warning when the last-resort truncation was needed, i.e. the fixed template
   parts alone are too long. The expanders report this (e.g. return the text plus a `truncated` flag)
   instead of the views re-measuring. Today the too-long case arrives in the views' generic
   `except Exception` → `error`, which hides the previews; afterwards `error` only covers real
   failures. The warning is shown in `IntendedUseEditorModal.tsx` next to the previews; API client
   regenerated. Callers outside the previews (`PaymentExportIntendedUseBuilder`, `JokerCreditCreator`,
   `MemberColumnProvider`) ignore the flag.
   - Tests: one view test per preview view, warning only in the last-resort case.
9. **Docs.**
   - `docs/dev/sepa_xml_export.md`: why the GBIC_5 schema is used and what it doesn't check (free-text
     characters, slash rules); why only the EPC character set (Austrian instances); free text sanitized
     vs identifiers never altered; per-payment errors vs global exception; sources (EPC131-08 IG 2025,
     DK Anlage 3 v3.9 with sections, schema download location).
   - `docs/admins/payments/intended_use_length.md`: 140-character limit, contract list shortened with
     ` u.a.`, line breaks become spaces, allowed characters.
   - Link both from `docs/index.md` if pages are listed there.

## Part B — follow-ups

8. Done (2026-12-01, the 18 instances on hs-cont-03; lnp and mmp not checked). No member IBANs to
   normalize, no account owner over 70. Creditor ID invalid on ghb and sta (empty, no XML export;
   ignored). Invalid mandate references: ack #78 (`//`, slash in the names), alf #2 (`&`); these
   payments will be left out of the export, accepted.
9. Normalize and validate on save. The export keeps its own normalization and checks regardless.
   - `Member.iban` is normalized with `AccountIdentifierNormalizer` at every write: bank data view and
     share purchase (`coop/views.py`), association membership view, `SubscriptionPrerequisitesApplier`
     (subscription changes, member profile, admin changes), bestell wizard and waiting list member
     creation, member importer. These paths already validate with `IBANValidator`.
   - `AccountIdentifierNormalizer` (spaces, hyphens, upper case) is shared by these paths and the export.
   - Parameters `PAYMENT_ORGANISATION_IBAN`, `PAYMENT_ORGANISATION_BIC`, `PAYMENT_CREDITOR_IDENTIFIER`
     get validators (`PaymentParameterValidator`, empty allowed). They are not normalized on save; the
     export normalizes them.
   - `MandateReference.ref` is only written by `MandateReferenceProvider` (step 10).
10. `MandateReferenceProvider.build_mandate_ref`: name tokens keep only letters and digits (after
   `unidecode`) before taking the first 5; the result gets the slash rules applied (`//` collapsed,
   leading/trailing `/` removed), which also covers empty tokens and slashes in the pattern itself.
11. `ParameterForm.clean`: `\r\n` and `\r` in string parameters become `\n` before saving.
12. Verwendungszweck editor: the long fake member gets one contract per product type (longest product
    name, quantity 13), passed as `contract_names_override` to `expand_pattern_contracts`, so the preview
    shows the contract list shortening like for real members.

## Out of scope

- Austrian specifics: no STUZZA guideline available; Part A targets the EPC baseline, which Austrian
  banks must accept.
