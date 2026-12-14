from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .forms import AdminUserChangeForm, AdminUserCreationForm
from .models import Club, Faculty, StudyField, University, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    form = AdminUserChangeForm
    add_form = AdminUserCreationForm
    ordering = ("email",)
    list_display = ("email", "first_name", "last_name", "role", "university", "is_active")
    list_filter = ("role", "university", "is_active")
    search_fields = ("email", "first_name", "last_name")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Personal info", {"fields": ("first_name", "last_name", "university")}),
        ("EUnited role", {
            "fields": ("role", "is_active"),
            "description": "Superadmin = full access. Editor and Moderator = admin panel with "
            "limited rights. Student club = can submit posts for approval.",
        }),
        ("Dates", {"fields": ("last_login", "date_joined")}),
        ("Community rules", {"fields": ("rules_accepted_version", "rules_accepted_at")}),
    )
    readonly_fields = ("rules_accepted_version", "rules_accepted_at")
    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("email", "role", "university", "password1", "password2"),
        }),
    )


class FacultyInline(admin.TabularInline):
    model = Faculty
    extra = 0
    fields = ("short_name", "name", "website", "fields", "match_pattern")


@admin.register(University)
class UniversityAdmin(admin.ModelAdmin):
    list_display = ("short_name", "name", "country", "email_domain", "website")
    list_filter = ("country",)
    inlines = [FacultyInline]


@admin.register(Faculty)
class FacultyAdmin(admin.ModelAdmin):
    list_display = ("label", "name", "university", "field_list", "website")
    list_filter = ("university", "fields")
    search_fields = ("name", "short_name")
    filter_horizontal = ("fields",)

    @admin.display(description="Fields of study")
    def field_list(self, obj):
        return ", ".join(f.name for f in obj.fields.all())


@admin.register(StudyField)
class StudyFieldAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Club)
class ClubAdmin(admin.ModelAdmin):
    list_display = ("name", "university", "verified", "contact_email")
    list_filter = ("verified", "university")
    filter_horizontal = ("members",)
