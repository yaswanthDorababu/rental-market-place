import pytest
from django.test import Client

from accounts.models import User


@pytest.mark.django_db
def test_account_admin_add_form_uses_email_identity():
    admin = User.objects.create_superuser(
        "admin@example.com",
        password="Strong-Admin-Password-2026!",
    )
    client = Client()
    client.force_login(admin)

    response = client.get("/admin/accounts/user/add/")

    assert response.status_code == 200
    assert b'name="email"' in response.content
    assert b'name="username"' not in response.content
