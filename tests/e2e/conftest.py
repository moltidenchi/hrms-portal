import os

# Playwright's sync API runs an event loop in the test thread; Django's ORM guard
# would otherwise refuse the (safe, single-threaded) fixture DB writes.
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")
