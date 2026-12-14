"""
Fills in the new data on existing databases:
- the country of SUM, UNICAL and EUPeace,
- the faculties of SUM and the departments of UNICAL,
- the faculty of every existing post whose text names exactly one faculty.
"""
from django.db import migrations

from accounts.reference_data import load_reference_data, matching_faculty


def forwards(apps, schema_editor):
    University = apps.get_model("accounts", "University")
    Faculty = apps.get_model("accounts", "Faculty")
    Post = apps.get_model("pulse", "Post")

    load_reference_data(University, Faculty)

    faculties = {}
    for faculty in Faculty.objects.all():
        faculties.setdefault(faculty.university_id, []).append(faculty)
    for post in Post.objects.filter(faculty__isnull=True).iterator():
        text = "\n".join([post.title or "", post.summary or "", post.body or ""])
        found = matching_faculty(text, faculties.get(post.university_id, []))
        if found:
            post.faculty = found
            post.save(update_fields=["faculty"])


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0003_faculties_and_country"),
        ("pulse", "0007_post_faculty"),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
