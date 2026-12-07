from django.conf import settings

# Jasmin's models can't be imported while its apps aren't installed.
collect_ignore_glob = [] if settings.ENABLE_JASMIN else ["*"]
