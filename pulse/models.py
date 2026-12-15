import re
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext, gettext_lazy as _

from accounts.models import Club, Faculty, StudyField, University
from accounts.reference_data import fields_for, matching_faculty


class Source(models.Model):
    """A website the importer reads news from (sum.ba, unical.it, eupeace.eu)."""

    class Kind(models.TextChoices):
        RSS = "rss", "RSS feed"
        SCRAPE = "scrape", "Scraping"

    name = models.CharField(max_length=200)
    url = models.URLField(
        unique=True,
        help_text="RSS feed: the address of the feed. Scraping: the page that lists the news.",
    )
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.SCRAPE)
    link_pattern = models.CharField(
        max_length=300, blank=True,
        help_text="Scraping only. A regular expression that the address of a single news page "
        "matches, e.g. /objave/novosti/. Leave empty to take every link below the listing page.",
    )
    skip_pattern = models.CharField(
        max_length=300, blank=True,
        help_text="Scraping only. A regular expression: links whose text matches it are not imported, "
        "e.g. CLOSED\\* to skip closed calls. Leave empty to import every link.",
    )
    language = models.CharField(
        max_length=10, default="en",
        help_text="Language code of this website's posts (en, hr, it). Used when the page doesn't say.",
    )
    university = models.ForeignKey(University, on_delete=models.PROTECT, related_name="sources")
    faculty = models.ForeignKey(
        Faculty, null=True, blank=True, on_delete=models.SET_NULL, related_name="sources",
        help_text="Set for a faculty's own news page: every post from it gets this faculty.",
    )
    active = models.BooleanField(default=True, help_text="The importer skips sources that are not active.")
    last_checked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def clean(self):
        errors = {}
        if self.faculty_id and self.university_id and self.faculty.university_id != self.university_id:
            errors["faculty"] = _("This faculty belongs to another university.")
        for name in ("link_pattern", "skip_pattern"):
            try:
                re.compile(getattr(self, name))
            except re.error as exc:
                errors[name] = f"Not a valid regular expression: {exc}"
        if errors:
            raise ValidationError(errors)


