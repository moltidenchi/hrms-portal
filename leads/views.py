from django.contrib import messages
from django.core.cache import cache
from django.db.models import Count
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from people.permissions import hr_required
from reports.exports import csv_response

from .forms import LeadUpdateForm, PublicLeadForm
from .models import Lead

RATE_LIMIT = 5  # submissions per IP per hour


def _client_ip(request) -> str:
    return request.META.get("REMOTE_ADDR", "unknown")


def capture(request):
    """Public, unauthenticated lead capture form (CSRF-protected, honeypot, per-IP rate limit)."""
    form = PublicLeadForm(request.POST or None)
    if request.method == "POST":
        key = f"lead-rate:{_client_ip(request)}"
        attempts = cache.get(key, 0)
        if attempts >= RATE_LIMIT:
            return HttpResponse("Too many submissions. Please try again later.", status=429)
        cache.set(key, attempts + 1, 3600)
        if form.is_valid():
            if not form.is_spam():
                form.save()
            return redirect("public_contact_thanks")
    return render(request, "leads/capture.html", {"form": form})


def thanks(request):
    return render(request, "leads/thanks.html")


@hr_required
def lead_list(request):
    qs = Lead.objects.select_related("assigned_to__user")
    status = request.GET.get("status", "")
    if status in Lead.Status.values:
        qs = qs.filter(status=status)
    counts = dict(Lead.objects.values_list("status").annotate(n=Count("id")))
    return render(
        request,
        "leads/list.html",
        {"leads": qs[:500], "status": status, "statuses": Lead.Status.choices, "counts": counts},
    )


@hr_required
def lead_detail(request, pk):
    lead = get_object_or_404(Lead, pk=pk)
    form = LeadUpdateForm(request.POST or None, instance=lead)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Lead updated.")
        return redirect("leads:list")
    return render(request, "leads/detail.html", {"lead": lead, "form": form})


@hr_required
def export_csv(request):
    rows = (
        [
            lead.created_at.date().isoformat(),
            lead.name,
            lead.email,
            lead.phone,
            lead.company,
            lead.get_interest_display(),
            lead.get_status_display(),
            lead.assigned_to.full_name if lead.assigned_to else "",
        ]
        for lead in Lead.objects.select_related("assigned_to__user")
    )
    return csv_response(
        "leads.csv", ["created", "name", "email", "phone", "company", "interest", "status", "assigned_to"], rows
    )
