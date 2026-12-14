from io import StringIO

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Faculty, University, country_flag
from accounts.reference_data import FACULTIES, load_reference_data, matching_faculty

from . import importer
from .models import Post, Source


class FacultyTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.sum = University.objects.create(short_name="SUM", name="University of Mostar", email_domain="sum.ba")
        cls.unical = University.objects.create(short_name="UNICAL", name="University of Calabria")
        cls.eupeace = University.objects.create(short_name="EUPeace", name="EUPeace alliance")
        load_reference_data(University, Faculty)
        cls.sum.refresh_from_db()
        cls.unical.refresh_from_db()
        cls.fpmoz = Faculty.objects.get(university=cls.sum, short_name="FPMOZ")
        cls.ef = Faculty.objects.get(university=cls.sum, short_name="EF")
        cls.dimeg = Faculty.objects.get(university=cls.unical, short_name="DIMEG")

    def make_post(self, **kwargs):
        defaults = dict(
            type=Post.Type.NEWS, title="A post", summary="Summary", university=self.sum,
            status=Post.Status.PUBLISHED, published_at=timezone.now(),
        )
        defaults.update(kwargs)
        return Post.objects.create(**defaults)


class ReferenceDataTests(FacultyTestCase):
    def test_countries_and_faculties_loaded(self):
        self.assertEqual(self.sum.country, "BA")
        self.assertEqual(self.unical.country, "IT")
        self.assertEqual(University.objects.get(short_name="EUPeace").country, "EU")
        self.assertEqual(self.sum.faculties.count(), len(FACULTIES["SUM"]))
        self.assertEqual(self.unical.faculties.count(), 14)

    def test_loading_twice_adds_nothing_and_keeps_admin_changes(self):
        self.fpmoz.website = "https://example.com"
        self.fpmoz.save()
        self.assertEqual(load_reference_data(University, Faculty), 0)
        self.fpmoz.refresh_from_db()
        self.assertEqual(self.fpmoz.website, "https://example.com")

    def test_flags(self):
        self.assertEqual(country_flag("BA"), "🇧🇦")
        self.assertEqual(country_flag("it"), "🇮🇹")
        self.assertEqual(country_flag("EU"), "🇪🇺")
        self.assertEqual(country_flag(""), "")
        self.assertEqual(self.sum.flag, "🇧🇦")

    def test_every_pattern_is_valid(self):
        for faculty in Faculty.objects.all():
            faculty.full_clean()


class MatchingTests(FacultyTestCase):
    def candidates(self, uni):
        return list(Faculty.objects.filter(university=uni))

    def test_abbreviation_and_croatian_cases(self):
        sum_faculties = self.candidates(self.sum)
        self.assertEqual(matching_faculty("Upisi na FPMOZ-u", sum_faculties), self.fpmoz)
        self.assertEqual(matching_faculty("Dan otvorenih vrata Ekonomskog fakulteta", sum_faculties), self.ef)
        self.assertEqual(
            matching_faculty("Studenti Fakulteta prirodoslovno-matematičkih i odgojnih znanosti", sum_faculties),
            self.fpmoz,
        )

    def test_italian_department(self):
        self.assertEqual(
            matching_faculty("Seminario al Dipartimento di Ingegneria Meccanica, Energetica e Gestionale",
                             self.candidates(self.unical)),
            self.dimeg,
        )

    def test_two_faculties_or_none_gives_no_faculty(self):
        sum_faculties = self.candidates(self.sum)
        self.assertIsNone(matching_faculty("Ekonomski fakultet i FPMOZ zajedno", sum_faculties))
        self.assertIsNone(matching_faculty("Nova knjižnica otvorena", sum_faculties))

    def test_only_own_university_counts(self):
        post = Post(title="DIMEG seminar", summary="", university=self.sum)
        self.assertIsNone(post.guess_faculty())

    def test_faculty_of_another_university_rejected(self):
        post = Post(type=Post.Type.NEWS, title="x", summary="y", university=self.sum, faculty=self.dimeg)
        with self.assertRaises(ValidationError):
            post.full_clean()


