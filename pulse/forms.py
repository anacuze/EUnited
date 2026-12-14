from django import forms

from accounts.models import StudyField

from .models import Comment, Post, Tag


class DateTimeInput(forms.DateTimeInput):
    input_type = "datetime-local"

    def __init__(self, **kwargs):
        kwargs.setdefault("format", "%Y-%m-%dT%H:%M")
        super().__init__(**kwargs)


class ClubPostForm(forms.ModelForm):
    """What a student club fills in to submit a post. It always goes to the review queue."""

    tags = forms.ModelMultipleChoiceField(
        queryset=Tag.objects.all(), required=False, widget=forms.CheckboxSelectMultiple
    )
    fields = forms.ModelMultipleChoiceField(
        queryset=StudyField.objects.all(), required=False, widget=forms.CheckboxSelectMultiple,
        label="Fields of study (optional)",
        help_text="Students find the post under these in the Faculty filter. "
        "Leave empty and we'll pick them from the text or the faculty.",
    )

    class Meta:
        model = Post
        fields = (
            "club", "faculty", "fields", "type", "audience", "title", "summary", "body", "image_url", "source_url", "language",
            "tags", "deadline", "event_start", "event_end", "location",
        )
        widgets = {
            "deadline": DateTimeInput(),
            "event_start": DateTimeInput(),
            "event_end": DateTimeInput(),
            "summary": forms.Textarea(attrs={"rows": 2}),
            "body": forms.Textarea(attrs={"rows": 8}),
        }
        labels = {
            "source_url": "Link (optional)",
            "image_url": "Image URL (optional)",
            "faculty": "Faculty (optional)",
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.fields["club"].queryset = user.clubs.filter(verified=True) if user else self.fields["club"].queryset.none()
        self.fields["club"].required = True
        self.fields["club"].empty_label = None
        # Only the faculties of the clubs' own universities; empty means the whole university.
        club_unis = self.fields["club"].queryset.values("university")
        self.fields["faculty"].queryset = (
            self.fields["faculty"].queryset.filter(university__in=club_unis).select_related("university")
        )
        self.fields["faculty"].empty_label = "Whole university"
        self.fields["faculty"].label_from_instance = lambda f: f"{f.label} – {f.name}" if f.short_name else f.name
        self.fields["type"].choices = [("", "Choose a type")] + list(Post.Type.choices)
        for name in ("deadline", "event_start", "event_end"):
            self.fields[name].input_formats = ["%Y-%m-%dT%H:%M"]

    def save(self, commit=True):
        post = super().save(commit=False)
        post.author = self.user
        post.university = post.club.university
        post.status = Post.Status.PENDING
        if commit:
            post.save()
            self.save_m2m()
            post.fill_fields()
        return post

    def _post_clean(self):
        # university is set from the club, so fill it in before model validation runs
        if self.cleaned_data.get("club"):
            self.instance.university = self.cleaned_data["club"].university
        super()._post_clean()


class CommentForm(forms.Form):
    body = forms.CharField(
        label="Your comment",
        max_length=Comment._meta.get_field("body").max_length,
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Write a comment"}),
    )
    accept_rules = forms.BooleanField(
        required=True,
        error_messages={"required": "Please accept the community rules to comment."},
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        # Only asked once per version of the rules.
        self.needs_rules = not (user and user.is_authenticated and user.has_accepted_rules)
        self.rules_changed = self.needs_rules and bool(user and getattr(user, "rules_accepted_version", ""))
        if not self.needs_rules:
            del self.fields["accept_rules"]
