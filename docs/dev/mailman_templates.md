# Mailman templates

Tapir serves the texts of the Mailman templates that members see. Mailman fetches them over HTTP; it
doesn't store the texts itself.

## How Mailman gets the texts

- **Registration:** `MailmanTemplateRegistrar.ensure_registered` registers one URI per managed template
  on the instance's Mailman domain:
  `<MAILMAN_TEMPLATE_BASE_URL>/core/mailman_templates/<version>/list/$list_id/<template_name>`.
  Mailman replaces `$list_id` before fetching, so one domain-level URI serves every list.
- **Endpoint:** `MailmanTemplateView` returns the text from `MailingListTemplateTextBuilder.build_text`:
  the list's override, else the instance override, else the default in
  `tapir/core/mailman_templates/defaults/`. Tapir replaces `$subscription_management_url`; Mailman
  replaces its own placeholders after fetching.
- **When registration runs:** after every `migrate` (`post_migrate` handler, so at every deploy or
  restart) and after every template change through the admin API. It only sends a PATCH for templates
  whose URI or credentials differ.
- **Managed templates:** `MailmanTemplateName`. All others keep Mailman's built-in texts.

## Caching and the version

Mailman caches every fetched text for `cache_life` (7 days by default), keyed by the expanded URI.
The `<version>` segment is a hash over the default texts and all `MailingListTemplate` rows, so any
change produces new URIs and bypasses the cache. The endpoint ignores the version and always serves the
current text.

## Credentials

The endpoint requires HTTP basic auth, registered with the URIs:

- username: `MAILING_LIST_DOMAIN`
- password: `salted_hmac("mailman_templates", MAILING_LIST_DOMAIN, algorithm="sha256")`, derived from
  `SECRET_KEY`

Nothing has to be configured per instance. After a `SECRET_KEY` change, the next start registers the
new credentials.

## Local development

`docker-compose.mailman.yml` sets `MAILMAN_TEMPLATE_BASE_URL` to `http://web:8000`, since `SITE_URL`
(`http://localhost:8000`) points at the Mailman container itself. On prod it defaults to `SITE_URL`.

## Mailman's error handling

Checked against Mailman 3.3:

- 404: Mailman uses an empty text.
- Other HTTP errors (401, 500, 502, 503): Mailman falls back to its built-in template.
- Connection errors and timeouts (5 seconds) aren't caught: posts wait in the out queue, and
  subscribing through REST returns 400 while still subscribing. Tapir is assumed to be reachable.
