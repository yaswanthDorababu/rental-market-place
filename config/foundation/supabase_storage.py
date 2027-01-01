import posixpath
import re
from enum import StrEnum
from functools import lru_cache
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from httpx import HTTPError
from rest_framework.exceptions import PermissionDenied
from storage3.exceptions import StorageException
from supabase import create_client

from workspaces.permissions import has_workspace_permission


class SupabaseStorageError(RuntimeError):
    pass


class StoragePurpose(StrEnum):
    PRODUCT_IMAGE = "product-images"
    PRODUCT_VIDEO = "product-videos"
    PRODUCER_VERIFICATION = "producer-verification"
    HANDOVER_PHOTO = "handover-photos"
    DAMAGE_EVIDENCE = "damage-evidence"


FILE_POLICIES = {
    StoragePurpose.PRODUCT_IMAGE: {
        "max_bytes": 10 * 1024 * 1024,
        "types": {
            "image/jpeg": (b"\xff\xd8\xff", (".jpg", ".jpeg")),
            "image/png": (b"\x89PNG\r\n\x1a\n", (".png",)),
            "image/webp": (b"RIFF", (".webp",)),
        },
    },
    StoragePurpose.PRODUCT_VIDEO: {
        "max_bytes": 100 * 1024 * 1024,
        "types": {"video/mp4": (b"", (".mp4",))},
    },
    StoragePurpose.PRODUCER_VERIFICATION: {
        "max_bytes": 20 * 1024 * 1024,
        "types": {
            "application/pdf": (b"%PDF-", (".pdf",)),
            "image/jpeg": (b"\xff\xd8\xff", (".jpg", ".jpeg")),
            "image/png": (b"\x89PNG\r\n\x1a\n", (".png",)),
            "image/webp": (b"RIFF", (".webp",)),
        },
    },
    StoragePurpose.HANDOVER_PHOTO: {
        "max_bytes": 10 * 1024 * 1024,
        "types": {
            "image/jpeg": (b"\xff\xd8\xff", (".jpg", ".jpeg")),
            "image/png": (b"\x89PNG\r\n\x1a\n", (".png",)),
            "image/webp": (b"RIFF", (".webp",)),
        },
    },
    StoragePurpose.DAMAGE_EVIDENCE: {
        "max_bytes": 20 * 1024 * 1024,
        "types": {
            "application/pdf": (b"%PDF-", (".pdf",)),
            "image/jpeg": (b"\xff\xd8\xff", (".jpg", ".jpeg")),
            "image/png": (b"\x89PNG\r\n\x1a\n", (".png",)),
            "image/webp": (b"RIFF", (".webp",)),
        },
    },
}
OBJECT_NAME_PATTERN = re.compile(
    r"(?P<workspace>[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})/"
    r"(?P<purpose>[a-z-]+)/(?P<object>[0-9a-f]{32})(?P<extension>\.[a-z0-9]+)\Z",
    re.IGNORECASE,
)
SUPABASE_ERRORS = (StorageException, HTTPError)


def _configured_values():
    url = settings.SUPABASE_URL.strip()
    secret_key = settings.SUPABASE_SECRET_KEY.strip()
    if bool(url) != bool(secret_key):
        raise SupabaseStorageError(
            "SUPABASE_URL and SUPABASE_SECRET_KEY must either both be set or both be empty."
        )
    return url, secret_key


def is_supabase_storage_configured():
    url, secret_key = _configured_values()
    return bool(url and secret_key)


@lru_cache(maxsize=4)
def _client_for(url, secret_key):
    return create_client(url, secret_key)


