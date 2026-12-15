"""
Translates posts into the site's languages (English, Croatian, Italian) and stores the
translations, so pages show them at once.

    python manage.py translate_posts            # posts that miss a translation
    python manage.py translate_posts --all      # translate every post again
    python manage.py translate_posts --limit 50 # at most 50 posts

import_posts already translates the posts it imports. Run this once for older posts, and
after editing posts in the admin panel (editing a post's text removes its old translations).
On the server, run it every hour together with import_posts.
"""
from django.core.management.base import BaseCommand

from pulse.models import Post
from pulse.translation import TranslationError, translate_missing, translate_post


class Command(BaseCommand):
    help = "Machine-translates posts that miss a translation."

    def add_arguments(self, parser):
        parser.add_argument("--all", action="store_true", help="Translate every post again.")
        parser.add_argument("--limit", type=int, help="Translate at most this many posts.")

    def handle(self, *args, all=False, limit=None, **options):
        posts = Post.objects.exclude(status=Post.Status.REJECTED).order_by("-published_at", "-created_at")
        if limit:
            posts = posts[:limit]
        if all:
            done, errors = 0, []
            for post in posts:
                try:
                    translate_post(post, force=True)
                    done += 1
                    self.stdout.write(f"  translated: {post.title[:70]}")
                except TranslationError as exc:
                    errors.append(f"{post.title[:60]}: {exc}")
        else:
            done, errors = translate_missing(posts, log=self.stdout.write)
        for error in errors:
            self.stdout.write(self.style.WARNING(f"  ! {error}"))
        self.stdout.write(self.style.SUCCESS(f"{done} post(s) translated."))
