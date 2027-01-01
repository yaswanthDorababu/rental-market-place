from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings
from httpx import ConnectError
from rest_framework.exceptions import PermissionDenied

from config.foundation.supabase_storage import (
    StoragePurpose,
    SupabaseStorage,
    SupabaseStorageError,
    _validate_file,
    check_supabase_storage,
    create_workspace_signed_url,
    upload_workspace_file,
)


class SupabaseStorageValidationTests(SimpleTestCase):
    def test_accepts_matching_file_signature_and_mime_type(self):
        _validate_file(
            "image/png",
            ".png",
            b"\x89PNG\r\n\x1a\nimage",
            StoragePurpose.PRODUCT_IMAGE,
        )

    def test_rejects_mime_and_signature_mismatch(self):
        with self.assertRaisesMessage(SupabaseStorageError, "does not match"):
            _validate_file(
                "image/png",
                ".png",
                b"not a png",
                StoragePurpose.PRODUCT_IMAGE,
            )

    def test_rejects_file_type_not_allowed_for_purpose(self):
        with self.assertRaisesMessage(SupabaseStorageError, "not allowed"):
            _validate_file(
                "application/pdf",
                ".pdf",
                b"%PDF-1.7",
                StoragePurpose.PRODUCT_IMAGE,
            )

    def test_rejects_files_over_purpose_limit(self):
        data = b"\x89PNG\r\n\x1a\n" + b"x" * (10 * 1024 * 1024)
        with self.assertRaisesMessage(SupabaseStorageError, "size limit"):
            _validate_file(
                "image/png",
                ".png",
                data,
                StoragePurpose.PRODUCT_IMAGE,
            )

    @override_settings(SUPABASE_URL="", SUPABASE_SECRET_KEY="")
    def test_storage_backend_fails_closed_instead_of_using_local_filesystem(self):
        object_name = f"{uuid4()}/product-images/{uuid4().hex}.png"
        content = SimpleUploadedFile(
            "image.png",
            b"\x89PNG\r\n\x1a\nimage",
            content_type="image/png",
        )
        with self.assertRaisesMessage(SupabaseStorageError, "not configured"):
            SupabaseStorage()._save(object_name, content)

    @override_settings(
        SUPABASE_URL="https://project.supabase.co",
        SUPABASE_SECRET_KEY="test-only-secret",
        SUPABASE_STORAGE_BUCKET="rental-marketplace-media",
    )
    @patch("config.foundation.supabase_storage.check_supabase_storage")
    @patch("config.foundation.supabase_storage._client")
    def test_storage_backend_uploads_validated_content_to_private_bucket(
        self, supabase_client, private_bucket_check
    ):
        object_name = f"{uuid4()}/product-images/{uuid4().hex}.png"
        content = SimpleUploadedFile(
            "image.png",
            b"\x89PNG\r\n\x1a\nimage",
            content_type="image/png",
        )
        bucket = Mock()
        supabase_client.return_value.storage.from_.return_value = bucket

        result = SupabaseStorage()._save(object_name, content)

        self.assertEqual(result, object_name)
        private_bucket_check.assert_called_once_with(supabase_client.return_value)
        bucket.upload.assert_called_once_with(
            object_name,
            b"\x89PNG\r\n\x1a\nimage",
            file_options={
                "content-type": "image/png",
                "cache-control": "3600",
                "upsert": "false",
            },
        )

    def test_storage_backend_does_not_expose_direct_urls(self):
        with self.assertRaisesMessage(NotImplementedError, "create_workspace_signed_url"):
            SupabaseStorage().url("unused")

    def test_bucket_readiness_rejects_public_bucket(self):
        with (
            patch(
                "config.foundation.supabase_storage._client",
                return_value=SimpleNamespace(
                    storage=SimpleNamespace(
                        get_bucket=Mock(return_value=SimpleNamespace(public=True))
                    )
                ),
            ),
            self.assertRaisesMessage(SupabaseStorageError, "must be private"),
        ):
            check_supabase_storage()

    def test_bucket_readiness_reports_network_errors_as_storage_unavailable(self):
        client = SimpleNamespace(
            storage=SimpleNamespace(
                get_bucket=Mock(side_effect=ConnectError("offline")),
            )
        )
        with (
            patch("config.foundation.supabase_storage._client", return_value=client),
            self.assertRaisesMessage(SupabaseStorageError, "bucket is unavailable"),
        ):
            check_supabase_storage()