def _client():
    url, secret_key = _configured_values()
    if not url or not secret_key:
        raise SupabaseStorageError("Supabase Storage is not configured.")
    if not settings.SUPABASE_STORAGE_BUCKET.strip():
        raise SupabaseStorageError("SUPABASE_STORAGE_BUCKET must not be empty.")
    try:
        parsed_url = urlsplit(url)
    except ValueError as error:
        raise SupabaseStorageError("SUPABASE_URL must be a valid HTTP(S) URL.") from error
    if parsed_url.scheme not in {"https", "http"} or not parsed_url.netloc:
        raise SupabaseStorageError("SUPABASE_URL must be an HTTP(S) URL.")
    if not settings.DEBUG and parsed_url.scheme != "https":
        raise SupabaseStorageError("SUPABASE_URL must use HTTPS outside development.")
    return _client_for(url, secret_key)


def check_supabase_storage(client=None):
    if client is None:
        client = _client()
    try:
        bucket = client.storage.get_bucket(settings.SUPABASE_STORAGE_BUCKET)
    except SUPABASE_ERRORS as error:
        raise SupabaseStorageError("Supabase Storage bucket is unavailable.") from error
    if bucket.public:
        raise SupabaseStorageError("Supabase Storage bucket must be private.")


def _parse_object_name(name):
    match = OBJECT_NAME_PATTERN.fullmatch(name)
    if not match:
        raise SupabaseStorageError("Storage object names must be workspace/purpose/UUID.")
    try:
        purpose = StoragePurpose(match["purpose"])
    except ValueError as error:
        raise SupabaseStorageError("Storage object purpose is not supported.") from error
    valid_extensions = {
        extension
        for extensions in FILE_POLICIES[purpose]["types"].values()
        for extension in extensions[1]
    }
    if match["extension"].lower() not in valid_extensions:
        raise SupabaseStorageError("Storage object extension is not allowed for this purpose.")
    return match, purpose


def _validate_file(content_type, extension, data, purpose):
    policy = FILE_POLICIES[purpose]
    if len(data) > policy["max_bytes"]:
        raise SupabaseStorageError("Uploaded file exceeds the size limit for this purpose.")
    file_type = policy["types"].get(content_type)
    if file_type is None or extension.lower() not in file_type[1]:
        raise SupabaseStorageError("Uploaded file type is not allowed for this purpose.")

    signature = file_type[0]
    if signature and not data.startswith(signature):
        raise SupabaseStorageError("Uploaded file content does not match its declared type.")
    if content_type == "image/webp" and data[8:12] != b"WEBP":
        raise SupabaseStorageError("Uploaded file content does not match its declared type.")
    if content_type == "video/mp4" and (len(data) < 12 or data[4:8] != b"ftyp"):
        raise SupabaseStorageError("Uploaded file content does not match its declared type.")


def _read_bounded(content, maximum):
    chunks = []
    total = 0
    for chunk in content.chunks():
        total += len(chunk)
        if total > maximum:
            raise SupabaseStorageError("Uploaded file exceeds the size limit for this purpose.")
        chunks.append(chunk)
    return b"".join(chunks)


def _authorize(user, workspace, permission_code, object_authorizer, object_reference, location):
    if not has_workspace_permission(user, workspace, permission_code, location=location):
        raise PermissionDenied("You do not have permission for this workspace scope.")
    if (
        not callable(object_authorizer)
        or object_authorizer(user, workspace, object_reference) is not True
    ):
        raise PermissionDenied("You are not authorized to access this storage object.")


def upload_workspace_file(
    uploaded_file,
    *,
    user,
    workspace,
    purpose,
    permission_code,
    object_authorizer,
    object_reference,
    location=None,
):
    try:
        purpose = StoragePurpose(purpose)
    except ValueError as error:
        raise SupabaseStorageError("Storage object purpose is not supported.") from error
    _authorize(user, workspace, permission_code, object_authorizer, object_reference, location)

    policy = FILE_POLICIES[purpose]
    content_type = getattr(uploaded_file, "content_type", "")
    extension = posixpath.splitext(getattr(uploaded_file, "name", ""))[1].lower()
    data = _read_bounded(uploaded_file, policy["max_bytes"])
    _validate_file(content_type, extension, data, purpose)
    object_name = f"{UUID(str(workspace.pk))}/{purpose.value}/{uuid4().hex}{extension}"
    from django.core.files.storage import default_storage

    content = ContentFile(data, name=object_name)
    content.content_type = content_type
    return default_storage.save(
        object_name,
        content,
    )


