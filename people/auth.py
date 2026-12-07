"""Login view with a simple brute-force throttle (per client IP + username)."""

from django.contrib.auth import views as auth_views
from django.core.cache import cache
from django.http import HttpResponse

MAX_FAILURES = 10
WINDOW_SECONDS = 15 * 60


def _key(request) -> str:
    username = request.POST.get("username", "").strip().lower()[:150]
    return f"login-fail:{request.META.get('REMOTE_ADDR', 'unknown')}:{username}"


class ThrottledLoginView(auth_views.LoginView):
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        if cache.get(_key(request), 0) >= MAX_FAILURES:
            return HttpResponse("Too many failed sign-in attempts. Try again in 15 minutes.", status=429)
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form):
        key = _key(self.request)
        cache.set(key, cache.get(key, 0) + 1, WINDOW_SECONDS)
        return super().form_invalid(form)

    def form_valid(self, form):
        cache.delete(_key(self.request))
        return super().form_valid(form)
