# Bidding round docs — addressing the review of #1435

Review of the docs layer, https://github.com/FoodCoopX/wirgarten-tapir/pull/1435 (`16-docs`):
14 review threads from Theophile-Madet (2026-12-16) plus one backlog item. The last layer of the
stack, https://github.com/FoodCoopX/wirgarten-tapir/pull/1468 (`17-feedback`), rewrites parts of the
same documents, so part of the review is already settled there.

Status checked on 2026-12-17 by diffing `16-docs..17-feedback` per file and reading the 17 tip.

## Where the fixes land

The documents belong to layer 16, so the corrections are made there in a new commit (the PR is
squashed at merge). The docs layer carries the documentation of the finished feature, including the
parts that only the last layer implements: a reader of the stack gets one consistent text instead
of a version that is rewritten by the layer above. `17-feedback` therefore changes no line of the
bidding-round pages and only adds the docs for the files and decisions it introduces.

## Threads that `17-feedback` had already settled

| Thread | Reviewer comment | Status in 17 |
|---|---|---|
| `begriffe.md:28` (4949673856) | "I thought we got rid of this kind of calculations?" | **Done in 16.** `Richtwert = Produktpreis ÷ Produktgröße` is gone. The reference value is `ProductPrice.price`, the share size no longer enters any price (ADR E17). |
| `begriffe.md:62` (4949765930) | "M has size 1, L has size 2, a member who bids 150 € on their L share gets counted as 75 €?" | **Done in 16.** E17 removes the size equivalence from all price and bid maths: bids are per share of the product, the minimum contribution applies directly ("ohne Umrechnung"), the factor is `Σ(Gebote) ÷ Σ(Richtwerte)` per round without any size division, `size` is capacity only. |
| `begriffe.md:41` (4949708291) | "Don't do technical references in a user doc." | **Done in 16.** "Siehe ADR 0001, E16." and "auch das Backend lehnt Preisänderungen ab" are gone (step 2). |
| `begriffe.md:22` (4949600916) | "sounds like any auto-renewed contract uses the Richtwert, but it's only for people that didn't bid" | **Done in 16.** The section "Automatisch verlängerte Verträge" defines them as contracts of members without a bid and the bullet under "Richtwert" carries the same qualifier (step 1). |

## Action per thread

### 1. `begriffe.md:22` — auto-renewed means "member without a bid" (4949600916)

Third bullet under "Richtwert":

- now: `Automatisch verlängerte Verträge zahlen mindestens den Richtwert; liegt der Solidaritätsfaktor über 1, gilt der erhöhte Betrag.`
- becomes: `Automatisch verlängerte Verträge (Mitglieder ohne Gebot) zahlen mindestens den Richtwert.`

The factor sentence stays only in the section "Automatisch verlängerte Verträge", where it is
already written out. This removes the duplication between the two places and puts the "no bid"
qualifier where the reviewer missed it.

### 2. `begriffe.md:41` — no technical references (4949708291)

"Preissperre während der Bietrunde": drop the half-sentence `; auch das Backend lehnt
Preisänderungen ab`. The paragraph explains the lock from the admin's point of view, the
enforcement detail belongs in `docs/dev/bidding_round.md` (already there).

### 3. `begriffe.md:37` — the Richtwert lifecycle is not a term (4949699196)

Delete the paragraph after the reference-value definition (live read from the product price until
the average bid is locked, frozen afterwards, "Preise angleichen" cannot move it, used for
auto-renewed contracts and as the floor). `ablauf.md` only exists from layer 17 on, so the moved
sentence lands there in the same round:

> Bis zum Sperren des Durchschnittsgebots wird der Richtwert live aus dem Produktpreis gelesen,
> danach ist er festgeschrieben.

The rest is already in `ablauf.md` (steps 4 and 5, "Preise angleichen (Pflicht)") and in the
sections "Automatisch verlängerte Verträge" / "Solidaritätsfaktor".

### 4. `begriffe.md:102` — "Abholort und Anteilsgröße ändern" is detail (4949804917)

Delete the whole section (16 lines). It explains the wizard and the general subscription change
rules, not a term, and its content is already the default text of
`BIDDING_ROUND_PUBLIC_PICKUP_LOCATION_HINT`: "Wenn du deinen Abholort oder deine Anteilsgröße zur
neuen Saison ändern möchtest, mach das bitte vor der Gebotsabgabe. … In der Beitragsrunde selbst
sind beide nicht einstellbar."

### 5. `begriffe.md:113` — "Deckung" repeats the evaluation page (4949819393)

Keep the definition, drop the rest:

- keep: reached contributions vs. annual budget, what goes into them (bids, auto-renewed
  contracts, membership fees, delivery charges), and the label in the member status card;
- drop: the `> Deckung = …` block and the 90 % colour rule — both are tooltips in
  `FinancingProjectionCard.tsx` already;
