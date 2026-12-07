"""Server-side role-based access: each role sees only what it should."""

import datetime as dt

import pytest
from django.urls import reverse

from comms.models import Announcement
from leads.models import Lead
from leave.models import LeaveRequest
from payroll.models import compute_payslip
from people.models import Role
from people.permissions import visible_employees

HR_ONLY = [
    "people:create",
    "payroll:run",
    "reports:mis",
    "leads:list",
    "leads:export",
]
MANAGER_OR_HR = ["leave:approvals", "leave:calendar", "attendance:team"]
EVERYONE = [
    "dashboard",
    "people:directory",
    "people:edit_my_contact",
    "leave:mine",
    "attendance:mine",
    "payroll:mine",
    "performance:overview",
    "comms:board",
]


@pytest.mark.parametrize("role", ["admin", "hr", "mgr", "emp"])
@pytest.mark.parametrize("name", HR_ONLY + MANAGER_OR_HR + EVERYONE)
def test_page_access_matrix(org, login, role, name):
    resp = login(org[role]).get(reverse(name))
    if name in HR_ONLY:
        expected = 200 if role in ("admin", "hr") else 403
    elif name in MANAGER_OR_HR:
        expected = 200 if role != "emp" else 403
    else:
        expected = 200
    assert resp.status_code == expected


@pytest.mark.parametrize("name", EVERYONE + HR_ONLY)
def test_anonymous_is_redirected_to_login(client, db, name):
    resp = client.get(reverse(name))
    assert resp.status_code == 302 and reverse("login") in resp.url


@pytest.mark.parametrize("report", ["headcount", "leave", "attendance", "payroll"])
@pytest.mark.parametrize("role,expected", [("hr", 200), ("admin", 200), ("mgr", 403), ("emp", 403)])
def test_csv_exports_hr_only(org, login, report, role, expected):
    assert login(org[role]).get(reverse("reports:export", args=[report])).status_code == expected


def test_visible_employees_scopes(org):
    assert set(visible_employees(org["hr"])) == set(org.values())
    assert set(visible_employees(org["mgr"])) == {org["mgr"], org["emp"]}
    assert set(visible_employees(org["emp"])) == {org["emp"]}


@pytest.mark.parametrize(
    "viewer,target,expected",
    [
        ("emp", "emp", 200),
        ("emp", "other", 403),
        ("emp", "mgr", 403),
        ("mgr", "emp", 200),
        ("mgr", "other", 403),
        ("mgr2", "other", 200),
        ("hr", "other", 200),
        ("admin", "emp", 200),
    ],
)
def test_employee_record_object_permissions(org, login, viewer, target, expected):
    assert login(org[viewer]).get(reverse("people:detail", args=[org[target].pk])).status_code == expected


def test_salary_shown_to_self_and_hr_but_not_manager(org, login):
    url = reverse("people:detail", args=[org["emp"].pk])
    assert "Salary structure" in login(org["emp"]).get(url).content.decode()
    assert "Salary structure (monthly)" in login(org["hr"]).get(url).content.decode()
    assert "Salary structure (monthly)" not in login(org["mgr"]).get(url).content.decode()


def test_directory_hides_record_links_for_non_visible(org, login):
    html = login(org["emp"]).get(reverse("people:directory")).content.decode()
    assert reverse("people:detail", args=[org["emp"].pk]) in html
    assert reverse("people:detail", args=[org["other"].pk]) not in html


def test_payslips_only_visible_to_owner_and_hr(org, login):
    p = compute_payslip(org["emp"].salary_structure, 2026, 3)
    for name in ("payroll:detail", "payroll:pdf"):
        url = reverse(name, args=[p.pk])
        assert login(org["emp"]).get(url).status_code == 200
        assert login(org["hr"]).get(url).status_code == 200
        assert login(org["mgr"]).get(url).status_code == 403  # even the manager can't see pay
        assert login(org["other"]).get(url).status_code == 403


def test_my_payslips_lists_only_own(org, login):
    compute_payslip(org["emp"].salary_structure, 2026, 3)
    compute_payslip(org["other"].salary_structure, 2026, 3)
    resp = login(org["emp"]).get(reverse("payroll:mine"))
    assert [p.employee for p in resp.context["payslips"]] == [org["emp"]]


def test_leave_approvals_list_is_team_scoped(org, login, leave_types):
    mine = LeaveRequest.objects.create(
        employee=org["emp"],
        leave_type=leave_types["CL"],
        start_date=dt.date(2026, 3, 2),
        end_date=dt.date(2026, 3, 2),
        days=1,
        reason="x",
    )
    LeaveRequest.objects.create(
        employee=org["other"],
        leave_type=leave_types["CL"],
        start_date=dt.date(2026, 3, 2),
        end_date=dt.date(2026, 3, 2),
        days=1,
        reason="x",
    )
    reqs = list(login(org["mgr"]).get(reverse("leave:approvals")).context["requests"])
    assert reqs == [mine]
    assert len(list(login(org["hr"]).get(reverse("leave:approvals")).context["requests"])) == 2


