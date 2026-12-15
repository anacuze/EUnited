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


# News pages of single faculties. Every post from one of these gets that faculty (and so the
# faculty's fields of study in the Faculty filter).
# name, address, kind, link pattern, skip pattern, language, university, faculty short name
# Most faculty sites list news on one page and give every article its own address; the
# link pattern picks the article links out of that page (checked December 2026).
WP_ARTICLE = r"\.sum\.ba/\d{4}/\d{2}/\d{2}/[^/?#]+/?$"   # WordPress: /2026/11/17/title/
FACULTY_SOURCES = [
    ("APTF news", "https://aptf.sum.ba/hr/?format=feed&type=rss", "rss", "", "", "hr", "SUM", "APTF"),
    ("EF news", "https://ef.sum.ba/hr/novosti", "scrape",
     r"ef\.sum\.ba/hr/novosti/[^/?#]+$", "", "hr", "SUM", "EF"),
    ("FGAG news", "https://fgag.sum.ba/", "scrape",
     r"fgag\.sum\.ba/\d+-[a-z0-9-]+/\d+-[^/?#]+$", "", "hr", "SUM", "FGAG"),
    ("FPMOZ news", "https://fpmoz.sum.ba/novosti/", "scrape", "fpmoz" + WP_ARTICLE, "", "hr", "SUM", "FPMOZ"),
    ("FSRE news", "https://fsre.sum.ba/feed/", "rss", "", "", "hr", "SUM", "FSRE"),
    ("FZS news", "https://fzs.sum.ba/category/obavijesti/", "scrape",
     r"fzs\.sum\.ba/(novosti_i_obavijesti/)?(?!category/|tag/|author/|page/)[a-z0-9-]{20,}/?$",
     "", "hr", "SUM", "FZS"),
    ("FARF news", "https://farf.sum.ba/obavijesti/", "scrape", "farf" + WP_ARTICLE, "", "hr", "SUM", "FARF"),
    ("FF news", "https://ff.sum.ba/obavijesti/", "scrape", r"(?<![a-z])ff" + WP_ARTICLE, "", "hr", "SUM", "FF"),
    ("MEF news", "https://mef.sum.ba/category/novosti/", "scrape", "mef" + WP_ARTICLE, "", "hr", "SUM", "MEF"),
    ("PF news", "https://pf.sum.ba/vijesti/", "scrape",
     r"pf\.sum\.ba/(?!category/|tag/|author/|page/)[a-z0-9-]{20,}/?$", "", "hr", "SUM", "PF"),
    ("ALU news", "https://alu.sum.ba/novosti/", "scrape", "alu" + WP_ARTICLE, "", "hr", "SUM", "ALU"),
    ("DIMEG news", "https://dimeg.unical.it/contents/news/list", "scrape",
     r"dimeg\.unical\.it/contents/news/view/\d+", "", "it", "UNICAL", "DIMEG"),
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
        for name, url, kind, pattern, skip, language, uni, faculty_short in FACULTY_SOURCES:
            if uni not in unis or Source.objects.filter(name=name).exists() or Source.objects.filter(url=url).exists():
                continue
            faculty = Faculty.objects.filter(university=unis[uni], short_name=faculty_short).first()
            Source.objects.create(
                name=name, faculty=faculty, **source_defaults(url, kind, pattern, skip, language, unis[uni])
            )
            self.stdout.write(f"+ source {name}")
        self.stdout.write(self.style.SUCCESS("Sources ready. Run  python manage.py import_posts  to import."))
