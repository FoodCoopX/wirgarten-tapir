import shortuuid
from django.utils import timezone
from django_drf_filepond.models import (
    StoredUpload,
    TemporaryUpload,
    TemporaryUploadChunked,
)

from tapir.accounts.models import TapirUser
from tapir.mail.services.media_library_uploader_releaser import (
    MediaLibraryUploaderReleaser,
)
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestMediaLibraryUploaderReleaser(TapirIntegrationTest):
    def test_releaseUploadsOfUser_userDeletedAfterwards_uploadsKeptWithoutUploader(
        self,
    ):
        user = MemberFactory.create()
        stored_upload_id = self._create_stored_upload(user=user)
        temporary_upload_id = self._create_temporary_upload(user=user)
        chunked_upload_id = self._create_temporary_upload_chunked(user=user)

        MediaLibraryUploaderReleaser.release_uploads_of_user(user=user)
        user.delete()

        self.assertIsNone(
            StoredUpload.objects.get(upload_id=stored_upload_id).uploaded_by
        )
        self.assertIsNone(
            TemporaryUpload.objects.get(upload_id=temporary_upload_id).uploaded_by
        )
        self.assertIsNone(
            TemporaryUploadChunked.objects.get(upload_id=chunked_upload_id).uploaded_by
        )

    def test_releaseUploadsOfUser_uploadsOfOtherUser_uploaderKept(self):
        user = MemberFactory.create()
        other_user = MemberFactory.create()
        upload_id = self._create_stored_upload(user=other_user)

        MediaLibraryUploaderReleaser.release_uploads_of_user(user=user)

        self.assertEqual(
            other_user.id, StoredUpload.objects.get(upload_id=upload_id).uploaded_by_id
        )

    @staticmethod
    def _create_stored_upload(user: TapirUser) -> str:
        upload_id = shortuuid.uuid()
        StoredUpload.objects.create(
            upload_id=upload_id,
            file=f"{upload_id}/file.png",
            uploaded=timezone.now(),
            uploaded_by=user,
        )
        return upload_id

    @staticmethod
    def _create_temporary_upload(user: TapirUser) -> str:
        upload_id = shortuuid.uuid()
        TemporaryUpload.objects.create(
            upload_id=upload_id,
            file_id=shortuuid.uuid(),
            file=f"{upload_id}/file.png",
            upload_name="file.png",
            upload_type=TemporaryUpload.FILE_DATA,
            uploaded_by=user,
        )
        return upload_id

    @staticmethod
    def _create_temporary_upload_chunked(user: TapirUser) -> str:
        upload_id = shortuuid.uuid()
        TemporaryUploadChunked.objects.create(
            upload_id=upload_id,
            file_id=shortuuid.uuid(),
            uploaded_by=user,
        )
        return upload_id
