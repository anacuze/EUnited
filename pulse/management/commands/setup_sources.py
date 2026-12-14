"""
Adds the universities and the real news sources the importer reads, if they are missing.

    python manage.py setup_sources

Safe to run more than once and on the live site: it only creates what doesn't exist yet,
and never changes a university or source that an admin has already edited.
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import Faculty, StudyField, University
from accounts.reference_data import load_reference_data
from pulse.models import Source

# (short name, full name, email domain for sign-up, website)
UNIVERSITIES = [
    ("SUM", "University of Mostar", "sum.ba", "https://www.sum.ba"),
    ("UNICAL", "University of Calabria", "unical.it", "https://www.unical.it"),
    ("EUPeace", "EUPeace alliance", "", "https://eupeace.eu"),
]

# name, address, kind, link pattern, skip pattern, language, university
SOURCES = [
    ("SUM news", "https://www.sum.ba/objave/novosti", "scrape",
     r"/objave/novosti/[^/?#]+", "", "hr", "SUM"),
    ("UNICAL news", "https://www.unical.it/contents/news/rss", "rss",
     "", "", "it", "UNICAL"),
    ("EUPeace news", "https://www.eupeace.eu/news/", "scrape",
     r"eupeace\.eu/[a-z0-9]+(-[a-z0-9]+){3,}/?$", "", "en", "EUPeace"),
    # Open and closed calls are on one page; closed ones have "CLOSED*" in their title.
    ("EUPeace calls", "https://www.eupeace.eu/get-involved/calls/", "scrape",
     r"eupeace\.eu/calls/[^/?#]+/?$", r"CLOSED\*", "en", "EUPeace"),
]


def source_defaults(url, kind, pattern, skip, language, university):
    return {"url": url, "kind": kind, "link_pattern": pattern, "skip_pattern": skip,
            "language": language, "university": university}


class Command(BaseCommand):
    help = "Adds the universities and news sources the importer reads, if they are missing."

    @transaction.atomic
    def handle(self, *args, **options):
        unis = {}
        for short, name, domain, web in UNIVERSITIES:
            unis[short], created = University.objects.get_or_create(
                short_name=short, defaults={"name": name, "email_domain": domain, "website": web}
            )
            if created:
                self.stdout.write(f"+ university {short}")
        added = load_reference_data(University, Faculty, StudyField)
        if added:
            self.stdout.write(f"+ {added} faculties and departments")
        for name, url, kind, pattern, skip, language, uni in SOURCES:
            if Source.objects.filter(name=name).exists() or Source.objects.filter(url=url).exists():
                continue
            Source.objects.create(
                name=name, **source_defaults(url, kind, pattern, skip, language, unis[uni])
            )
            self.stdout.write(f"+ source {name}")
        self.stdout.write(self.style.SUCCESS("Sources ready. Run  python manage.py import_posts  to import."))