def create_workspace_signed_url(
    object_name,
    *,
    user,
    workspace,
    permission_code,
    object_authorizer,
    expires_in=300,
    location=None,
):
    match, _ = _parse_object_name(object_name)
    if match["workspace"].lower() != str(workspace.pk).lower():
        raise PermissionDenied("You are not authorized to access this storage object.")
    if (
        not isinstance(expires_in, int)
        or isinstance(expires_in, bool)
        or not 60 <= expires_in <= 900
    ):
        raise ValueError("Signed URL expiry must be between 60 and 900 seconds.")
    _authorize(user, workspace, permission_code, object_authorizer, object_name, location)
    client = _client()
    check_supabase_storage(client)
    try:
        response = client.storage.from_(settings.SUPABASE_STORAGE_BUCKET).create_signed_url(
            object_name,
            expires_in,
        )
    except SUPABASE_ERRORS as error:
        raise SupabaseStorageError("Could not create a signed storage URL.") from error
    signed_url = response.signedURL or response.signedUrl
    if not signed_url:
        raise SupabaseStorageError("Supabase Storage returned no signed URL.")
    return signed_url


class SupabaseStorage(Storage):
    def get_available_name(self, name, max_length=None):
        _parse_object_name(name)
        if max_length and len(name) > max_length:
            raise SupabaseStorageError("Storage object name exceeds the allowed length.")
        return name

    def _save(self, name, content):
        match, purpose = _parse_object_name(name)
        content_type = getattr(content, "content_type", "")
        maximum = FILE_POLICIES[purpose]["max_bytes"]
        data = _read_bounded(content, maximum)
        _validate_file(content_type, match["extension"], data, purpose)
        try:
            client = _client()
            check_supabase_storage(client)
            client.storage.from_(settings.SUPABASE_STORAGE_BUCKET).upload(
                name,
                data,
                file_options={
                    "content-type": content_type,
                    "cache-control": "3600",
                    "upsert": "false",
                },
            )
        except SUPABASE_ERRORS as error:
            raise SupabaseStorageError("Could not upload the storage object.") from error
        return name

    def _open(self, name, mode="rb"):
        _parse_object_name(name)
        if mode != "rb":
            raise ValueError("Supabase storage objects can only be opened in binary read mode.")
        try:
            data = _client().storage.from_(settings.SUPABASE_STORAGE_BUCKET).download(name)
        except SUPABASE_ERRORS as error:
            raise SupabaseStorageError("Could not download the storage object.") from error
        return ContentFile(data, name=name)

    def delete(self, name):
        _parse_object_name(name)
        try:
            _client().storage.from_(settings.SUPABASE_STORAGE_BUCKET).remove([name])
        except SUPABASE_ERRORS as error:
            raise SupabaseStorageError("Could not delete the storage object.") from error

    def exists(self, name):
        _parse_object_name(name)
        directory, filename = posixpath.split(name)
        try:
            objects = _client().storage.from_(settings.SUPABASE_STORAGE_BUCKET).list(directory)
        except SUPABASE_ERRORS as error:
            raise SupabaseStorageError("Could not inspect the storage object.") from error
        return any(item.get("name") == filename for item in objects)

    def size(self, name):
        _parse_object_name(name)
        directory, filename = posixpath.split(name)
        try:
            objects = _client().storage.from_(settings.SUPABASE_STORAGE_BUCKET).list(directory)
        except SUPABASE_ERRORS as error:
            raise SupabaseStorageError("Could not inspect the storage object.") from error
        for item in objects:
            if item.get("name") == filename:
                metadata = item.get("metadata") or {}
                if "size" in metadata:
                    return int(metadata["size"])
                break
        raise FileNotFoundError(name)

    def url(self, name):
        raise NotImplementedError(
            "Use create_workspace_signed_url after workspace and object authorization."
        )