class ImporterFacultyTests(FacultyTestCase):
    def test_imported_post_gets_faculty_from_text(self):
        source = Source.objects.create(name="SUM news", url="https://www.sum.ba/objave/novosti", university=self.sum)
        post = importer.build_post(source, importer.Item(url="https://www.sum.ba/objave/novosti/a",
                                                         title="Predavanje na FPMOZ-u"))
        self.assertEqual(post.faculty, self.fpmoz)

    def test_faculty_source_sets_faculty(self):
        source = Source.objects.create(name="EF news", url="https://ef.sum.ba/novosti",
                                       university=self.sum, faculty=self.ef)
        post = importer.build_post(source, importer.Item(url="https://ef.sum.ba/novosti/a", title="Obavijest"))
        self.assertEqual(post.faculty, self.ef)

    def test_assign_faculties_command(self):
        post = self.make_post(title="Natječaj FPMOZ")
        manual = self.make_post(title="FPMOZ vijest", faculty=self.ef)
        out = StringIO()
        call_command("assign_faculties", "--dry-run", stdout=out)
        post.refresh_from_db()
        self.assertIsNone(post.faculty)
        call_command("assign_faculties", stdout=out)
        post.refresh_from_db()
        manual.refresh_from_db()
        self.assertEqual(post.faculty, self.fpmoz)
        self.assertEqual(manual.faculty, self.ef)  # set by hand, never changed


class FeedFilterTests(FacultyTestCase):
    def test_country_filter(self):
        self.make_post(title="Vijest iz Mostara")
        self.make_post(title="Notizia da Rende", university=self.unical)
        response = self.client.get(reverse("pulse:feed"), {"country": "IT"})
        self.assertContains(response, "Notizia da Rende")
        self.assertNotContains(response, "Vijest iz Mostara")
        response = self.client.get(reverse("pulse:feed"), {"country": "ba"})
        self.assertContains(response, "Vijest iz Mostara")
        self.assertNotContains(response, "Notizia da Rende")

    def test_unknown_country_is_ignored(self):
        self.make_post(title="Vijest iz Mostara")
        response = self.client.get(reverse("pulse:feed"), {"country": "XX"})
        self.assertContains(response, "Vijest iz Mostara")
        self.assertEqual(response.context["active"]["country"], "")

    def test_faculty_filter(self):
        self.make_post(title="FPMOZ news", faculty=self.fpmoz)
        self.make_post(title="Whole university news")
        response = self.client.get(reverse("pulse:feed"), {"faculty": self.fpmoz.pk})
        self.assertContains(response, "FPMOZ news")
        self.assertNotContains(response, "Whole university news")

    def test_bad_faculty_value_is_ignored(self):
        self.make_post(title="Whole university news")
        response = self.client.get(reverse("pulse:feed"), {"faculty": "abc"})
        self.assertContains(response, "Whole university news")

    def test_card_shows_flag_and_faculty(self):
        self.make_post(title="FPMOZ news", faculty=self.fpmoz)
        response = self.client.get(reverse("pulse:feed"))
        self.assertContains(response, "🇧🇦")
        self.assertContains(response, '<span class="faculty" title="Fakultet prirodoslovno-matematičkih i odgojnih znanosti">FPMOZ</span>', html=True)

    def test_filter_options_list_only_faculties_and_countries_with_posts(self):
        self.make_post(title="FPMOZ news", faculty=self.fpmoz)
        response = self.client.get(reverse("pulse:feed"))
        groups = dict(response.context["faculty_groups"])
        self.assertEqual(groups, {"SUM": [self.fpmoz]})
        self.assertEqual([c[0] for c in response.context["countries"]], ["BA"])

    def test_club_form_offers_only_own_university_faculties(self):
        from accounts.models import Club, User
        user = User.objects.create_user("club@sum.ba", "pass12345!", role=User.Role.CLUB)
        club = Club.objects.create(name="SWITCH", university=self.sum, verified=True)
        club.members.add(user)
        from .forms import ClubPostForm
        form = ClubPostForm(user=user)
        offered = set(form.fields["faculty"].queryset)
        self.assertIn(self.fpmoz, offered)
        self.assertNotIn(self.dimeg, offered)
