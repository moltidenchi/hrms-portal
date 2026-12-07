import pytest
from django.urls import reverse

from performance.models import Review, ReviewCycle


@pytest.fixture
def cycle(org, login):
    login(org["hr"]).post(
        reverse("performance:create_cycle"), {"name": "H1 2026", "start_date": "2026-01-01", "end_date": "2026-06-30"}
    )
    return ReviewCycle.objects.get(name="H1 2026")


def test_create_cycle_creates_review_per_active_employee(org, cycle):
    assert cycle.reviews.count() == len(org)
    assert cycle.reviews.get(employee=org["emp"]).reviewer == org["mgr"]


def test_non_hr_cannot_create_cycle(org, login):
    resp = login(org["mgr"]).post(
        reverse("performance:create_cycle"), {"name": "X", "start_date": "2026-01-01", "end_date": "2026-06-30"}
    )
    assert resp.status_code == 403


def test_self_then_manager_review_flow(org, login, cycle):
    review = cycle.reviews.get(employee=org["emp"])
    url = reverse("performance:detail", args=[review.pk])
    # Manager can't review before the self review is in.
    assert login(org["mgr"]).post(url, {"manager_rating": 4, "manager_comments": "x"}).status_code == 403
    resp = login(org["emp"]).post(url, {"goals": "Ship v2", "self_rating": 4, "self_comments": "Did well"})
    assert resp.status_code == 302
    review.refresh_from_db()
    assert review.stage == Review.Stage.MANAGER and review.self_rating == 4
    # Employee can't rate themselves as manager.
    assert login(org["emp"]).post(url, {"manager_rating": 5, "manager_comments": "x"}).status_code == 403
    resp = login(org["mgr"]).post(url, {"manager_rating": 3, "manager_comments": "Solid"})
    assert resp.status_code == 302
    review.refresh_from_db()
    assert review.stage == Review.Stage.DONE and review.manager_rating == 3


def test_rating_must_be_1_to_5(org, login, cycle):
    review = cycle.reviews.get(employee=org["emp"])
    resp = login(org["emp"]).post(
        reverse("performance:detail", args=[review.pk]), {"self_rating": 9, "self_comments": "x"}
    )
    assert resp.status_code == 200 and "self_rating" in resp.context["form"].errors


def test_closed_cycle_is_read_only(org, login, cycle):
    login(org["hr"]).post(reverse("performance:close_cycle", args=[cycle.pk]))
    review = cycle.reviews.get(employee=org["emp"])
    resp = login(org["emp"]).post(
        reverse("performance:detail", args=[review.pk]), {"self_rating": 4, "self_comments": "x"}
    )
    assert resp.status_code == 403


def test_invalid_cycle_dates(org, login):
    login(org["hr"]).post(
        reverse("performance:create_cycle"), {"name": "Bad", "start_date": "2026-06-01", "end_date": "2026-01-01"}
    )
    assert not ReviewCycle.objects.filter(name="Bad").exists()
