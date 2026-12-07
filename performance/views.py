from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from people.models import Employee
from people.permissions import employee_required, hr_required

from .forms import CycleForm, ManagerReviewForm, SelfReviewForm
from .models import Review, ReviewCycle


def _can_view(viewer: Employee, review: Review) -> bool:
    return viewer.is_hr or review.employee_id == viewer.pk or review.reviewer_id == viewer.pk


@employee_required
def overview(request):
    me = request.employee
    ctx = {
        "my_reviews": Review.objects.filter(employee=me).select_related("cycle", "reviewer__user"),
        "to_review": Review.objects.filter(reviewer=me).exclude(employee=me).select_related("cycle", "employee__user"),
    }
    if me.is_hr:
        ctx["cycles"] = ReviewCycle.objects.annotate(
            total=Count("reviews"),
            done=Count("reviews", filter=Q(reviews__stage=Review.Stage.DONE)),
            avg=Avg("reviews__manager_rating"),
        )
        ctx["cycle_form"] = CycleForm()
    return render(request, "performance/overview.html", ctx)


@hr_required
@require_POST
def create_cycle(request):
    form = CycleForm(request.POST)
    if not form.is_valid():
        messages.error(request, "; ".join(e for errs in form.errors.values() for e in errs))
        return redirect("performance:overview")
    with transaction.atomic():
        cycle = form.save(commit=False)
        cycle.created_by = request.employee
        cycle.save()
        active = Employee.objects.filter(status=Employee.Status.ACTIVE)
        Review.objects.bulk_create(Review(cycle=cycle, employee=e, reviewer_id=e.manager_id) for e in active)
    messages.success(request, f"Review cycle '{cycle.name}' opened with {active.count()} reviews.")
    return redirect("performance:overview")


@hr_required
@require_POST
def close_cycle(request, pk):
    cycle = get_object_or_404(ReviewCycle, pk=pk)
    cycle.status = ReviewCycle.Status.CLOSED
    cycle.save(update_fields=["status"])
    messages.success(request, f"Cycle '{cycle.name}' closed.")
    return redirect("performance:overview")


@employee_required
def review_detail(request, pk):
    review = get_object_or_404(Review.objects.select_related("cycle", "employee__user", "reviewer__user"), pk=pk)
    me = request.employee
    if not _can_view(me, review):
        raise PermissionDenied
    open_cycle = review.cycle.status == ReviewCycle.Status.OPEN
    form = None
    if open_cycle and review.stage == Review.Stage.SELF and review.employee_id == me.pk:
        form = SelfReviewForm(request.POST or None, instance=review)
        if request.method == "POST" and form.is_valid():
            r = form.save(commit=False)
            r.self_submitted_at = timezone.now()
            r.stage = Review.Stage.MANAGER
            r.save()
            messages.success(request, "Self review submitted to your manager.")
            return redirect("performance:overview")
    elif (
        open_cycle
        and review.stage == Review.Stage.MANAGER
        and review.employee_id != me.pk
        and (review.reviewer_id == me.pk or me.is_hr)
    ):
        form = ManagerReviewForm(request.POST or None, instance=review)
        if request.method == "POST" and form.is_valid():
            r = form.save(commit=False)
            r.manager_submitted_at = timezone.now()
            r.stage = Review.Stage.DONE
            if r.reviewer_id is None:
                r.reviewer = me
            r.save()
            messages.success(request, "Manager review completed.")
            return redirect("performance:overview")
    elif request.method == "POST":
        raise PermissionDenied
    return render(request, "performance/detail.html", {"review": review, "form": form})
