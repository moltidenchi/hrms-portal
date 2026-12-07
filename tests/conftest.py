import datetime as dt
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client

from leave.models import LeaveType
from payroll.models import SalaryStructure
from people.models import Department, Employee, Role

PASSWORD = "Test-Pass-2026!"


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def make_employee(db):
    counter = {"n": 0}

    def _make(role=Role.EMPLOYEE, manager=None, dept=None, username=None, **extra):
        counter["n"] += 1
        n = counter["n"]
        dept = dept or Department.objects.get_or_create(name="Engineering", code="ENG")[0]
        username = username or f"user{n}"
        user = get_user_model().objects.create_user(
            username=username,
            password=PASSWORD,
            email=f"{username}@example.com",
            first_name="Test",
            last_name=f"Person {n:02d}",
        )
        return Employee.objects.create(
            user=user,
            employee_code=f"T{n:03d}",
            role=role,
            department=dept,
            designation="Tester",
            manager=manager,
            date_of_joining=dt.date(2024, 1, 1),
            **extra,
        )

    return _make


@pytest.fixture
def org(make_employee):
    """A small org: admin, HR, two managers with one report each, plus an unrelated employee."""
    admin = make_employee(Role.ADMIN, username="admin")
    hr = make_employee(Role.HR, manager=admin, username="hr")
    sales = Department.objects.create(name="Sales", code="SAL")
    mgr = make_employee(Role.MANAGER, manager=hr, username="mgr")
    mgr2 = make_employee(Role.MANAGER, manager=hr, dept=sales, username="mgr2")
    emp = make_employee(manager=mgr, username="emp")
    other = make_employee(manager=mgr2, dept=sales, username="other")
    for e in (admin, hr, mgr, mgr2, emp, other):
        SalaryStructure.objects.create(
            employee=e,
            basic=Decimal("30000"),
            hra=Decimal("12000"),
            special_allowance=Decimal("6000"),
            other_allowance=Decimal("2000"),
            pf_percent=Decimal("12"),
            professional_tax=Decimal("200"),
            tds_monthly=Decimal("1500"),
            effective_from=dt.date(2024, 1, 1),
        )
    return {"admin": admin, "hr": hr, "mgr": mgr, "mgr2": mgr2, "emp": emp, "other": other}


@pytest.fixture
def leave_types(db):
    return {
        "CL": LeaveType.objects.create(name="Casual Leave", code="CL", annual_quota=Decimal("5")),
        "LWP": LeaveType.objects.create(name="Leave Without Pay", code="LWP", annual_quota=0, is_paid=False),
    }


@pytest.fixture
def login():
    def _login(employee) -> Client:
        c = Client()
        assert c.login(username=employee.user.username, password=PASSWORD)
        return c

    return _login
