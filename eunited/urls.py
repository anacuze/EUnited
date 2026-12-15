from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "EUnited admin"
admin.site.site_title = "EUnited admin"
admin.site.index_title = "Pulse management"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("i18n/", include("django.conf.urls.i18n")),  # the language picker posts to i18n/setlang/
    path("accounts/", include("accounts.urls")),
    path("", include("pulse.urls")),
]