def test_manager_cannot_decide_other_teams_leave(org, login, leave_types):
    lr = LeaveRequest.objects.create(
        employee=org["other"],
        leave_type=leave_types["CL"],
        start_date=dt.date(2026, 3, 2),
        end_date=dt.date(2026, 3, 2),
        days=1,
        reason="x",
    )
    resp = login(org["mgr"]).post(reverse("leave:decide", args=[lr.pk]), {"decision": "approve"})
    assert resp.status_code == 403
    lr.refresh_from_db()
    assert lr.status == LeaveRequest.Status.PENDING


def test_hr_cannot_approve_own_leave(org, login, leave_types):
    lr = LeaveRequest.objects.create(
        employee=org["hr"],
        leave_type=leave_types["CL"],
        start_date=dt.date(2026, 3, 2),
        end_date=dt.date(2026, 3, 2),
        days=1,
        reason="x",
    )
    assert login(org["hr"]).post(reverse("leave:decide", args=[lr.pk]), {"decision": "approve"}).status_code == 403


def test_employee_cannot_cancel_someone_elses_leave(org, login, leave_types):
    lr = LeaveRequest.objects.create(
        employee=org["other"],
        leave_type=leave_types["CL"],
        start_date=dt.date(2026, 3, 2),
        end_date=dt.date(2026, 3, 2),
        days=1,
        reason="x",
    )
    assert login(org["emp"]).post(reverse("leave:cancel", args=[lr.pk])).status_code == 404


def test_manager_manual_attendance_limited_to_team(org, login):
    c = login(org["mgr"])
    data = {"employee": org["other"].pk, "date": "2026-03-02", "check_in": "09:00", "check_out": "17:00"}
    resp = c.post(reverse("attendance:team"), data)
    assert resp.status_code == 200 and "employee" in resp.context["form"].errors
    assert not org["other"].attendance.exists()


def test_only_admin_can_change_roles(org, login):
    url = reverse("people:edit", args=[org["emp"].pk])
    base = {
        "first_name": "Test",
        "last_name": "Person",
        "email": "emp@example.com",
        "username": "emp",
        "employee_code": org["emp"].employee_code,
        "department": org["emp"].department_id,
        "designation": "Tester",
        "employment_type": "FULL_TIME",
        "status": "ACTIVE",
        "date_of_joining": "2024-01-01",
        "role": Role.ADMIN,
    }
    login(org["hr"]).post(url, base)
    org["emp"].refresh_from_db()
    assert org["emp"].role == Role.EMPLOYEE  # disabled field ignored for HR
    login(org["admin"]).post(url, base)
    org["emp"].refresh_from_db()
    assert org["emp"].role == Role.ADMIN
    assert org["emp"].user.is_staff


def test_hr_cannot_edit_admin_account(org, login):
    assert login(org["hr"]).get(reverse("people:edit", args=[org["admin"].pk])).status_code == 403


def test_review_visibility(org, login):
    from performance.models import Review, ReviewCycle

    cycle = ReviewCycle.objects.create(name="C", start_date=dt.date(2026, 1, 1), end_date=dt.date(2026, 6, 30))
    r = Review.objects.create(cycle=cycle, employee=org["emp"], reviewer=org["mgr"])
    url = reverse("performance:detail", args=[r.pk])
    assert login(org["emp"]).get(url).status_code == 200
    assert login(org["mgr"]).get(url).status_code == 200
    assert login(org["hr"]).get(url).status_code == 200
    assert login(org["other"]).get(url).status_code == 403
    assert login(org["mgr2"]).get(url).status_code == 403


def test_department_announcements_scoped(org, login):
    Announcement.objects.create(title="Company", body="b")
    Announcement.objects.create(title="SalesOnly", body="b", department=org["other"].department)
    titles = {a.title for a in login(org["emp"]).get(reverse("comms:board")).context["announcements"]}
    assert titles == {"Company"}
    titles = {a.title for a in login(org["other"]).get(reverse("comms:board")).context["announcements"]}
    assert titles == {"Company", "SalesOnly"}


@pytest.mark.parametrize("role", ["mgr", "emp"])
def test_non_hr_cannot_post_or_delete_announcements_or_touch_leads(org, login, role):
    c = login(org[role])
    a = Announcement.objects.create(title="A", body="b")
    lead = Lead.objects.create(name="Demo Lead", email="l@example.com")
    assert c.post(reverse("comms:post_announcement"), {"title": "x", "body": "y"}).status_code == 403
    assert c.post(reverse("comms:delete_announcement", args=[a.pk])).status_code == 403
    assert c.get(reverse("leads:detail", args=[lead.pk])).status_code == 403
    assert c.post(reverse("leads:detail", args=[lead.pk]), {"status": "LOST"}).status_code == 403


def test_user_without_employee_profile_gets_403(db, client, django_user_model):
    django_user_model.objects.create_user(username="orphan", password="Test-Pass-2026!")
    client.login(username="orphan", password="Test-Pass-2026!")
    assert client.get(reverse("dashboard")).status_code == 403
