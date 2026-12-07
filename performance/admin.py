from django.contrib import admin

from .models import Review, ReviewCycle

admin.site.register(ReviewCycle)


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("cycle", "employee", "reviewer", "stage", "self_rating", "manager_rating")
    list_filter = ("cycle", "stage")
