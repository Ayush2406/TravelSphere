"""Supabase requests are mocked; no cloud credentials or network are needed."""
from io import BytesIO
from pathlib import Path

import httpx
import pytest
from fastapi import HTTPException, UploadFile
from pydantic import SecretStr, ValidationError
from starlette.datastructures import Headers

from app.config import Settings, settings
from app.utils import file_upload


@pytest.fixture
def cloud(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "STORAGE_BACKEND", "supabase")
    monkeypatch.setattr(settings, "SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setattr(settings, "SUPABASE_STORAGE_BUCKET", "travelsphere-images")
    monkeypatch.setattr(settings, "SUPABASE_STORAGE_KEY", SecretStr("sb_secret_test-only"))
    root = tmp_path / "not-created"
    monkeypatch.setattr(file_upload, "UPLOAD_ROOT", root)
    return root


def image(name="photo.png", content_type="image/png", data=b"image-bytes"):
    return UploadFile(filename=name, file=BytesIO(data), headers=Headers({"content-type": content_type}))


def test_cloud_upload_preserves_bytes_and_returns_public_url(cloud, monkeypatch):
    calls = []
    def upload(url, **kwargs):
        calls.append((url, kwargs))
        return httpx.Response(200, json={"Key": "ignored"})
    monkeypatch.setattr(httpx, "post", upload)
    url = file_upload.save_upload_file(image("../../photo.html"))
    assert url.startswith("https://example.supabase.co/storage/v1/object/public/travelsphere-images/images/")
    assert url.endswith(".png")
    assert len(Path(url).stem) == 32
    assert calls[0][0] == url.replace("/object/public/", "/object/")
    assert calls[0][1] == {
        "content": b"image-bytes", "headers": {"apikey": "sb_secret_test-only", "Content-Type": "image/png", "x-upsert": "false"},
        "timeout": 20.0, "follow_redirects": False,
    }
    assert not cloud.exists()


def test_legacy_service_role_key_uses_bearer(cloud, monkeypatch):
    monkeypatch.setattr(settings, "SUPABASE_STORAGE_KEY", SecretStr("legacy.jwt.key"))
    def upload(url, **kwargs):
        assert kwargs["headers"]["Authorization"] == "Bearer legacy.jwt.key"
        assert kwargs["headers"]["apikey"] == "legacy.jwt.key"
        return httpx.Response(201)
    monkeypatch.setattr(httpx, "post", upload)
    assert file_upload.save_upload_file(image()).startswith("https://")


@pytest.mark.parametrize("failure", [400, 401, 403, 404, 413, 429, 500, 302, "timeout", "network"])
def test_storage_failure_returns_safe_503_without_local_fallback(cloud, monkeypatch, caplog, failure):
    def upload(url, **kwargs):
        if failure == "timeout":
            raise httpx.ReadTimeout("private details sb_secret_test-only")
        if failure == "network":
            raise httpx.ConnectError("private details sb_secret_test-only")
        return httpx.Response(failure, text="private details sb_secret_test-only")
    monkeypatch.setattr(httpx, "post", upload)
    with pytest.raises(HTTPException) as error:
        file_upload.save_upload_file(image())
    assert error.value.status_code == 503
    assert error.value.detail == "image storage unavailable; please try again"
    assert "sb_secret_test-only" not in caplog.text
    assert "private details" not in caplog.text
    assert not cloud.exists()


@pytest.mark.parametrize("name,mime,data", [
    ("", "image/png", b"x"), ("x.svg", "image/svg+xml", b"svg"),
    ("x.png", "image/png", b"x" * (file_upload.MAX_FILE_SIZE_BYTES + 1)),
], ids=["empty-name", "wrong-mime", "oversize"])
def test_invalid_uploads_never_contact_storage(cloud, monkeypatch, name, mime, data):
    def unexpected(*args, **kwargs):
        pytest.fail("invalid upload contacted storage")
    monkeypatch.setattr(httpx, "post", unexpected)
    with pytest.raises(HTTPException) as error:
        file_upload.save_upload_file(image(name, mime, data))
    assert error.value.status_code == 400


def test_local_mode_still_serves_original_url(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "STORAGE_BACKEND", "local")
    monkeypatch.setattr(file_upload, "UPLOAD_ROOT", tmp_path / "images")
    url = file_upload.save_upload_file(image())
    assert url.startswith("/uploads/images/")
    assert (tmp_path / "images" / Path(url).name).read_bytes() == b"image-bytes"


def config(**overrides):
    values = dict(_env_file=None, DATABASE_URL="postgresql+psycopg://unused/unused", JWT_SECRET="test-secret",
                  STORAGE_BACKEND="supabase", SUPABASE_URL="https://example.supabase.co/",
                  SUPABASE_STORAGE_KEY="sb_secret_test-only", SUPABASE_STORAGE_BUCKET="travelsphere-images")
    values.update(overrides)
    return Settings(**values)


def test_cloud_config_trims_url_and_hides_key():
    result = config()
    assert result.SUPABASE_URL == "https://example.supabase.co"
    assert "sb_secret_test-only" not in repr(result)


@pytest.mark.parametrize("overrides", [
    {"SUPABASE_URL": ""}, {"SUPABASE_URL": "http://example.com"},
    {"SUPABASE_URL": "https://example.com/path"}, {"SUPABASE_URL": "https://user:pass@example.com"},
    {"SUPABASE_URL": "https://example.com?key=x"}, {"SUPABASE_STORAGE_KEY": " "},
    {"SUPABASE_STORAGE_BUCKET": "../private"}, {"SUPABASE_STORAGE_BUCKET": ""},
    {"STORAGE_BACKEND": "typo"},
])
def test_invalid_cloud_config_refuses_startup(overrides):
    with pytest.raises(ValidationError):
        config(**overrides)


def test_cloud_upload_endpoint_and_post_profile_urls(cloud, monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)
    calls = []
    def upload(url, **kwargs):
        calls.append(url)
        return httpx.Response(200)
    monkeypatch.setattr(httpx, "post", upload)
    # The backend's own auth remains required; the storage key never reaches clients.
    assert client.post('/api/uploads/images', files={'file': ('x.png', b'png', 'image/png')}).status_code == 401
    assert not calls
    assert client.post('/api/auth/register', json={
        'username': 'cloud_user', 'email': 'cloud@example.com',
        'password': 'testpassword123', 'full_name': 'Cloud User',
    }).status_code == 201
    login = client.post('/api/auth/login', json={'username': 'cloud_user', 'password': 'testpassword123'})
    auth = {'Authorization': f"Bearer {login.json()['access_token']}"}
    result = client.post('/api/uploads/images', headers=auth, files={'file': ('x.png', b'png', 'image/png')})
    assert result.status_code == 201
    url = result.json()['url']
    assert url.startswith('https://example.supabase.co/storage/v1/object/public/')
    assert 'sb_secret' not in result.text
    post = client.post('/api/posts', headers=auth, json={'content': 'Cloud image', 'destination_name': 'Paris', 'image_url': url})
    assert post.status_code == 201
    assert post.json()['image_url'] == url
    profile = client.patch('/api/users/me', headers=auth, json={'profile_picture_url': url})
    assert profile.status_code == 200
    assert profile.json()['profile_picture_url'] == url
    monkeypatch.setattr(httpx, 'post', lambda *args, **kwargs: httpx.Response(403, text='private error'))
    failed = client.post('/api/uploads/images', headers=auth, files={'file': ('x.png', b'png', 'image/png')})
    assert failed.status_code == 503
    assert failed.json() == {'detail': 'image storage unavailable; please try again'}
