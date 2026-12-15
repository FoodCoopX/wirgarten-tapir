from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_GET

from tapir.bakery.models import Bread


@require_GET
def bread_picture(request, bread_id: str):
    bread = get_object_or_404(Bread, id=bread_id)
    if not bread.picture:
        raise Http404

    try:
        file = bread.picture.open("rb")
    except FileNotFoundError:
        raise Http404

    response = FileResponse(file)
    # Public so that mail clients can load it. The URL changes with every
    # upload, see BreadPictureUrlService.
    response["Cache-Control"] = "public, max-age=31536000, immutable"
    return response
