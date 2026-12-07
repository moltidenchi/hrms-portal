"""Populate the database with SYNTHETIC demo data (fake names, example.com emails).

Usage: uv run python manage.py seed_demo [--reset]
Refuses to run with DEBUG off unless --force is given, because it creates
accounts with a published demo password.
"""

import datetime as dt
import os
import random
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from attendance.models import AttendanceRecord
from comms.models import Announcement, PolicyDocument
from leads.models import Lead
from leave.models import LeaveRequest, LeaveType, days_taken, working_days
from payroll.models import Payslip, SalaryStructure, compute_payslip
from people.models import Department, Employee, Role
from performance.models import Review, ReviewCycle

User = get_user_model()
DEFAULT_DEMO_PASSWORD = "Demo-Pass-2026"  # noqa: S105 - documented demo credential, synthetic data only

DEPARTMENTS = [
    ("Engineering", "ENG"),
    ("Sales", "SAL"),
    ("Operations", "OPS"),
    ("Finance", "FIN"),
    ("Human Resources", "HR"),
]
DESIGNATIONS = {
    "ENG": ["Software Engineer", "Senior Software Engineer", "QA Engineer", "DevOps Engineer"],
    "SAL": ["Account Executive", "Sales Associate", "Business Development Rep"],
    "OPS": ["Operations Associate", "Field Technician", "Warehouse Supervisor"],
    "FIN": ["Accountant", "Financial Analyst"],
    "HR": ["HR Executive", "Recruiter"],
}
POLICIES = [
    ("Leave Policy 2026", "POLICY", "Entitlements, approval flow and carry-forward rules."),
    ("Attendance & Working Hours", "POLICY", "Core hours, check-in rules and supervisor marking."),
    ("Code of Conduct", "HANDBOOK", "Expected behaviour at work."),
    ("Reimbursement Claim Form", "FORM", "Template for travel and expense claims."),
]