class Tag(models.Model):
    name = models.CharField(max_length=50, unique=True)
    slug = models.SlugField(max_length=50, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class PostQuerySet(models.QuerySet):
    def published(self):
        return self.filter(status=Post.Status.PUBLISHED)

    def _expired_q(self, now):
        """A post is expired when its relevant date is in the past."""
        return (
            Q(type__in=[Post.Type.MOBILITY], deadline__lt=now)
            | Q(type__in=[Post.Type.EVENT, Post.Type.SCIENTIFIC], event_end__lt=now)
            | Q(
                type__in=[Post.Type.EVENT, Post.Type.SCIENTIFIC],
                event_end__isnull=True,
                event_start__lt=now,
            )
        )

    def live(self, now=None):
        """Published posts that are not expired: what the main feed shows."""
        now = now or timezone.now()
        return self.published().exclude(self._expired_q(now))

    def archived(self, now=None):
        """Published posts whose deadline or event has passed, plus manually archived ones."""
        now = now or timezone.now()
        return self.filter(
            (Q(status=Post.Status.PUBLISHED) & self._expired_q(now))
            | Q(status=Post.Status.ARCHIVED)
        )

    def closing_soon(self, days=None, now=None):
        """Live posts with a deadline (or event start) within the next `days` days."""
        now = now or timezone.now()
        days = days or settings.PULSE_CLOSING_SOON_DAYS
        limit = now + timedelta(days=days)
        return (
            self.live(now)
            .filter(Q(deadline__gte=now, deadline__lte=limit) | Q(event_start__gte=now, event_start__lte=limit))
            .distinct()
        )


class Post(models.Model):
    class Type(models.TextChoices):
        MOBILITY = "mobility", _("Mobility opportunity")
        EVENT = "event", _("Event")
        SCIENTIFIC = "scientific", _("Scientific event")
        NEWS = "news", _("News")
        BLOG = "blog", _("Blog post")

    class Audience(models.TextChoices):
        ALL = "all", _("Everyone")
        BACHELOR = "bachelor", _("Bachelor's students")
        MASTER = "master", _("Master's students")

    class Status(models.TextChoices):
        DRAFT = "draft", _("Draft")
        PENDING = "pending", _("Waiting for approval")
        PUBLISHED = "published", _("Published")
        REJECTED = "rejected", _("Rejected")
        ARCHIVED = "archived", _("Archived")

    # Which date fields each type may use
    DEADLINE_TYPES = {Type.MOBILITY, Type.SCIENTIFIC}
    EVENT_TYPES = {Type.EVENT, Type.SCIENTIFIC}

    type = models.CharField(max_length=20, choices=Type.choices)
    title = models.CharField(max_length=250)
    summary = models.CharField(max_length=500, help_text="One or two sentences shown on the card.")
    body = models.TextField(blank=True)
    image_url = models.URLField(blank=True, max_length=500)
    source_url = models.URLField(
        blank=True, max_length=500, help_text="Original page. Must be unique, which stops duplicate imports."
    )
    language = models.CharField(
        max_length=10, default="en", help_text="Language code of the post, e.g. en, hr, it."
    )
    translations = models.JSONField(
        default=dict, blank=True,
        help_text="Machine translations of the title, summary and text, by language code: "
        '{"hr": {"title": …, "summary": …, "body": …}}. Filled in automatically; '
        "cleared when the text changes.",
    )
    audience = models.CharField(
        "for", max_length=10, choices=Audience.choices, default=Audience.ALL, blank=True,
        help_text="Who the post is meant for. Students filtering by level also see posts for everyone.",
    )

    university = models.ForeignKey(University, on_delete=models.PROTECT, related_name="posts")
    faculty = models.ForeignKey(
        Faculty, null=True, blank=True, on_delete=models.SET_NULL, related_name="posts",
        help_text="Leave empty for news about the whole university. Imported posts get it "
        "automatically when their text names exactly one faculty.",
    )
    fields = models.ManyToManyField(
        StudyField, blank=True, related_name="posts", verbose_name="fields of study",
        help_text="Students find the post under these in the Faculty filter. Filled in automatically "
        "from the text or the faculty when left empty.",
    )
    source = models.ForeignKey(
        Source, null=True, blank=True, on_delete=models.SET_NULL, related_name="posts",
        help_text="Set when the post was imported automatically.",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="posts",
    )
    club = models.ForeignKey(
        Club, null=True, blank=True, on_delete=models.SET_NULL, related_name="posts"
    )
    tags = models.ManyToManyField(Tag, blank=True, related_name="posts")

    # Dates
    deadline = models.DateTimeField(
        null=True, blank=True, help_text="Application or submission deadline (mobility, scientific events)."
    )
    event_start = models.DateTimeField(null=True, blank=True)
    event_end = models.DateTimeField(null=True, blank=True)
    location = models.CharField(max_length=250, blank=True, help_text="Place or online link.")

    # Workflow
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="approved_posts",
    )
    rejection_reason = models.CharField(max_length=300, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = PostQuerySet.as_manager()

    class Meta:
        ordering = ["-published_at", "-created_at"]
        permissions = [
            ("publish_post", "Can approve and publish posts"),
            ("hide_post", "Can hide published posts"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["source_url"],
                condition=~Q(source_url=""),
                name="unique_source_url",
            ),
            models.CheckConstraint(
                condition=Q(deadline__isnull=True) | Q(type__in=["mobility", "scientific"]),
                name="deadline_only_for_mobility_and_scientific",
            ),
            models.CheckConstraint(
                condition=Q(event_start__isnull=True, event_end__isnull=True)
                | Q(type__in=["event", "scientific"]),
                name="event_dates_only_for_events",
            ),
            models.CheckConstraint(
                condition=Q(event_end__isnull=True)
                | Q(event_start__isnull=True)
                | Q(event_end__gte=models.F("event_start")),
                name="event_end_after_start",
            ),
        ]
        indexes = [
            models.Index(fields=["status", "-published_at"]),
            models.Index(fields=["deadline"]),
            models.Index(fields=["event_start"]),
        ]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("pulse:post_detail", args=[self.pk])

    def save(self, *args, **kwargs):
        self.audience = self.audience or self.Audience.ALL  # left empty in a form = everyone
        super().save(*args, **kwargs)

    def clean(self):
        errors = {}
        if self.deadline and self.type not in self.DEADLINE_TYPES:
            errors["deadline"] = _("Only mobility opportunities and scientific events have a deadline.")
        if (self.event_start or self.event_end) and self.type not in self.EVENT_TYPES:
            errors["event_start"] = _("Only events and scientific events have event dates.")
        if self.type == self.Type.MOBILITY and not self.deadline:
            errors["deadline"] = _("A mobility opportunity needs an application deadline.")
        if self.type in self.EVENT_TYPES and not self.event_start:
            errors["event_start"] = _("An event needs a start date and time.")
        if self.event_start and self.event_end and self.event_end < self.event_start:
            errors["event_end"] = _("The event cannot end before it starts.")
        if self.faculty_id and self.university_id and self.faculty.university_id != self.university_id:
            errors["faculty"] = _("This faculty belongs to another university.")
        if errors:
            raise ValidationError(errors)

    # --- translations ------------------------------------------------------

    @classmethod
    def from_db(cls, db, field_names, values):
        post = super().from_db(db, field_names, values)
        post._loaded_text = post._text_snapshot()
        return post

    def _text_snapshot(self):
        return tuple(getattr(self, f, None) for f in ("title", "summary", "body", "language"))

    def save(self, *args, **kwargs):
        # Changed text makes the stored translations wrong: drop them, they are made again
        # by the next import run or "python manage.py translate_posts".
        loaded = getattr(self, "_loaded_text", None)
        update_fields = kwargs.get("update_fields")
        if loaded is not None and loaded != self._text_snapshot() and self.translations:
            self.translations = {}
            if update_fields is not None:
                kwargs["update_fields"] = set(update_fields) | {"translations"}
        super().save(*args, **kwargs)
        self._loaded_text = self._text_snapshot()

    TRANSLATED_FIELDS = ("title", "summary", "body")

    def text_in(self, field, lang):
        """The title, summary or body in `lang`: the original, or its stored translation."""
        original = getattr(self, field) or ""
        if not lang or lang == self.language:
            return original
        translated = (self.translations or {}).get(lang, {}).get(field)
        if not translated:
            return original
        from .translation import fix_terms  # also corrects translations stored before a fix
        return fix_terms(translated, lang)

    def is_translated_into(self, lang):
        return bool(lang and lang != self.language and (self.translations or {}).get(lang, {}).get("title"))

    @property
    def language_name(self):
        """The post's own language, named in the visitor's language (for "Translated from …")."""
        from django.utils.translation import get_language
        from accounts.reference_data import LANGUAGE_NAMES
        names = LANGUAGE_NAMES.get(self.language, {})
        return names.get((get_language() or "en")[:2]) or self.language

    def fill_fields(self):
        """Give a saved post its fields of study if it has none yet. Returns the fields set."""
        if self.pk is None or self.fields.exists():
            return []
        text = "\n".join([self.title or "", self.summary or "", self.body or ""])
        found = fields_for(text, self.faculty, StudyField.objects.all())
        if found:
            self.fields.set(found)
        return found

    def guess_faculty(self):
        """The faculty named in this post's title, summary or text, if exactly one is named.

        Only faculties of the post's own university are considered.
        """
        if not self.university_id:
            return None
        text = "\n".join([self.title or "", self.summary or "", self.body or ""])
        return matching_faculty(text, Faculty.objects.filter(university_id=self.university_id))

    # --- helpers used by templates and reminders --------------------------

    @property
    def key_date(self):
        """The date students care about: the deadline, otherwise the event start."""
        return self.deadline or self.event_start

    @property
    def end_date(self):
        """When the post expires from the feed (None = never)."""
        if self.type == self.Type.MOBILITY:
            return self.deadline
        if self.type in self.EVENT_TYPES:
            return self.event_end or self.event_start
        return None

    @property
    def is_expired(self):
        end = self.end_date
        return bool(end and end < timezone.now()) or self.status == self.Status.ARCHIVED

    @property
    def comments_open(self):
        """New comments are allowed on published posts until they move to the archive."""
        return self.status == self.Status.PUBLISHED and not self.is_expired

    @property
    def can_follow(self):
        """Only posts with an upcoming date can be followed with the bell."""
        return bool(self.key_date and self.key_date > timezone.now())

    @property
    def days_left(self):
        """Calendar days until the key date, in local time: 0 = today, 1 = tomorrow."""
        if not self.key_date:
            return None
        return (timezone.localtime(self.key_date).date() - timezone.localdate()).days

    def publish(self, by_user):
        self.status = self.Status.PUBLISHED
        self.approved_by = by_user
        self.rejection_reason = ""
        if not self.published_at:
            self.published_at = timezone.now()
        self.save()

    def reject(self, by_user, reason=""):
        self.status = self.Status.REJECTED
        self.approved_by = by_user
        self.rejection_reason = reason
        self.save()


class ReviewQueue(Post):
    """Admin-only view of posts that wait for approval (same table as Post)."""

    class Meta:
        proxy = True
        verbose_name = "post waiting for approval"
        verbose_name_plural = "Review queue"


class Like(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="likes")
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="likes")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "post"], name="one_like_per_user")]


