from django_drf_filepond.models import (
    StoredUpload,
    TemporaryUpload,
    TemporaryUploadChunked,
)

from tapir.accounts.models import TapirUser


class MediaLibraryUploaderReleaser:
    # django_drf_filepond's uploaded_by uses CASCADE: without this, deleting a user deletes their uploads.
    @staticmethod
    def release_uploads_of_user(user: TapirUser):
        for model in [StoredUpload, TemporaryUpload, TemporaryUploadChunked]:
            model.objects.filter(uploaded_by=user).update(uploaded_by=None)
