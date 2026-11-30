# Plan: Mailman templates served by Tapir

Repo copy: `plans/mailman_templates_plan.md` (not under `docs/`, which mkdocs publishes).

## Goal

- Tapir serves the texts of the templates members see in normal use. For these, Mailman's built-in texts are not used while Tapir is reachable.
- Every managed template has a default text in Tapir's code. Admins can change the default for the instance.
- Each list can override any managed template, but doesn't have to.
- The texts don't mention email commands (`-request`, `help`, `-leave`) or Postorius: subscriptions are managed in Tapir only.
- All other templates (admin notices, bounce notices, digests, confirmation requests, …) keep Mailman's built-in texts. See "Templates not managed".

## Progress

- [x] Phase 0: verify Mailman behaviour
- [x] Phase 1: default texts in code
- [x] Phase 2a: model and text resolution
- [x] Phase 2b: delete overrides with the list
- [x] Phase 3: template endpoint
- [x] Phase 4a: registration service
- [x] Phase 4b: registration callers
- [x] Phase 5a: admin API, read
- [x] Phase 5b: admin API, write
- [x] Phase 6a: editor and instance-wide modal
- [x] Phase 6b: per-list editor
- [x] Phase 7: docs

## Context

### Constraints

- Prod Mailman runs on the Hostsharing package `fcx05` (`fcx05.hostsharing.net`, user `fcx05-lists`) and is shared by several Tapir instances (`sch`, `demo2`). Its REST API only listens on localhost; Tapir reaches it through an IP-restricted reverse proxy at `https://mailman-api.ops.foodcoopx.de/3.1/` (see wirgarten-tapir#1122). Tapir only has REST access through `mailmanclient`, with the site-wide `restapi` user.
- Checked on 2026-11-30 from `fcx05-lists`: Mailman Core is 3.3.10, outgoing HTTPS to `demo2.foodcoopx.de` and `solawi.schinkelerhoefe.de` works, and `cache_life` isn't set in `mailman.cfg`, so the 7-day default applies. `verp_confirmations` isn't set either, so invitations come from `<list>-confirm+<token>@<domain>`. Incoming mail reaches Mailman through `~/.forward` (msmtp over LMTP), which strips the `+<token>` from the envelope recipient; Mailman reads the token from the `To` header instead, so an empty reply accepts an invitation.
- Each instance has its own Mailman domain, `settings.MAILING_LIST_DOMAIN`. Tapir must only change things on that domain, never site-wide.
- Tapir identifies lists by `fqdn_listname` (`name@domain`). Mailman's `$list_id` placeholder is `name.domain`. The model and the template endpoint use `list_id`; the admin API takes `list_name` like the other mailing list views and converts with `mailing_list.list_id`.

### How Mailman 3.3 resolves templates (checked in `maxking/mailman-core:rolling`, Mailman 3.3.11)

Source: `mailman/model/template.py`.

- Template text isn't stored in Mailman. Each template is a URI registered for a context: a list (`list_id`), a domain (`mail_host`) or the site. Mailman looks for it in the order list → domain → site → built-in file.
- A registration can carry a username and password. Mailman sends them as HTTP basic auth when fetching.
- Before fetching, Mailman expands the URI with `$list_id`, `$listname`, `$domain_name` and `$language`. This means a single URI registered on the domain can still point to per-list texts, for example `…/$list_id/list:user:notice:welcome`.
- Fetched texts are cached under the expanded URI for `cache_life`, which defaults to 7 days. Changing a template's URI evicts only the unexpanded URI, so the per-list cache entries survive. To make an edit take effect immediately, the URI has to change: it carries a version.
- If the fetch returns 404, Mailman uses an empty text and logs the URI together with the basic-auth username and password. Other HTTP error statuses fall through to the next context and, in the end, to the built-in template.
- Connection errors and timeouts (`REQUEST_TIMEOUT = 5` seconds) aren't caught: the exception reaches the caller. See "Phase 0 results".
- After fetching, Mailman expands its own placeholders in the text with `safe_substitute`: `$display_name`, `$listname`, `$short_listname`, `$domain`, `$user_email`, and so on.
- Template names are `ALL_TEMPLATES` in `mailman/interfaces/template.py`: 27 `list:*` templates and `domain:admin:notice:new-list`.
- Email subjects ("Willkommen auf der Mailingliste …") come from gettext, not from templates. They stay as they are.

### Managed templates

The templates members see with Tapir's setup:

| Template | When Mailman sends or uses it |
|---|---|
| `list:member:regular:header` | Prepended to every list message |
| `list:member:regular:footer` | Appended to every list message |
| `list:user:notice:welcome` | After subscribing, if the list's `send_welcome_message` is on |
| `list:user:notice:goodbye` | After unsubscribing, if the list's `send_goodbye_message` is on |
| `list:user:action:invite` | An admin subscribes someone with `invitation=True` |
| `list:user:notice:hold` | To the poster when their message is held for moderation |
| `list:user:notice:rejected` | To the poster when Mailman rejects their message automatically, for example a non-member post with `default_nonmember_action` `reject` |
| `list:user:notice:refuse` | When a moderator rejects a held message or a subscription request |

### Templates not managed

Mailman's built-in texts stay in use for:

- `list:user:notice:probe`, `list:user:notice:warning`: bounce processing. The warning text mentions email commands and the web UI.
- `list:member:digest:*`: Tapir offers no digest delivery.
- `list:user:action:subscribe`, `list:user:action:unsubscribe`: Tapir always uses `pre_confirmed`; they're only sent when someone uses email commands.
- `list:user:notice:post`, `list:user:notice:no-more-today`: only with posting acknowledgments or autoresponses, both off by default.
- `list:admin:*`, `domain:admin:notice:new-list`: only owners, moderators or the site admin see them.

### Decision: where the editable texts live

The options:

- **One `TapirParameter` per template.**
  - Pros: the default sits in code as `initial_value`, and the parameter page already exists.
  - Cons: per-list overrides can't be parameters, because lists live in Mailman and are created at runtime, so they would need a second storage and a second UI for the same text. Saving a parameter doesn't trigger anything, so it would also need a hook to bump the template version.
- **Recommended: defaults as files in code plus one model for all overrides.** The model `MailingListTemplate` has `template_name`, `list_id` (null means instance-wide) and `text`. There's one storage and one resolution path (list → instance → code), one editor reused for both levels, and saving goes through Tapir's own view, which can re-register the version right away.

### Decision: endpoint authentication

The template endpoint uses HTTP basic auth with credentials derived from `SECRET_KEY`, so nothing has to be configured per instance:

- username: `settings.MAILING_LIST_DOMAIN`
- password: `salted_hmac(key_salt="mailman_templates", value=settings.MAILING_LIST_DOMAIN).hexdigest()`

Mailman returns the stored username and password in clear through REST (see "Phase 0 results"), so `ensure_registered` compares them too and registers the new credentials after a `SECRET_KEY` change, at the next start (see phase 4b). Until then, Mailman's fetches get 401 and fall back to the built-in template on cache misses.

## Phase 0: verify Mailman behaviour

Only the local Mailman is used, started with the existing `docker-compose.mailman.yml`. The prod Mailman is assumed to behave the same. Create a list, then:

1. Register a domain-level URI containing `$list_id` and check that Mailman fetches the per-list URL. The local `mailman-core` container must reach Tapir through `http://web:8000`.
2. Check that changing the URI re-fetches even though the old text is cached.
3. Check what a fetch error does: a 404 should give an empty text; a 500 and a 401 should fall back to the built-in template.
4. Register with a username and password and check that Mailman sends them as basic auth.
5. Check whether `GET /domains/<mail_host>/uris` returns the stored password.

If any of these behaves differently, stop and update the plan.

### Phase 0 results

Checked on 2026-11-30 against the local `maxking/mailman-core:rolling` (3.3.11b1), with a stub HTTP server inside the container. `mailman-core` reaches Tapir at `http://web:8000`.

1. `$list_id` in a domain-level URI is expanded: `…/list/$list_id/x` fetched `…/list/demo.templ.test/x`.
2. A changed URI is fetched at once. Fetching the same URI again is served from the cache.
3. 404 gives an empty text. 500 and 401 give the built-in template.
4. Username and password are sent as basic auth.
5. `GET /domains/<mail_host>/uris` returns username and password in clear. Only the site-wide REST user can read it, and that user can already change everything, so this is acceptable.

Not as planned: connection errors and timeouts don't fall back to the built-in template. `TemplateLoader.get` only catches `HTTPError`, and `requests.ConnectionError` and `requests.Timeout` aren't subclasses of it. Observed effects on a cache miss:

- Subscribing through REST with an unreachable welcome template: the member is subscribed, no welcome mail is sent, and the REST call returns 400 with the connection error as description.
- Posting with an unreachable footer: the out runner logs it as an SMTP connection failure and keeps the message queued. It was delivered, with the footer, once the template URL answered again.

A Tapir instance that is down behind its nginx returns 502, which is an HTTP error and falls back as in 3. Only an unreachable nginx, a DNS failure or a response slower than 5 seconds hits this path.

## Phase 1: default texts in code

- Add `tapir/core/mailman_templates/defaults/<template_name>.txt` for every managed template, with `:` replaced by `-` in the file name (colons aren't allowed in Windows paths). `MailmanTemplateDefaultTextLoader.load` reads them.
  - Start from Mailman's German defaults. Remove every mention of email commands, the `-request` and `-leave` addresses, passwords and Postorius. Point to Tapir instead, through the Tapir placeholder `$subscription_management_url`, which is `SITE_URL` + `reverse("core:subscription_management_link_request")`.
  - An empty file is a valid default, for example for the header.
  - The invitation keeps Mailman's "reply to this message to accept", next to the management link. A plain reply needs no command text.
- Add `MailmanTemplateName` (StrEnum) with the managed names, and a separate `dict[MailmanTemplateName, MailmanTemplateInfo]` (dataclass) with the German label and the placeholders each template supports, for the editor.
- Tests: every enum value has a file, and no default contains `-request`, `-leave`, `$request_email`, `${request_email}` or command phrasings such as "help" as a command.

### Phase 1 review order

1. `tapir/core/mailman_templates/mailman_template_name.py`
2. `tapir/core/mailman_templates/mailman_template_info.py`
3. `tapir/core/tests/mailman_templates/test_mailman_template_infos.py`
4. `tapir/core/services/mailman/mailman_template_default_text_loader.py`
5. `tapir/core/tests/services/mailman_template_default_text_loader/test_load.py`
6. `tapir/core/mailman_templates/defaults/*.txt`

## Phase 2a: model and text resolution

- Model `MailingListTemplate(TapirModel)` in `tapir/core/models.py`, with a migration:
  - `template_name: CharField(choices=…)`
  - `list_id: CharField(null=True)`: null means the instance-wide override
  - `text: TextField(blank=True)`
  - Unique constraint on `(template_name, list_id)`, with `nulls_distinct=False`.
- `TapirCache` accessors: the override for a `(template_name, list_id)`, and all rows (for the version hash).
- Service `MailingListTemplateTextBuilder.build_text(template_name, list_id, cache)`:
  - Resolution order: list override → instance override → code default.
  - Then replace `$subscription_management_url` and `${subscription_management_url}` with `str.replace`. No `string.Template`: it would turn `$$` into `$`, and Mailman would then expand it.
- Tests per service method.

### Phase 2a review order

1. `tapir/core/models.py`
2. `tapir/utils/services/tapir_cache.py`
3. `tapir/core/services/mailman/mailing_list_template_text_builder.py`
4. `tapir/core/tests/services/mailing_list_template_text_builder/test_build_text.py`

## Phase 2b: delete overrides with the list

- `MailingListDeleteView`: delete the list's overrides together with the list.
- Tests: the list's overrides are deleted, other lists' and instance-wide overrides are kept.

### Phase 2b review order

1. `tapir/core/views/mailing_lists.py`
2. `tapir/core/tests/mailman_test_helper.py`
3. `tapir/core/tests/views/mailman/test_mailing_list_delete_view.py`

## Phase 3: template endpoint

- `GET /core/mailman_templates/<version>/list/<list_id>/<template_name>`, a plain Django view. Returns the result of `build_text` as `text/plain; charset=utf-8`.
  - `version` only busts Mailman's cache. The view ignores it.
  - Always return 200 for managed template names, including for list IDs Tapir has no overrides for. Other names return 404.
- Basic auth: compare the `Authorization` header with the credentials from "Decision: endpoint authentication" using `constant_time_compare`. Missing or wrong credentials return 401 with `WWW-Authenticate: Basic`.
- The view must answer well within Mailman's 5-second timeout: no Mailman calls, only `TapirCache` reads.
- Tests: resolution order through the endpoint, unknown name → 404, missing or wrong credentials → 401.
- The credentials live in `MailmanTemplateCredentialsProvider` (`get_credentials`, `is_authorization_header_valid`), which phase 4a reuses. The HMAC uses `sha256`, since Django warns about its default `sha1`.

### Phase 3 review order

1. `tapir/core/services/mailman/mailman_template_credentials_provider.py`
2. `tapir/core/tests/services/mailman_template_credentials_provider/test_get_credentials.py`
3. `tapir/core/tests/services/mailman_template_credentials_provider/test_is_authorization_header_valid.py`
4. `tapir/core/views/mailman_templates.py`
5. `tapir/core/urls.py`
6. `tapir/core/tests/views/test_mailman_template_view.py`

## Phase 4a: registration service

- Setting `MAILMAN_TEMPLATE_BASE_URL`, defaulting to `SITE_URL`. `docker-compose.mailman.yml` sets it to `http://web:8000`.
- Service `MailmanTemplateRegistrar.ensure_registered(cache)`:
  - `version` is a short hash over the code defaults and all `MailingListTemplate` rows, so a deploy with changed defaults also gets a new version.
  - For each managed name, the expected domain-level URI is `<base>/core/mailman_templates/<version>/list/$list_id/<name>`, built with `reverse`.
  - Compare with `domain.templates` and call `domain.set_template(template_name=…, uri=…, username=…, password=…)` only for names whose URI, username or password differs. Names that aren't managed are never touched.
- List-level templates set directly in Mailman would take precedence over the domain-level ones. `ensure_registered` doesn't touch them: Tapir never sets list-level URIs.
- Tests with a mocked domain: only names with a differing URI, username or password are set, credentials are passed, and the version changes when a text changes.

### Phase 4a review order

1. `tapir/settings/deployment.py`
2. `docker-compose.mailman.yml`
3. `tapir/core/services/mailman/mailman_template_registrar.py`
4. `tapir/core/tests/services/mailman_template_registrar/test_ensure_registered.py`
5. `tapir/core/tests/services/mailman_template_registrar/test_build_version.py`

## Phase 4b: registration callers

- Callers (the admin API calls it too, in phase 5b):
  - A `post_migrate` handler for the `core` app, `MailmanTemplatePostMigrateHandler.register_templates`, connected in `CoreConfig.ready`. Every instance runs `migrate` when its container starts, so changed code defaults and a changed `SECRET_KEY` reach Mailman at the next deploy or restart. It returns early when `MAILING_LISTS_ENABLED` is false, calls `ensure_instance_domain_exists` first (`get_domain` fails on an instance whose admins never opened the mailing lists page), and logs Mailman errors instead of raising, so a Mailman outage doesn't block startup.
  - Registrations changed in Mailman outside Tapir are only repaired at the next start or template edit. Same for a start during which Mailman was unreachable.
- Tests: the handler calls `ensure_registered`; the handler does nothing when `MAILING_LISTS_ENABLED` is false and only logs Mailman errors.

### Phase 4b review order

1. `tapir/core/services/mailman/mailman_template_post_migrate_handler.py`
2. `tapir/core/tests/services/mailman_template_post_migrate_handler/test_register_templates.py`
3. `tapir/core/apps.py`

## Phase 5a: admin API, read

- `GET api/mailing_list_templates?list_name=…` (`list_name` optional): one entry per managed template with name, label, placeholders, code default, instance override and list override. Texts are raw, with placeholders unexpanded.
- The view converts `list_name` to `list_id` through `MailingListProvider.get_list_by_name_or_404`. Permission `HasCoopManagePermission`.
- Tests: entries with and without `list_name`, unknown list → 404, missing permission → 403.
- Regenerate schema and client (`make schema`).
- Response fields: `template_name`, `label`, `placeholders`, `default_text`, `instance_text` (null without instance override), `list_text` (null without list override, and always null without `list_name`). Built by `MailingListTemplateSerializerDataBuilder`.

### Phase 5a review order

1. `tapir/core/serializers.py`
2. `tapir/core/services/mailman/mailing_list_template_serializer_data_builder.py`
3. `tapir/core/tests/services/mailing_list_template_serializer_data_builder/test_build_serializer_data.py`
4. `tapir/core/views/mailing_lists.py`
5. `tapir/core/urls.py`
6. `tapir/core/tests/views/mailman/test_mailing_list_templates_view.py`

## Phase 5b: admin API, write

- `PUT api/mailing_list_template`: body `template_name`, `list_name` (optional), `text`.
- `DELETE api/mailing_list_template`: same keys. Resets to the next level.
- `list_name` is converted as in 5a. The view validates; serializers only deserialize. Permission `HasCoopManagePermission`.
- After each change: `ensure_registered`.
- Tests: create, update and delete at both levels, unknown template name → 400, `ensure_registered` is called.
- Regenerate schema and client (`make schema`).
- `DELETE` takes `template_name` and `list_name` as query parameters, like `MailingListDeleteView`. Both methods answer with the same entries as the 5a `GET` for that level, so the editor doesn't need a second request. `text` isn't trimmed: leading and trailing whitespace is kept.

### Phase 5b review order

1. `tapir/core/serializers.py`
2. `tapir/core/views/mailing_lists.py`
3. `tapir/core/urls.py`
4. `tapir/core/tests/views/mailman/mailing_list_template_view/test_put.py`
5. `tapir/core/tests/views/mailman/mailing_list_template_view/test_delete.py`

## Phase 6a: editor and instance-wide modal (`src_frontend/mailing_lists`)

- A shared `MailingListTemplateEditor` component: template dropdown, a textarea, the raw text it falls back to (shown read-only), the placeholder hint, and buttons "Speichern" and "Auf Standard zurücksetzen".
- Instance-wide: a "Vorlagen" button on the mailing lists page opens a modal with the editor.
- The textarea starts with the level's own text, or with the text it falls back to when there's none, so an admin edits from what is in effect. "Auf Standard zurücksetzen" is disabled while the level has no own text.

### Phase 6a review order

1. `src_frontend/mailing_lists/MailingListTemplateEditor.tsx`
2. `src_frontend/mailing_lists/MailingListTemplatesModal.tsx`
3. `src_frontend/mailing_lists/MailingListCard.tsx`

## Phase 6b: per-list editor

- A "Vorlagen" button in each row of `MailingListTable` opens `MailingListTemplatesModal` bound to that list. The modal from 6a takes an optional `listName`; `MailingListEditModal` stays unchanged.

### Phase 6b review order

1. `src_frontend/mailing_lists/MailingListTemplatesModal.tsx`
2. `src_frontend/mailing_lists/MailingListTable.tsx`

## Phase 7: docs

- `docs/admins/`: which templates can be edited, and how list overrides fall back to the instance default.
- `docs/dev/`: how Mailman fetches templates, how the version busts the cache, and how the endpoint credentials are derived.

### Phase 7 review order

1. `docs/admins/mails/mailing_list_templates.md`
2. `docs/dev/mailman_templates.md`

## Review fixes

- Template writes and their `ensure_registered` call run in one `transaction.atomic()`: a Mailman failure rolls the change back. One cache per request.
- View helpers return data; the actions build the `Response`.
- Deleting a list re-registers when it had overrides, so a list recreated with the same name doesn't get the cached texts of the deleted one.
- Labels and admin docs for `rejected` and `refuse` match what Mailman does: `rejected` is the automatic rejection, `refuse` covers a moderator rejecting a held message or a subscription request. Migration 0002 was regenerated with the new labels.
- Editor: the template dropdown is disabled while saving or resetting, switching with unsaved changes asks for confirmation, and the reset button at list level reads "Auf Text für alle Listen zurücksetzen".

### Review fixes review order

1. `tapir/core/views/mailing_lists.py`
2. `tapir/core/tests/views/mailman/test_mailing_list_delete_view.py`
3. `tapir/core/tests/views/mailman/mailing_list_template_view/test_put.py`
4. `tapir/core/tests/views/mailman/mailing_list_template_view/test_delete.py`
5. `tapir/core/views/mailman_templates.py`
6. `tapir/utils/services/tapir_cache.py`
7. `tapir/core/tests/services/mailing_list_template_serializer_data_builder/test_build_serializer_data.py`
8. `tapir/core/tests/services/mailing_list_template_text_builder/test_build_text.py`
9. `src_frontend/mailing_lists/MailingListTemplateEditor.tsx`
10. `tapir/core/mailman_templates/mailman_template_info.py`
11. `docs/admins/mails/mailing_list_templates.md`

## Limits that remain

- While an instance is in maintenance mode, nginx answers every path with 503, so Mailman falls back to its built-in text on cache misses.
- On a cache miss, an HTTP error from Tapir (including nginx's 502 when the app is down) makes Mailman use its built-in template for that message.
- The plan assumes Tapir is always reachable from Mailman. Connection errors and timeouts (see "Phase 0 results") aren't handled.
- Templates that aren't managed keep Mailman's built-in texts, which may mention email commands or the web UI.
- Email subjects aren't templates.
- The footer is the same for all recipients, so it can only link to a general Tapir page, not to a personal subscription management link.
- After a `SECRET_KEY` change, Mailman uses its built-in texts on cache misses until `ensure_registered` runs (see "Decision: endpoint authentication").

## Out of scope

- The list settings `administrivia`, `autorespond_requests` and `include_rfc2369_headers` stay as they are. Email commands keep working; the texts just don't advertise them.