class Follow(models.Model):
    """The bell: a student follows a post to get reminders before its deadline or event."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="follows")
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="follows")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "post"], name="one_follow_per_user")]


class Notification(models.Model):
    class Channel(models.TextChoices):
        EMAIL = "email", "Email"
        IN_APP = "in_app", "In-app"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="notifications")
    days_before = models.PositiveSmallIntegerField()
    channel = models.CharField(max_length=10, choices=Channel.choices)
    send_at = models.DateTimeField()
    sent_at = models.DateTimeField(null=True, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-send_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "post", "days_before", "channel"], name="one_reminder_per_slot"
            )
        ]
        indexes = [models.Index(fields=["sent_at", "send_at"])]

    def __str__(self):
        return f"{self.user} – {self.post} ({self.days_before}d, {self.channel})"

    @property
    def message(self):
        from django.utils.translation import get_language
        title = self.post.text_in("title", (get_language() or "en")[:2])
        if self.post.deadline:
            if self.days_before == 1:
                return gettext("Deadline tomorrow: %(title)s") % {"title": title}
            return gettext("Deadline in %(days)s days: %(title)s") % {"days": self.days_before, "title": title}
        if self.days_before == 1:
            return gettext("Event tomorrow: %(title)s") % {"title": title}
        return gettext("Event in %(days)s days: %(title)s") % {"days": self.days_before, "title": title}


class Comment(models.Model):
    """A student's comment under a post. Shown at once, unless the automatic check holds it."""

    class Status(models.TextChoices):
        VISIBLE = "visible", _("Visible")
        HELD = "held", _("Waiting for a moderator")
        HIDDEN = "hidden", _("Hidden by a moderator")

    class RemovalReason(models.TextChoices):
        # Each reason matches a rule on the community rules page (anchor in RULE_ANCHORS).
        DISRESPECT = "disrespect", _("Insults, harassment or threats")
        HATE = "hate", _("Hate against a group of people")
        OFF_TOPIC = "off_topic", _("Off-topic")
        SPAM = "spam", _("Advertising or spam")
        PRIVACY = "privacy", _("Other people's personal details")
        ILLEGAL = "illegal", _("Illegal content")
        OTHER = "other", _("Other (see the moderator's note)")

    RULE_ANCHORS = {
        "disrespect": "rule-respect", "hate": "rule-hate", "off_topic": "rule-topic",
        "spam": "rule-topic", "privacy": "rule-privacy", "illegal": "rule-illegal",
    }

    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="comments"
    )
    body = models.TextField(max_length=1000)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.VISIBLE)
    moderation_note = models.CharField(
        max_length=300, blank=True,
        help_text="Why the comment is waiting for a moderator (written by the automatic check).",
    )
    moderated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="moderated_comments",
    )
    removal_reason = models.CharField(
        max_length=20, choices=RemovalReason.choices, blank=True,
        help_text="Why a moderator hid the comment. The author sees it.",
    )
    removal_note = models.CharField(
        max_length=300, blank=True, help_text="Optional. The author sees this note too.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "pk"]
        permissions = [("hide_comment", "Can hide and restore comments")]
        indexes = [models.Index(fields=["post", "status", "created_at"])]

    def __str__(self):
        text = " ".join(self.body.split())
        return text if len(text) <= 60 else text[:59] + "…"

    def get_absolute_url(self):
        return f"{self.post.get_absolute_url()}#comment-{self.pk}"

    @property
    def rule_anchor(self):
        return self.RULE_ANCHORS.get(self.removal_reason, "")


class CommentReport(models.Model):
    """A student flags a comment for the moderators. One report per student per comment."""

    comment = models.ForeignKey(Comment, on_delete=models.CASCADE, related_name="reports")
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="comment_reports"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["comment", "reporter"], name="one_report_per_user")
        ]

    def __str__(self):
        return f"{self.reporter} reported: {self.comment}"


class BlockedWord(models.Model):
    """A word or phrase that sends a comment to the moderators instead of publishing it."""

    word = models.CharField(
        max_length=100, unique=True,
        help_text="Matches whole words only and ignores capital letters. Any language.",
    )

    class Meta:
        ordering = ["word"]

    def __str__(self):
        return self.word

    def save(self, *args, **kwargs):
        self.word = " ".join(self.word.casefold().split())
        super().save(*args, **kwargs)
