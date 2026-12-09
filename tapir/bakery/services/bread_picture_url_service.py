from django.urls import reverse

from tapir.bakery.models import Bread


class BreadPictureUrlService:
    @staticmethod
    def get_url(bread: Bread) -> str:
        url = reverse("bakery:bread-picture", args=[bread.id])
        # The stored name changes on every upload, which busts browser caches.
        return f"{url}?v={bread.picture.name.rsplit('/', 1)[-1]}"