class Command(BaseCommand):
    help = "Seed synthetic demo data for the HRMS portal."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete existing HR data first.")
        parser.add_argument("--force", action="store_true", help="Allow running with DEBUG off.")
        parser.add_argument("--seed", type=int, default=42)

    def handle(self, *args, reset=False, force=False, seed=42, **options):
        if not settings.DEBUG and not force:
            raise CommandError("Refusing to seed demo accounts with DEBUG off. Use --force for a demo deployment.")
        if Employee.objects.exists() and not reset:
            raise CommandError("Data already exists. Re-run with --reset to wipe and reseed.")
        self.rng = random.Random(seed)
        self.password = os.environ.get("HRMS_DEMO_PASSWORD", DEFAULT_DEMO_PASSWORD)
        self.today = timezone.localdate()
        with transaction.atomic():
            if reset:
                self._reset()
            self._people()
            self._leave()
            self._attendance()
            self._payroll()
            self._performance()
            self._comms()
            self._leads()
        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {Employee.objects.count()} employees. Log in as admin / hr / manager1 / emp01 "
                f"with the demo password."
            )
        )

    # -- helpers -----------------------------------------------------------
    def _reset(self):
        for model in (
            Lead,
            PolicyDocument,
            Announcement,
            Review,
            ReviewCycle,
            Payslip,
            SalaryStructure,
            AttendanceRecord,
            LeaveRequest,
            LeaveType,
            Employee,
            Department,
        ):
            if model is PolicyDocument:
                for d in PolicyDocument.objects.all():
                    d.file.delete(save=False)
            model.objects.all().delete()
        User.objects.filter(email__endswith="@example.com").delete()

    def _user(self, username, first, last):
        user = User.objects.create(username=username, first_name=first, last_name=last, email=f"{username}@example.com")
        user.set_password(self.password)
        user.save()
        return user

    def _emp(self, username, first, last, role, dept, designation, manager, code):
        joined = self.today - dt.timedelta(days=self.rng.randint(30, 2200))
        return Employee.objects.create(
            user=self._user(username, first, last),
            employee_code=code,
            role=role,
            department=dept,
            designation=designation,
            manager=manager,
            employment_type=self.rng.choices(list(Employee.EmploymentType.values), weights=[80, 5, 10, 5])[0]
            if role == Role.EMPLOYEE
            else Employee.EmploymentType.FULL_TIME,
            date_of_joining=joined,
            date_of_birth=dt.date(self.rng.randint(1975, 2002), self.rng.randint(1, 12), self.rng.randint(1, 28)),
            phone=f"+91 90000 {self.rng.randint(10000, 99999)}",
            address=f"{self.rng.randint(1, 200)} Demo Street, Sample City",
            emergency_contact_name="Demo Contact",
            emergency_contact_phone=f"+91 90000 {self.rng.randint(10000, 99999)}",
            bank_account_last4=f"{self.rng.randint(0, 9999):04d}",
        )

    # -- sections ----------------------------------------------------------
    def _people(self):
        depts = {code: Department.objects.create(name=name, code=code) for name, code in DEPARTMENTS}
        self.admin = self._emp("admin", "Demo", "Admin", Role.ADMIN, depts["HR"], "System Administrator", None, "DC000")
        self.admin.user.is_staff = True
        self.admin.user.is_superuser = True
        self.admin.user.save()
        self.hr = self._emp("hr", "Demo", "HR Lead", Role.HR, depts["HR"], "HR Manager", self.admin, "DC001")
        self.managers = []
        for i, code in enumerate(["ENG", "SAL", "OPS"], start=1):
            self.managers.append(
                self._emp(
                    f"manager{i}",
                    "Demo",
                    f"Manager {i:02d}",
                    Role.MANAGER,
                    depts[code],
                    f"{depts[code].name} Manager",
                    self.hr,
                    f"DC00{i + 1}",
                )
            )
        team_of = {
            "ENG": self.managers[0],
            "SAL": self.managers[1],
            "OPS": self.managers[2],
            "FIN": self.managers[2],
            "HR": self.hr,
        }
        plan = ["ENG"] * 9 + ["SAL"] * 6 + ["OPS"] * 6 + ["FIN"] * 2 + ["HR"] * 1
        self.employees = []
        for n, code in enumerate(plan, start=1):
            self.employees.append(
                self._emp(
                    f"emp{n:02d}",
                    "Demo",
                    f"Employee {n:02d}",
                    Role.EMPLOYEE,
                    depts[code],
                    self.rng.choice(DESIGNATIONS[code]),
                    team_of[code],
                    f"DC1{n:02d}",
                )
            )
        self.everyone = [self.admin, self.hr, *self.managers, *self.employees]

    def _leave(self):
        self.types = {
            "CL": LeaveType.objects.create(name="Casual Leave", code="CL", annual_quota=Decimal(12)),
            "SL": LeaveType.objects.create(name="Sick Leave", code="SL", annual_quota=Decimal(10)),
            "EL": LeaveType.objects.create(name="Earned Leave", code="EL", annual_quota=Decimal(15)),
            "LWP": LeaveType.objects.create(name="Leave Without Pay", code="LWP", annual_quota=0, is_paid=False),
        }
        reasons = ["Family function", "Feeling unwell", "Personal errand", "Vacation", "Medical appointment"]
        year_start = dt.date(self.today.year, 1, 1)
        for emp in self.everyone[1:]:
            approver = emp.manager or self.hr
            for _ in range(self.rng.randint(1, 4)):
                start = year_start + dt.timedelta(days=self.rng.randint(0, max((self.today - year_start).days - 5, 1)))
                end = start + dt.timedelta(days=self.rng.randint(0, 3))
                if end.year != start.year or working_days(start, end) == 0:
                    continue
                if LeaveRequest.objects.filter(employee=emp, start_date__lte=end, end_date__gte=start).exists():
                    continue
                lt = self.types[self.rng.choices(["CL", "SL", "EL", "LWP"], weights=[40, 30, 25, 5])[0]]
                if lt.is_paid and days_taken(emp, lt, start.year) + working_days(start, end) > lt.annual_quota:
                    continue
                status = self.rng.choices(
                    [LeaveRequest.Status.APPROVED, LeaveRequest.Status.REJECTED], weights=[85, 15]
                )[0]
                LeaveRequest.objects.create(
                    employee=emp,
                    leave_type=lt,
                    start_date=start,
                    end_date=end,
                    days=working_days(start, end),
                    reason=self.rng.choice(reasons),
                    status=status,
                    decided_by=approver,
                    decided_at=timezone.now(),
                    decision_note="" if status == LeaveRequest.Status.APPROVED else "Team coverage needed",
                )
        # Upcoming pending requests to approve in the demo.
        for emp in self.rng.sample(self.employees, 7):
            start = self.today + dt.timedelta(days=self.rng.randint(3, 20))
            while start.weekday() >= 5:
                start += dt.timedelta(days=1)
            end = start + dt.timedelta(days=self.rng.randint(0, 2))
            if end.year != start.year:
                continue
            LeaveRequest.objects.create(
                employee=emp,
                leave_type=self.types[self.rng.choice(["CL", "EL", "SL"])],
                start_date=start,
                end_date=end,
                days=working_days(start, end),
                reason=self.rng.choice(reasons),
            )

    def _attendance(self):
        tz = timezone.get_current_timezone()
        now = timezone.now()
        on_leave = {
            (lr.employee_id, lr.start_date + dt.timedelta(days=i))
            for lr in LeaveRequest.objects.filter(status=LeaveRequest.Status.APPROVED)
            for i in range((lr.end_date - lr.start_date).days + 1)
        }
        records = []
        for offset in range(45, -1, -1):
            day = self.today - dt.timedelta(days=offset)
            if day.weekday() >= 5:
                continue
            for emp in self.everyone:
                if (emp.pk, day) in on_leave or self.rng.random() < 0.06:
                    continue
                cin = timezone.make_aware(dt.datetime.combine(day, dt.time(8, 40)), tz) + dt.timedelta(
                    minutes=self.rng.randint(0, 80)
                )
                if cin > now:
                    continue
                cout = cin + dt.timedelta(hours=8, minutes=self.rng.randint(15, 100))
                manual = emp.designation in ("Field Technician", "Warehouse Supervisor") and emp.manager
                records.append(
                    AttendanceRecord(
                        employee=emp,
                        date=day,
                        check_in=cin,
                        check_out=cout if cout <= now else None,
                        source=AttendanceRecord.Source.MANUAL if manual else AttendanceRecord.Source.SELF,
                        marked_by=emp.manager if manual else None,
                        note="Marked on site by supervisor" if manual else "",
                    )
                )
        AttendanceRecord.objects.bulk_create(records)

    def _payroll(self):
        for emp in self.everyone:
            if emp.role == Role.ADMIN:
                base = 120000
            elif emp.role == Role.HR:
                base = 85000
            elif emp.role == Role.MANAGER:
                base = self.rng.randint(90, 130) * 1000
            else:
                base = self.rng.randint(30, 95) * 1000
            basic = Decimal(base) * Decimal("0.5")
            SalaryStructure.objects.create(
                employee=emp,
                basic=basic,
                hra=basic * Decimal("0.4"),
                special_allowance=basic * Decimal("0.5"),
                other_allowance=Decimal(base) - basic * Decimal("1.9"),
                pf_percent=Decimal("12.00"),
                professional_tax=Decimal("200.00"),
                tds_monthly=(Decimal(base) * Decimal("0.08")).quantize(Decimal(1)),
                effective_from=emp.date_of_joining,
            )
        y, m = self.today.year, self.today.month
        periods = []
        for _ in range(6):
            m -= 1
            if m == 0:
                y, m = y - 1, 12
            periods.append((y, m))
        for y, m in reversed(periods):
            for s in SalaryStructure.objects.select_related("employee"):
                compute_payslip(s, y, m, self.hr)

    def _performance(self):
        prev = ReviewCycle.objects.create(
            name=f"H1 {self.today.year}",
            start_date=dt.date(self.today.year, 1, 1),
            end_date=dt.date(self.today.year, 6, 30),
            status=ReviewCycle.Status.CLOSED,
            created_by=self.hr,
        )
        cur = ReviewCycle.objects.create(
            name=f"H2 {self.today.year}",
            start_date=dt.date(self.today.year, 7, 1),
            end_date=dt.date(self.today.year, 12, 31),
            created_by=self.hr,
        )
        comments = [
            "Delivered key milestones on time.",
            "Strong collaboration with the team.",
            "Needs to improve documentation.",
            "Took ownership of customer escalations.",
        ]
        for emp in self.everyone:
            if not emp.manager:
                continue
            r1 = self.rng.choices([2, 3, 3, 4, 4, 5], k=2)
            Review.objects.create(
                cycle=prev,
                employee=emp,
                reviewer=emp.manager,
                stage=Review.Stage.DONE,
                goals="Quarterly goals agreed with manager.",
                self_rating=r1[0],
                self_comments=self.rng.choice(comments),
                manager_rating=r1[1],
                manager_comments=self.rng.choice(comments),
                self_submitted_at=timezone.now(),
                manager_submitted_at=timezone.now(),
            )
            stage = self.rng.choices(list(Review.Stage.values), weights=[40, 35, 25])[0]
            r = Review(cycle=cur, employee=emp, reviewer=emp.manager, stage=stage, goals="H2 goals agreed.")
            if stage in (Review.Stage.MANAGER, Review.Stage.DONE):
                r.self_rating, r.self_comments, r.self_submitted_at = (
                    self.rng.randint(3, 5),
                    self.rng.choice(comments),
                    timezone.now(),
                )
            if stage == Review.Stage.DONE:
                r.manager_rating, r.manager_comments, r.manager_submitted_at = (
                    self.rng.randint(2, 5),
                    self.rng.choice(comments),
                    timezone.now(),
                )
            r.save()
        # Make sure the demo employee and manager have something to do.
        Review.objects.filter(cycle=cur, employee__user__username="emp01").update(
            stage=Review.Stage.SELF, self_rating=None, self_comments="", manager_rating=None, manager_comments=""
        )

    def _comms(self):
        eng = Department.objects.get(code="ENG")
        items = [
            (
                "Office closed for the year-end holiday",
                "The office will be closed on the last working day of December. Please plan leave accordingly.",
                None,
                True,
            ),
            (
                f"H2 {self.today.year} performance reviews are open",
                "Submit your self review by the end of the month. Managers complete their reviews after that.",
                None,
                False,
            ),
            (
                "New attendance check-in rules",
                "Use the portal to check in by 09:30. Field staff are marked by their supervisor.",
                None,
                False,
            ),
            ("Engineering all-hands on Friday", "Demo agenda: roadmap, on-call rota, Q&A.", eng, False),
        ]
        for title, body, dept, pinned in items:
            Announcement.objects.create(title=title, body=body, department=dept, pinned=pinned, published_by=self.hr)
        for title, cat, desc in POLICIES:
            text = (
                f"{title}\n\n{desc}\n\nThis is a synthetic sample document created for the HRMS demo. "
                "It does not describe any real organisation.\n"
            )
            doc = PolicyDocument(
                title=title,
                category=cat,
                description=desc,
                uploaded_by=self.hr,
                original_filename=f"{title.lower().replace(' ', '-').replace('&', 'and')}.txt",
            )
            doc.file.save(doc.original_filename, ContentFile(text.encode()), save=False)
            doc.save()

    def _leads(self):
        companies = [
            "Example Traders",
            "Sample Logistics",
            "Demo Retail",
            "Placeholder Foods",
            "Test Clinics",
            "Acme Example",
            "Mock Motors",
            "Specimen Labs",
            "Dummy Textiles",
            "Prototype Media",
            "Sample Schools",
            "Example Hotels",
        ]
        statuses = list(Lead.Status.values)
        for i, company in enumerate(companies, start=1):
            lead = Lead.objects.create(
                name=f"Demo Lead {i:02d}",
                email=f"lead{i:02d}@example.com",
                company=company,
                phone=f"+91 90000 {self.rng.randint(10000, 99999)}",
                interest=self.rng.choice(list(Lead.Interest.values)),
                message="We are evaluating an HRMS for about 50-200 staff.",
                consent=True,
                status=self.rng.choice(statuses),
                assigned_to=self.rng.choice([self.hr, None]),
            )
            Lead.objects.filter(pk=lead.pk).update(
                created_at=timezone.now() - dt.timedelta(days=self.rng.randint(0, 40))
            )
