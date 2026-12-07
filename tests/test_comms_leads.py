import csv
import io

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from comms.models import Announcement, PolicyDocument
from leads.models import Lead
from leads.views import RATE_LIMIT

LEAD = {
    "name": "Demo Prospect",
    "email": "prospect@example.com",
    "company": "Example Co",
    "interest": "DEMO",
    "message": "Hi",
    "consent": "on",
}


def test_hr_publishes_announcement(org, login):
    login(org["hr"]).post(reverse("comms:post_announcement"), {"title": "Holiday", "body": "Office closed"})
    a = Announcement.objects.get()
    assert a.published_by == org["hr"]
    assert "Holiday" in login(org["emp"]).get(reverse("comms:board")).content.decode()


def test_upload_and_download_policy(org, login):
    f = SimpleUploadedFile("leave-policy.txt", b"Synthetic policy text", content_type="text/plain")
    login(org["hr"]).post(reverse("comms:upload_document"), {"title": "Leave policy", "category": "POLICY", "file": f})
    doc = PolicyDocument.objects.get()
    assert doc.original_filename == "leave-policy.txt"
    assert "leave-policy" not in doc.file.name  # stored under a random name
    resp = login(org["emp"]).get(reverse("comms:download_document", args=[doc.pk]))
    assert resp.status_code == 200 and b"".join(resp.streaming_content) == b"Synthetic policy text"
    assert 'filename="leave-policy.txt"' in resp["Content-Disposition"]


def test_upload_rejects_disallowed_extension(org, login):
    f = SimpleUploadedFile("evil.html", b"<script>alert(1)</script>", content_type="text/html")
    login(org["hr"]).post(reverse("comms:upload_document"), {"title": "x", "category": "POLICY", "file": f})
    assert not PolicyDocument.objects.exists()


def test_document_download_requires_login(org, client, login):
    f = SimpleUploadedFile("a.txt", b"x")
    login(org["hr"]).post(reverse("comms:upload_document"), {"title": "A", "category": "POLICY", "file": f})
    resp = client.get(reverse("comms:download_document", args=[PolicyDocument.objects.get().pk]))
    assert resp.status_code == 302


def test_public_lead_capture(client, db):
    resp = client.post(reverse("public_contact"), LEAD)
    assert resp.status_code == 302 and resp.url == reverse("public_contact_thanks")
    lead = Lead.objects.get()
    assert lead.status == Lead.Status.NEW and lead.consent


def test_lead_requires_consent_and_valid_email(client, db):
    resp = client.post(reverse("public_contact"), {**LEAD, "consent": "", "email": "not-an-email"})
    assert resp.status_code == 200
    assert {"consent", "email"} <= set(resp.context["form"].errors)
    assert not Lead.objects.exists()


def test_honeypot_silently_drops_bots(client, db):
    resp = client.post(reverse("public_contact"), {**LEAD, "website": "http://spam.example.com"})
    assert resp.status_code == 302 and not Lead.objects.exists()


def test_lead_rate_limit(client, db):
    for _ in range(RATE_LIMIT):
        client.post(reverse("public_contact"), LEAD)
    assert client.post(reverse("public_contact"), LEAD).status_code == 429
    assert Lead.objects.count() == RATE_LIMIT


def test_hr_updates_lead_status_and_filters(org, login):
    lead = Lead.objects.create(name="Demo Lead", email="l@example.com")
    c = login(org["hr"])
    c.post(reverse("leads:detail", args=[lead.pk]), {"status": "QUALIFIED", "assigned_to": org["hr"].pk, "notes": "n"})
    lead.refresh_from_db()
    assert lead.status == Lead.Status.QUALIFIED and lead.assigned_to == org["hr"]
    assert list(c.get(reverse("leads:list") + "?status=QUALIFIED").context["leads"]) == [lead]
    assert list(c.get(reverse("leads:list") + "?status=NEW").context["leads"]) == []


def test_lead_csv_escapes_formula_injection(org, login):
    Lead.objects.create(name='=HYPERLINK("http://x")', email="l@example.com", company="@SUM(A1)")
    body = login(org["hr"]).get(reverse("leads:export")).content.decode()
    row = list(csv.reader(io.StringIO(body)))[1]
    assert row[1].startswith("'=") and row[4].startswith("'@")
