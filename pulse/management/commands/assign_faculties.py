"""
Gives posts their faculty by looking for a faculty's name or abbreviation in the post's text.

    python manage.py assign_faculties            # posts that have no faculty yet
    python manage.py assign_faculties --dry-run  # only show what would change

Run it after adding faculties or changing a faculty's match pattern in the admin panel.
Posts whose faculty was set by hand are never changed.
"""
from django.core.management.base import BaseCommand

from accounts.models import Faculty
from accounts.reference_data import matching_faculty
from pulse.models import Post


class Command(BaseCommand):
    help = "Sets the faculty of posts that name exactly one faculty in their text."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Show the changes without saving them.")

    def handle(self, *args, dry_run=False, **options):
        faculties = {}
        for faculty in Faculty.objects.select_related("university"):
            faculties.setdefault(faculty.university_id, []).append(faculty)

        changed = 0
        for post in Post.objects.filter(faculty__isnull=True).select_related("source__faculty"):
            found = post.source.faculty if post.source and post.source.faculty else None
            if found is None:
                text = "\n".join([post.title, post.summary, post.body])
                found = matching_faculty(text, faculties.get(post.university_id, []))
            if found is None:
                continue
            changed += 1
            self.stdout.write(f"{found.label:<10} {post.title[:70]}")
            if not dry_run:
                post.faculty = found
                post.save(update_fields=["faculty"])

        verb = "would get" if dry_run else "got"
        self.stdout.write(self.style.SUCCESS(f"{changed} post(s) {verb} a faculty."))
