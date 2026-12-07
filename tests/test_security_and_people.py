import os
import subprocess
import sys
from pathlib import Path

import pytest
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, override_settings
from django.urls import reverse

from people.models import Employee

ROOT = Path(__file__).resolve().parent.parent


def _import_settings(env):
    clean = {k: v for k, v in os.environ.items() if not k.startswith("DJANGO_")}
    return subprocess.run(
        [sys.executable, "-c", "import config.settings as s; print(s.DEBUG)"],
        cwd=ROOT,
        env={**clean, **env},
        capture_output=True,
        text=True,
        check=False,
    )


def test_debug_off_by_default_and_secret_required():
    r = _import_settings({})
    assert r.returncode != 0 and "DJANGO_SECRET_KEY" in r.stderr
    r = _import_settings({"DJANGO_SECRET_KEY": "x" * 50})
    assert r.returncode == 0 and r.stdout.strip() == "False"


def test_test_settings_run_with_debug_off():
    assert settings.DEBUG is False


def test_csrf_enforced_on_posts(org):
    c = Client(enforce_csrf_checks=True)
    c.login(username="emp", password="Test-Pass-2026!")
    assert c.post(reverse("attendance:check"), {"action": "check_in"}).status_code == 403
    assert Client(enforce_csrf_checks=True).post(reverse("public_contact"), {}).status_code == 403


def test_login_and_logout(org, client):
    resp = client.post(reverse("login"), {"username": "emp", "password": "Test-Pass-2026!"})
    assert resp.status_code == 302 and resp.url == reverse("dashboard")
    assert client.post(reverse("logout")).status_code == 302
    assert client.get(reverse("dashboard")).status_code == 302


def test_security_headers(org, login):
    resp = login(org["emp"]).get(reverse("dashboard"))
    assert resp["X-Frame-Options"] == "DENY"
    assert resp["X-Content-Type-Options"] == "nosniff"


def test_hr_creates_employee_with_password_validation(org, login):
    data = {
        "first_name": "Demo",
        "last_name": "Employee 99",
        "email": "emp99@example.com",
        "username": "emp99",
        "employee_code": "DC199",
        "department": org["emp"].department_id,
        "designation": "Analyst",
        "manager": org["mgr"].pk,
        "employment_type": "FULL_TIME",
        "status": "ACTIVE",
        "date_of_joining": "2026-01-05",
        "password": "123",
    }
    c = login(org["hr"])
    resp = c.post(reverse("people:create"), data)
    assert resp.status_code == 200 and "password" in resp.context["form"].errors
    resp = c.post(reverse("people:create"), {**data, "password": "Long-Enough-Pass-77"})
    assert resp.status_code == 302
    emp = Employee.objects.get(employee_code="DC199")
    assert emp.manager == org["mgr"] and emp.role == "EMPLOYEE" and not emp.user.is_staff
    assert emp.user.check_password("Long-Enough-Pass-77")


def test_duplicate_username_rejected(org, login):
    resp = login(org["hr"]).post(
        reverse("people:create"), {"username": "EMP", "first_name": "a", "last_name": "b", "email": "x@example.com"}
    )
    assert "username" in resp.context["form"].errors


def test_employee_updates_own_contact_only(org, login):
    c = login(org["emp"])
    c.post(reverse("people:edit_my_contact"), {"phone": "+91 90000 11111", "address": "1 Demo Road", "role": "ADMIN"})
    org["emp"].refresh_from_db()
    assert org["emp"].phone == "+91 90000 11111" and org["emp"].role == "EMPLOYEE"


def test_directory_search_and_filter(org, login):
    c = login(org["emp"])
    assert len(c.get(reverse("people:directory") + "?q=T005").context["page"]) == 1
    sales = org["other"].department_id
    assert {e.pk for e in c.get(reverse("people:directory") + f"?department={sales}").context["page"]} == {
        org["mgr2"].pk,
        org["other"].pk,
    }


@override_settings(DEBUG=False)
def test_seed_refuses_without_debug(db):
    with pytest.raises(CommandError):
        call_command("seed_demo")


@override_settings(DEBUG=True)
def test_seed_generates_synthetic_data(db):
    call_command("seed_demo")
    assert Employee.objects.count() == 29
    assert not Employee.objects.exclude(user__email__endswith="@example.com").exists()
    assert all(e.full_name.startswith("Demo") for e in Employee.objects.select_related("user"))
    with pytest.raises(CommandError):
        call_command("seed_demo")  # no accidental double seed
    call_command("seed_demo", reset=True)
    assert Employee.objects.count() == 29
    c = Client()
    assert c.login(username="manager1", password="Demo-Pass-2026")
    assert c.get(reverse("dashboard")).status_code == 200


def test_login_throttle(org, client):
    from people.auth import MAX_FAILURES

    for _ in range(MAX_FAILURES):
        assert client.post(reverse("login"), {"username": "emp", "password": "wrong"}).status_code == 200
    resp = client.post(reverse("login"), {"username": "emp", "password": "Test-Pass-2026!"})
    assert resp.status_code == 429
