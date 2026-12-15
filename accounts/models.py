import re

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.exceptions import ValidationError
from django.db import models

from django.utils.translation import get_language

from .reference_data import COUNTRY_CHOICES, COUNTRY_NAMES_I18N, STUDY_FIELD_NAMES, UNIVERSITY_NAMES, localized


class University(models.Model):
    """A university (or the EUPeace alliance itself) that students and posts belong to."""

    name = models.CharField(max_length=200)
    short_name = models.CharField(max_length=20, unique=True, help_text="e.g. SUM, UNICAL")
    email_domain = models.CharField(
        max_length=100,
        blank=True,
        help_text="Students with this email domain can sign up, e.g. sum.ba. "
        "Leave empty if sign-up is not allowed for this university.",
    )
    website = models.URLField(blank=True)
    country = models.CharField(
        max_length=2, blank=True, choices=COUNTRY_CHOICES,
        help_text="Used for the country filter and the flag on posts. "
        "EUPeace (Europe-wide) for the alliance itself.",
    )

    class Meta:
        ordering = ["short_name"]
        verbose_name_plural = "universities"

    def __str__(self):
        return self.short_name

    @property
    def flag(self):
        return country_flag(self.country)

    @property
    def display_name(self):
        """The full name in the visitor's language: Sveučilište u Mostaru, University of Mostar …"""
        lang = (get_language() or "en")[:2]
        return localized(UNIVERSITY_NAMES.get(self.short_name), lang, self.name or self.short_name)

    def get_country_display(self):
        english = dict(COUNTRY_CHOICES).get(self.country, self.country)
        return localized(COUNTRY_NAMES_I18N.get(self.country), (get_language() or "en")[:2], english)


def country_flag(code):
    """The flag emoji for a two-letter country code ("EU" gives the EU flag)."""
    code = (code or "").upper()
    if len(code) != 2 or not code.isalpha():
        return ""
    return "".join(chr(0x1F1E6 + ord(letter) - ord("A")) for letter in code)


class StudyField(models.Model):
    """A field of study shared by all universities (Law, Medicine, IT & computer science ...).

    This is what students choose in the feed's Faculty filter.
    """

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    match_pattern = models.CharField(
        max_length=600, blank=True,
        help_text="A regular expression (case ignored). Posts whose title or text matches it get "
        "this field automatically. Leave empty to set it only by hand.",
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "field of study"
        verbose_name_plural = "fields of study"

    def __str__(self):
        return self.name

    @property
    def display_name(self):
        """The name in the visitor's language."""
        return localized(STUDY_FIELD_NAMES.get(self.slug), (get_language() or "en")[:2], self.name)

    def clean(self):
        try:
            re.compile(self.match_pattern)
        except re.error as exc:
            raise ValidationError({"match_pattern": f"Not a valid regular expression: {exc}"})


class Faculty(models.Model):
    """A faculty, academy or department of a university (e.g. FPMOZ at SUM, DIMEG at UNICAL)."""

    university = models.ForeignKey(University, on_delete=models.CASCADE, related_name="faculties")
    name = models.CharField(max_length=200)
    short_name = models.CharField(max_length=20, blank=True, help_text="e.g. FPMOZ, DIMEG")
    website = models.URLField(blank=True)
    fields = models.ManyToManyField(
        StudyField, blank=True, related_name="faculties",
        help_text="What this faculty teaches. Its posts get these fields when their text names none.",
    )
    match_pattern = models.CharField(
        max_length=400, blank=True,
        help_text="A regular expression (case ignored). Imported posts whose title or text "
        "matches it get this faculty automatically, e.g. \\bFPMOZ\\b|prirodoslovno-matematičk. "
        "Leave empty to set the faculty only by hand.",
    )

    class Meta:
        ordering = ["university__short_name", "short_name", "name"]
        verbose_name_plural = "faculties"
        constraints = [
            models.UniqueConstraint(fields=["university", "name"], name="unique_faculty_per_university"),
        ]

    def __str__(self):
        return f"{self.label} ({self.university})"

    @property
    def label(self):
        """Short name if there is one, otherwise the full name."""
        return self.short_name or self.name

    def clean(self):
        try:
            re.compile(self.match_pattern)
        except re.error as exc:
            raise ValidationError({"match_pattern": f"Not a valid regular expression: {exc}"})


class UserManager(BaseUserManager):
    """Users log in with their email address instead of a username."""

    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("role", User.Role.STUDENT)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields["role"] = User.Role.SUPERADMIN
        return self._create_user(email, password, **extra_fields)


def domain_of(email):
    return email.rsplit("@", 1)[-1].lower() if "@" in email else ""


class User(AbstractUser):
    class Role(models.TextChoices):
        SUPERADMIN = "superadmin", "Superadmin"
        EDITOR = "editor", "Editor"
        MODERATOR = "moderator", "Moderator"
        CLUB = "club", "Student club"
        STUDENT = "student", "Student"

    username = None
    email = models.EmailField("email address", unique=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.STUDENT)
    university = models.ForeignKey(
        University, null=True, blank=True, on_delete=models.SET_NULL, related_name="users"
    )

    # Community rules (see PULSE_RULES_VERSION in settings)
    rules_accepted_version = models.CharField(max_length=20, blank=True)
    rules_accepted_at = models.DateTimeField(null=True, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    def save(self, *args, **kwargs):
        # Keep Django's built-in flags in sync with the EUnited role.
        self.is_superuser = self.role == self.Role.SUPERADMIN
        self.is_staff = self.role in (self.Role.SUPERADMIN, self.Role.EDITOR, self.Role.MODERATOR)
        super().save(*args, **kwargs)

    @property
    def display_name(self):
        return self.get_full_name() or self.email.split("@")[0]

    @property
    def is_club_account(self):
        return self.role == self.Role.CLUB

    @property
    def has_accepted_rules(self):
        """True when the user accepted the current version of the community rules."""
        from django.conf import settings
        return self.rules_accepted_version == settings.PULSE_RULES_VERSION

    def accept_rules(self):
        from django.conf import settings
        from django.utils import timezone
        self.rules_accepted_version = settings.PULSE_RULES_VERSION
        self.rules_accepted_at = timezone.now()
        self.save(update_fields=["rules_accepted_version", "rules_accepted_at"])

    @property
    def can_submit_posts(self):
        """Members of a verified student club can submit posts for approval."""
        return self.clubs.filter(verified=True).exists()

    def __str__(self):
        return self.email


class Club(models.Model):
    """A verified student association (e.g. SWITCH) that can submit posts for approval."""

    name = models.CharField(max_length=200)
    university = models.ForeignKey(University, on_delete=models.PROTECT, related_name="clubs")
    contact_email = models.EmailField(blank=True)
    description = models.TextField(blank=True)
    verified = models.BooleanField(
        default=False, help_text="Only verified clubs can submit posts."
    )
    members = models.ManyToManyField(User, blank=True, related_name="clubs")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.university})"

    def clean(self):
        if self.contact_email and "@" not in self.contact_email:
            raise ValidationError({"contact_email": "Enter a valid email address."})
