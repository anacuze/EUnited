"""
Adds the fields of study (Law, Medicine, IT & computer science ...), links each faculty to
the fields it teaches, and gives every existing post its fields: the ones named in its text,
otherwise the fields of its faculty.
"""
from django.db import migrations

from accounts.reference_data import fields_for, load_reference_data


def forwards(apps, schema_editor):
    University = apps.get_model("accounts", "University")
    Faculty = apps.get_model("accounts", "Faculty")
    StudyField = apps.get_model("accounts", "StudyField")
    Post = apps.get_model("pulse", "Post")

    load_reference_data(University, Faculty, StudyField)

    all_fields = list(StudyField.objects.all())
    for post in list(Post.objects.filter(fields__isnull=True).select_related("faculty")):
        text = "\n".join([post.title or "", post.summary or "", post.body or ""])
        found = fields_for(text, post.faculty, all_fields)
        if found:
            post.fields.set(found)


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0004_study_fields"),
        ("pulse", "0009_post_fields"),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
