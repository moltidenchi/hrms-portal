from django.contrib import messages
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from people.permissions import employee_required, hr_required

from .forms import AnnouncementForm, PolicyDocumentForm
from .models import Announcement, PolicyDocument


def visible_announcements(emp):
    qs = Announcement.objects.select_related("department", "published_by__user")
    if emp.is_hr:
        return qs
    return qs.filter(Q(department__isnull=True) | Q(department=emp.department_id))


@employee_required
def board(request):
    ctx = {
        "announcements": visible_announcements(request.employee)[:50],
        "documents": PolicyDocument.objects.all(),
    }
    if request.employee.is_hr:
        ctx["announcement_form"] = AnnouncementForm()
        ctx["document_form"] = PolicyDocumentForm()
    return render(request, "comms/board.html", ctx)


@hr_required
@require_POST
def post_announcement(request):
    form = AnnouncementForm(request.POST)
    if form.is_valid():
        a = form.save(commit=False)
        a.published_by = request.employee
        a.save()
        messages.success(request, "Announcement published.")
    else:
        messages.error(request, "Please fill in a title and body.")
    return redirect("comms:board")


@hr_required
@require_POST
def delete_announcement(request, pk):
    get_object_or_404(Announcement, pk=pk).delete()
    messages.success(request, "Announcement removed.")
    return redirect("comms:board")


@hr_required
@require_POST
def upload_document(request):
    form = PolicyDocumentForm(request.POST, request.FILES)
    if form.is_valid():
        d = form.save(commit=False)
        d.uploaded_by = request.employee
        d.save()
        messages.success(request, "Document uploaded.")
    else:
        messages.error(request, "; ".join(e for errs in form.errors.values() for e in errs))
    return redirect("comms:board")


@employee_required
def download_document(request, pk):
    doc = get_object_or_404(PolicyDocument, pk=pk)
    try:
        fh = doc.file.open("rb")
    except FileNotFoundError as exc:
        raise Http404("File missing") from exc
    return FileResponse(fh, as_attachment=True, filename=doc.original_filename or doc.file.name.rsplit("/", 1)[-1])