- same treatment for "Auslastung" (formula is the tooltip "Auslastung gleich gebotene Anteile
  geteilt durch verfügbare Anteile"), so the two terms stay symmetric.

### 6. `dev/bidding_round.md:19` — overview diagram mixes actions and data (4949881561)

Replace the single flowchart by two, as suggested:

1. **Data flow**: `Bid` → `BiddingRoundStatsService` → `public_results` / `results` → financing
   projection, with the stored effects (`Subscription`, `SolidarityContribution`,
   `BiddingRoundMemberEffect`) as the sink.
2. **Admin actions**: `confirm_bids` → `lock_average_bid` → `create_contracts` → stored effects,
   plus `rollback_members` → effect + audit entry.

If the two charts end up repeating "Member journey" / "Admin tools", drop them instead — the
sections below already say it in prose and the doc has to get shorter anyway.

### 7. `dev/bidding_round.md:109` — feature-flag table duplicates the parameter definitions (4949921336)

Delete the table, the gate matrix and the "only affect …" paragraph. Replace by two sentences:

> The flags and their German descriptions live in
> `tapir/wirgarten/parameter_definitions/parameter_definitions_bidding_round.py`.
> `BIDDING_ROUND_ENABLED` is the master switch: while it is off, every page and endpoint answers
> `404`.

The two paragraphs that follow the flags (non-bidder floor, one round per growing period with
contracts) are not about flags and move to "Non-bidders and membership fees" and "Contracts and
rollback". This also removes the duplicated `BIDDING_ROUND_SEPA_ENABLED` typo.

### 8. `dev/bidding_round.md:137` — generic parameter mechanics (4949938552)

Cut the ordering and delivery mechanics (`order_priority` puts the switches first,
`BiddingRoundViewService.build_texts` maps keys to `RoundTexts`, frontend gets them via
`public_data`). Keep one sentence:

> Member-facing texts are parameters in the `Beitragsrunde` category;
> `BiddingRoundViewService.build_texts` maps them to `RoundTexts`.

Keep the list of text groups and the placeholder note (`{min_amount}` etc.) — that part is
bidding-round specific.

### 9. `dev/bidding_round.md:206` — migration table (4949956407)

Delete the paragraph about the linear chain / `0005` / the 17-feedback data migrations and the
table. Migration history is in git and in `git log -- tapir/bidding_round/migrations`.

### 10. `dev/bidding_round.md:1` — too long, sections repeat the code (4950004702)

Cut down to roughly 450 lines (from 736):

| Section | Now | Action |
|---|---|---|
| `## Data model` (61) | ER diagram plus a per-model bullet list | remove; the section duplicates `docs/dev/data_model/bidding_round.md`. Leave one link under "Where the code lives". |
| `## API` (25) | endpoint table | remove (also thread 4950011026); one line under "Where the code lives": endpoints live in `tapir/bidding_round/urls.py`. |
| `## Checkout` (54) | component names, serializer fields, parameter defaults | keep the step order and which consents are enforced/stored; drop the field/component inventory and the parameter-default paragraph. |
| `## Evaluation` (84) | per-field payload list, per-column descriptions | keep the domain maths (factor, coverage, utilization, projection, what-if), the `include_auto_renewed` effect and the lock/confirm rules; drop the payload inventory (it is the serializers plus `schema.yml`). |
| `## Contracts and rollback` (68) | step-by-step narration, model fields | keep the three gates (price alignment, update existing, one round per period), what gets created, and the rollback invariants plus the log entry; drop the narration and the field lists. |

Where a decision is documented in `docs/adr/0001-bidding-round.md`, link the ADR instead of
restating it.

### 11. `dev/bidding_round.md:606` — API table (4950011026)

Covered by step 10: the table goes away, the endpoints are `urls.py`.

### 12. `glossary.md:1` — too many, too close to the code (4949547745)

**No action in this round.** Already answered on the thread: the file maps code identifiers to the
German vocabulary used in docs and UI, which is its purpose; it gets revisited when the docs topic
is on the table again. The deferred part is recorded in
`plans/improvements_on_the_bidding_round_feature.md` (section "Comments from #1435").

## Backlog item from `improvements_on_the_bidding_round_feature.md`

- Rename the `adr` folder to `architecture_decision_record` — unrelated to the docs content, stays
  in the backlog.

## Order of work

1. Add a commit to layer 16 with steps 1–2 and 4–11 (`docs/admins/bidding_round/begriffe.md`,
   `docs/dev/bidding_round.md`); step 3 (the deleted lifecycle paragraph) leaves nothing to move in
   16.
2. `git rebase --onto 16-docs <old-16-tip> 17-feedback`. `begriffe.md`, `ablauf.md` and
   `dev/bidding_round.md` already carry the final text in 16, so every conflict in those files is
   resolved by keeping 16's version; the rest of each commit is replayed unchanged.
3. Check that 17 no longer changes the bidding-round pages, that the code diff of both layers is
   untouched and that no section was deleted that 17's text refers to.
4. `gh stack push`; then answer the 14 threads with what changed and ask for re-review.

## Verification

- Docs only, no Python/frontend code touched: no pytest, no `make schema`.
- `pre-commit run --files docs/**` (no markdown hook, but keeps the tree consistent).
- Grep for references to deleted sections and renamed headings (`Abholort und Anteilsgröße
  ändern`, `## API`, `## Data model`) across `docs/`.
- Read the 16 version of both files end to end once; the target is that an admin doc explains
  terms and procedure and a dev doc explains the parts that are not obvious from the code.
- After the rebase: `pytest tapir/bidding_round` unchanged, `.schema.hash` unchanged in both
  branches (docs only).