class WorkspaceStorageAuthorizationTests(SimpleTestCase):
    def setUp(self):
        self.user = SimpleNamespace(is_authenticated=True)
        self.workspace = SimpleNamespace(pk=uuid4())

    @patch("config.foundation.supabase_storage.has_workspace_permission", return_value=True)
    @patch("django.core.files.storage.default_storage")
    def test_upload_scopes_path_to_workspace_and_requires_object_authorization(
        self, default_storage, permission_check
    ):
        uploaded_file = SimpleUploadedFile(
            "evidence.png",
            b"\x89PNG\r\n\x1a\nimage",
            content_type="image/png",
        )
        authorizer = Mock(return_value=True)
        object_reference = object()

        upload_workspace_file(
            uploaded_file,
            user=self.user,
            workspace=self.workspace,
            purpose=StoragePurpose.HANDOVER_PHOTO,
            permission_code="handover.evidence.upload",
            object_authorizer=authorizer,
            object_reference=object_reference,
        )

        permission_check.assert_called_once_with(
            self.user,
            self.workspace,
            "handover.evidence.upload",
            location=None,
        )
        authorizer.assert_called_once_with(self.user, self.workspace, object_reference)
        name, content = default_storage.save.call_args.args
        self.assertTrue(name.startswith(f"{self.workspace.pk}/handover-photos/"))
        self.assertEqual(content.content_type, "image/png")
        self.assertTrue(name.endswith(".png"))

    @patch("config.foundation.supabase_storage.has_workspace_permission", return_value=True)
    @patch("django.core.files.storage.default_storage")
    def test_upload_denies_access_when_parent_object_is_not_authorized(
        self, default_storage, permission_check
    ):
        uploaded_file = SimpleUploadedFile(
            "evidence.png",
            b"\x89PNG\r\n\x1a\nimage",
            content_type="image/png",
        )

        with self.assertRaises(PermissionDenied):
            upload_workspace_file(
                uploaded_file,
                user=self.user,
                workspace=self.workspace,
                purpose=StoragePurpose.HANDOVER_PHOTO,
                permission_code="handover.evidence.upload",
                object_authorizer=lambda *_: False,
                object_reference=object(),
            )

        permission_check.assert_called_once()
        default_storage.save.assert_not_called()

    @patch("config.foundation.supabase_storage.has_workspace_permission", return_value=True)
    @patch("config.foundation.supabase_storage._client")
    def test_signed_url_requires_object_authorization_before_storage_access(
        self, supabase_client, permission_check
    ):
        object_name = f"{self.workspace.pk}/damage-evidence/{uuid4().hex}.jpg"

        with self.assertRaises(PermissionDenied):
            create_workspace_signed_url(
                object_name,
                user=self.user,
                workspace=self.workspace,
                permission_code="handover.evidence.view",
                object_authorizer=lambda *_: False,
            )

        permission_check.assert_called_once()
        supabase_client.assert_not_called()

    @patch("config.foundation.supabase_storage.has_workspace_permission", return_value=True)
    @patch("config.foundation.supabase_storage.check_supabase_storage")
    @patch("config.foundation.supabase_storage._client")
    def test_authorized_object_gets_a_short_lived_signed_url(
        self, supabase_client, private_bucket_check, permission_check
    ):
        object_name = f"{self.workspace.pk}/damage-evidence/{uuid4().hex}.jpg"
        signed_url = "https://project.supabase.co/storage/v1/object/sign/private/signed"
        bucket = SimpleNamespace(
            create_signed_url=Mock(return_value=SimpleNamespace(signedURL=signed_url))
        )
        supabase_client.return_value.storage.from_.return_value = bucket

        result = create_workspace_signed_url(
            object_name,
            user=self.user,
            workspace=self.workspace,
            permission_code="handover.evidence.view",
            object_authorizer=lambda *_: True,
            expires_in=120,
        )

        self.assertEqual(result, signed_url)
        permission_check.assert_called_once()
        private_bucket_check.assert_called_once()
        bucket.create_signed_url.assert_called_once_with(object_name, 120)

    def test_signed_url_rejects_an_object_from_another_workspace(self):
        object_name = f"{uuid4()}/damage-evidence/{uuid4().hex}.jpg"

        with self.assertRaises(PermissionDenied):
            create_workspace_signed_url(
                object_name,
                user=self.user,
                workspace=self.workspace,
                permission_code="handover.evidence.view",
                object_authorizer=Mock(),
            )
