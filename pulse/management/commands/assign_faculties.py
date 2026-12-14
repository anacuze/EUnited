"""
Gives posts their faculty and their fields of study by reading the post's text.

    python manage.py assign_faculties            # posts that have no faculty / fields yet
    python manage.py assign_faculties --dry-run  # only show what would change

Run it after adding faculties or fields, or after changing a match pattern in the admin panel.
A faculty or fields set by hand are never changed.
"""
from django.core.management.base import BaseCommand
from django.db.models import Count

from accounts.models import Faculty, StudyField
from accounts.reference_data import fields_for, matching_faculty
from pulse.models import Post


class Command(BaseCommand):
    help = "Sets the faculty and the fields of study of posts that have none yet."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Show the changes without saving them.")

    def handle(self, *args, dry_run=False, **options):
        faculties = {}
        for faculty in Faculty.objects.select_related("university"):
            faculties.setdefault(faculty.university_id, []).append(faculty)

        with_faculty = 0
        for post in Post.objects.filter(faculty__isnull=True).select_related("source__faculty"):
            found = post.source.faculty if post.source and post.source.faculty else None
            if found is None:
                text = "\n".join([post.title, post.summary, post.body])
                found = matching_faculty(text, faculties.get(post.university_id, []))
            if found is None:
                continue
            with_faculty += 1
            self.stdout.write(f"faculty  {found.label:<10} {post.title[:70]}")
            if not dry_run:
                post.faculty = found
                post.save(update_fields=["faculty"])

        all_fields = list(StudyField.objects.all())
        with_fields = 0
        posts = (
            Post.objects.annotate(n_fields=Count("fields")).filter(n_fields=0)
            .select_related("faculty")
        )
        for post in posts:
            text = "\n".join([post.title, post.summary, post.body])
            found = fields_for(text, post.faculty, all_fields)
            if not found:
                continue
            with_fields += 1
            self.stdout.write(f"fields   {', '.join(f.name for f in found)[:40]:<40} {post.title[:50]}")
            if not dry_run:
                post.fields.set(found)

        verb = "would get" if dry_run else "got"
        self.stdout.write(self.style.SUCCESS(
            f"{with_faculty} post(s) {verb} a faculty, {with_fields} post(s) {verb} fields of study."
        ))
