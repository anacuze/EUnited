from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import get_language, gettext as _, ngettext
from django.views.decorators.http import require_POST

from accounts.models import StudyField, University, country_flag
from accounts.reference_data import COUNTRY_CHOICES, COUNTRY_NAMES_I18N, localized

from . import services
from .forms import ClubPostForm, CommentForm
from .models import Comment, CommentReport, Follow, Like, Post, Tag


COUNTRY_NAMES = dict(COUNTRY_CHOICES)


def _values(request, name, allowed=None, upper=False):
    """The distinct non-empty values of a repeated GET parameter (?type=event&type=news)."""
    values = []
    for value in request.GET.getlist(name):
        value = value.strip().upper() if upper else value.strip()
        if value and value not in values and (allowed is None or value in allowed):
            values.append(value)
    return values


def _apply_filters(request, queryset):
    """Filter by ?country=IT&university=SUM&field=law&type=event&tag=erasmus&level=master&q=text.

    Every filter can be given more than once (?country=BA&country=IT): posts that match any
    of the values are shown. Different filters combine, so ?country=IT&type=event means
    events in Italy. (?faculty=4 filters by one faculty, for links from a faculty's page.)

    Returns (queryset, active filters).
    """
    active = {
        "country": _values(request, "country", COUNTRY_NAMES, upper=True),
        "university": _values(request, "university"),
        "field": _values(request, "field"),
        "type": _values(request, "type", Post.Type.values),
        "level": _values(request, "level", [Post.Audience.BACHELOR, Post.Audience.MASTER]),
        "tag": _values(request, "tag"),
        "faculty": [v for v in _values(request, "faculty") if v.isdigit()][:1],
        "q": request.GET.get("q", "").strip(),
    }
    if active["country"]:
        queryset = queryset.filter(university__country__in=active["country"])
    if active["university"]:
        unis = Q()
        for short in active["university"]:
            unis |= Q(university__short_name__iexact=short)
        queryset = queryset.filter(unis)
    if active["field"]:
        queryset = queryset.filter(fields__slug__in=active["field"])
    if active["faculty"]:
        queryset = queryset.filter(faculty_id=int(active["faculty"][0]))
    if active["type"]:
        queryset = queryset.filter(type__in=active["type"])
    if active["tag"]:
        queryset = queryset.filter(tags__slug__in=active["tag"])
    if active["level"]:
        # a level also shows the posts meant for everyone
        queryset = queryset.filter(audience__in=active["level"] + [Post.Audience.ALL])
    if active["q"]:
        q = active["q"]
        queryset = queryset.filter(
            Q(title__icontains=q) | Q(summary__icontains=q) | Q(body__icontains=q)
            | Q(translations__icontains=q)  # also finds a post by the words of its translation
        )
    return queryset.distinct(), active


def _with_counts(queryset):
    # Django ignores Meta.ordering once a query is grouped for Count(), so order explicitly:
    # newest posts first.
    return (
        queryset.select_related("university", "faculty", "club").prefetch_related("tags")
        .annotate(
            like_count=Count("likes", distinct=True),
            comment_count=Count(
                "comments", filter=Q(comments__status=Comment.Status.VISIBLE), distinct=True
            ),
        )
        .order_by(*Post._meta.ordering)
    )


def _user_marks(user, posts):
    """Which of these posts the user has liked / followed (for filled hearts and bells)."""
    if not user.is_authenticated:
        return set(), set()
    ids = [p.pk for p in posts]
    liked = set(Like.objects.filter(user=user, post_id__in=ids).values_list("post_id", flat=True))
    followed = set(Follow.objects.filter(user=user, post_id__in=ids).values_list("post_id", flat=True))
    return liked, followed


def _render_list(request, base_queryset, template_title, is_archive=False):
    queryset, active = _apply_filters(request, base_queryset)
    page = Paginator(_with_counts(queryset), settings.PULSE_PAGE_SIZE).get_page(request.GET.get("page"))

    closing_soon = []
    if not is_archive and page.number == 1:
        closing_soon = list(_with_counts(_apply_filters(request, Post.objects.closing_soon())[0]))
        # soonest first, by whichever date is relevant (deadline or event start)
        closing_soon.sort(key=lambda p: p.key_date)
        closing_soon = closing_soon[:10]

    liked, followed = _user_marks(request.user, list(page) + closing_soon)
    query_without_page = request.GET.copy()
    query_without_page.pop("page", None)

    groups = _filter_groups(active)
    return render(request, "pulse/feed.html", {
        "page": page,
        "closing_soon": closing_soon,
        "liked": liked,
        "followed": followed,
        "active": active,
        "filter_groups": groups,
        "chips": _chips(request, groups),
        "selected_count": sum(len(g["selected"]) for g in groups),
        "is_archive": is_archive,
        "title": template_title,
        "querystring": query_without_page.urlencode(),
        "has_filters": any(active.values()),
    })


def _filter_groups(active):
    """The groups of checkboxes in the filter panel, in the order they are shown.

    Each option is (value, label, flag). Only options that have published posts are listed,
    plus any that are selected, so a filter never leads to an empty list on its own.
    """
    published = Q(posts__status=Post.Status.PUBLISHED)
    universities = University.objects.filter(published | Q(short_name__in=active["university"])).distinct()
    fields = _field_options(active["field"])
    tags = Tag.objects.filter(published | Q(slug__in=active["tag"])).distinct()
    groups = [
        ("country", _("Country"), [(code, name, flag, None) for code, flag, name in _country_options(active["country"])]),
        ("university", _("University"), [(u.short_name, u.display_name, u.flag, u) for u in universities]),
        ("field", _("Faculty"), [(f.slug, f.display_name, "", None) for f in fields]),
        ("type", _("Type"), [(value, str(label), "", None) for value, label in Post.Type.choices]),
        ("level", _("Level of study"), [
            (Post.Audience.BACHELOR, _("Bachelor's"), "", None), (Post.Audience.MASTER, _("Master's"), "", None)]),
        ("tag", _("Tag"), [(t.slug, f"#{t.name}", "", None) for t in tags]),
    ]
    result = []
    for name, label, options in groups:
        selected = set(active[name])
        if name == "university":
            selected = {o[0] for o in options if o[0].upper() in {v.upper() for v in active[name]}}
        result.append({
            "name": name, "label": label, "selected": selected,
            "options": [
                {"value": value, "label": text, "flag": flag, "uni": uni, "checked": value in selected}
                for value, text, flag, uni in options
            ],
        })
    return [g for g in result if g["options"]]


def _chips(request, groups):
    """One removable chip per selected filter value: (label, link without that value)."""
    chips = []
    for group in groups:
        for option in group["options"]:
            if not option["checked"]:
                continue
            query = request.GET.copy()
            query.pop("page", None)
            query.setlist(group["name"], [
                v for v in query.getlist(group["name"]) if v.strip().upper() != option["value"].upper()
            ])
            chips.append({
                "label": f'{option["flag"]} {option["label"]}'.strip(),
                "group": group["label"],
                "flag": option["flag"],
                "uni": option["uni"],
                # names of universities and tags stay as they are when the page is translated
                "no_translate": group["name"] in ("university", "tag"),
                "url": f"{request.path}?{query.urlencode()}" if query else request.path,
            })
    return chips


def _country_options(selected=()):
    """(code, flag, name) for every country that has published posts (or is selected), by name."""
    codes = set(
        University.objects.filter(posts__status=Post.Status.PUBLISHED)
        .exclude(country="").values_list("country", flat=True)
    ) | set(selected)
    lang = (get_language() or "en")[:2]
    options = [
        (code, country_flag(code), localized(COUNTRY_NAMES_I18N.get(code), lang, COUNTRY_NAMES.get(code, code)))
        for code in codes
    ]
    # Europe-wide (EUPeace) last, countries alphabetically before it
    return sorted(options, key=lambda o: (o[0] == "EU", o[2]))


def _field_options(selected):
    """Every field of study, sorted by its name in the visitor's language."""
    return sorted(StudyField.objects.all(), key=lambda f: f.display_name.casefold())


@require_POST
def posts_language(request):
    """The language picker's last option: show posts in their original language, or translated."""
    next_url = request.POST.get("next", "/")
    if not url_has_allowed_host_and_scheme(next_url, {request.get_host()}, request.is_secure()):
        next_url = "/"
    response = redirect(next_url)
    if request.POST.get("original") == "1":
        response.set_cookie("pulse_original", "1", max_age=settings.LANGUAGE_COOKIE_AGE, samesite="Lax")
    else:
        response.delete_cookie("pulse_original")
    return response


def feed(request):
    return _render_list(request, Post.objects.live(), "Pulse")


def archive(request):
    return _render_list(request, Post.objects.archived(), "Archive", is_archive=True)


def _comments_for(user, post):
    """The comments this user may see: visible ones, their own held ones, and for
    moderators every comment that waits for a decision."""
    shown = Q(status=Comment.Status.VISIBLE)
    if user.is_authenticated:
        # Authors keep seeing their own held and hidden comments, with the reason.
        shown |= Q(author=user)
        if user.has_perm("pulse.hide_comment"):
            shown |= Q(status=Comment.Status.HELD)
    return post.comments.filter(shown).select_related("author__university")


def _render_post(request, post, comment_form=None):
    liked, followed = _user_marks(request.user, [post])
    comments = list(_comments_for(request.user, post))
    reported = set()
    if request.user.is_authenticated:
        reported = set(
            CommentReport.objects.filter(reporter=request.user, comment__in=comments)
            .values_list("comment_id", flat=True)
        )
    return render(request, "pulse/post_detail.html", {
        "post": post, "liked": liked, "followed": followed,
        "comments": comments,
        "reported": reported,
        "comment_form": comment_form or CommentForm(user=request.user),
        "removal_reasons": Comment.RemovalReason.choices,
        "can_moderate": request.user.has_perm("pulse.hide_comment"),
        "approvable": {
            c.pk for c in comments
            if c.status != Comment.Status.VISIBLE and services.can_approve_comment(request.user, c)
        },
    })


def post_detail(request, pk):
    post = get_object_or_404(_with_counts(Post.objects.all()), pk=pk)
    visible = post.status in (Post.Status.PUBLISHED, Post.Status.ARCHIVED)
    is_owner = request.user.is_authenticated and post.author_id == request.user.pk
    if not visible and not is_owner and not request.user.is_staff:
        return render(request, "pulse/not_found.html", status=404)
    return _render_post(request, post)


def _back(request, post):
    next_url = request.POST.get("next") or request.GET.get("next")
    if next_url and url_has_allowed_host_and_scheme(next_url, {request.get_host()}, request.is_secure()):
        return redirect(next_url)
    return redirect(post.get_absolute_url())


@login_required
@require_POST
def like(request, pk):
    post = get_object_or_404(Post.objects.published(), pk=pk)
    services.toggle_like(request.user, post)
    return _back(request, post)


@login_required
@require_POST
def follow(request, pk):
    post = get_object_or_404(Post.objects.published(), pk=pk)
    if not post.can_follow:
        messages.info(request, _("This post has no upcoming date to remind you about."))
        return _back(request, post)
    now_following = services.toggle_follow(request.user, post)
    title = post.text_in("title", (get_language() or "en")[:2])
    if now_following:
        days = " / ".join(str(d) for d in settings.PULSE_REMINDER_DAYS)
        messages.success(request, _("Bell on – we'll remind you %(days)s days before: %(title)s") % {"days": days, "title": title})
    else:
        messages.info(request, _("Bell off – no more reminders for: %(title)s") % {"title": title})
    return _back(request, post)


@login_required
def notifications(request):
    now = timezone.now()
    items = list(
        request.user.notifications.filter(channel="in_app", send_at__lte=now)
        .select_related("post")[:50]
    )
    request.user.notifications.filter(
        channel="in_app", send_at__lte=now, read_at__isnull=True
    ).update(read_at=now)
    following = (
        Follow.objects.filter(user=request.user)
        .select_related("post")
        .order_by("-created_at")
    )
    return render(request, "pulse/notifications.html", {"items": items, "following": following})


@login_required
def club_submissions(request):
    """A club account's own submitted posts with their status, and the submit form."""
    if not request.user.can_submit_posts:
        return HttpResponseForbidden(_("Only members of a verified student club can submit posts."))
    if request.method == "POST":
        form = ClubPostForm(request.POST, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, _("Sent for approval. You'll see the status below."))
            return redirect("pulse:club_submissions")
    else:
        form = ClubPostForm(user=request.user)
    posts = Post.objects.filter(author=request.user).order_by("-created_at")
    return render(request, "pulse/club_submissions.html", {"form": form, "posts": posts})


# --- comments -------------------------------------------------------------------


def _to_comments(post):
    return redirect(post.get_absolute_url() + "#comments")


@login_required
@require_POST
def comment_add(request, pk):
    post = get_object_or_404(_with_counts(Post.objects.published()), pk=pk)
    if not post.comments_open:
        messages.error(request, _("Comments are closed on this post."))
        return _to_comments(post)
    form = CommentForm(request.POST, user=request.user)
    if form.is_valid():
        if form.cleaned_data.get("accept_rules"):
            request.user.accept_rules()
        try:
            comment = services.add_comment(request.user, post, form.cleaned_data["body"])
        except services.CommentRefused as refused:
            form.add_error("body", str(refused))
        else:
            if comment.status == Comment.Status.HELD:
                messages.info(
                    request,
                    _("Your comment will appear once a moderator has checked it. Only you can see it for now."),
                )
            return _to_comments(post)
    # Show the page again with the text the student wrote and what was wrong with it.
    return _render_post(request, post, comment_form=form)


@login_required
@require_POST
def comment_delete(request, pk):
    """Students delete their own comments. Moderators hide comments instead (comment_moderate)."""
    comment = get_object_or_404(Comment.objects.select_related("post"), pk=pk, author=request.user)
    comment.delete()
    messages.info(request, _("Your comment was deleted."))
    return _to_comments(comment.post)


@login_required
@require_POST
def comment_report(request, pk):
    comment = get_object_or_404(
        Comment.objects.select_related("post"), pk=pk, status=Comment.Status.VISIBLE
    )
    if comment.author_id == request.user.pk:
        return HttpResponseForbidden(_("You can't report your own comment. You can delete it."))
    services.report_comment(request.user, comment)
    messages.success(request, _("Thanks. A moderator will look at that comment."))
    return _to_comments(comment.post)


@login_required
@require_POST
def comment_moderate(request, pk):
    """A moderator hides a comment, or approves one that was waiting."""
    if not request.user.has_perm("pulse.hide_comment"):
        return HttpResponseForbidden(_("Only moderators can do this."))
    comment = get_object_or_404(Comment.objects.select_related("post", "author"), pk=pk)
    if request.POST.get("action") == "approve":
        if not services.can_approve_comment(request.user, comment):
            return HttpResponseForbidden(_("Only a superadmin can approve a comment written by a moderator."))
        services.set_comment_status(comment, Comment.Status.VISIBLE, request.user)
        messages.success(request, _("Comment approved. Everyone can see it now."))
    else:
        services.set_comment_status(
            comment, Comment.Status.HIDDEN, request.user,
            reason=request.POST.get("reason", ""), note=request.POST.get("note", ""),
        )
        messages.info(
            request,
            _("Comment hidden (%(reason)s). The author sees the reason. "
              "You can restore it in the admin panel (Comments).") % {"reason": comment.get_removal_reason_display()},
        )
    return _to_comments(comment.post)


def rules(request):
    from datetime import date
    return render(request, "pulse/rules.html", {
        "updated": date.fromisoformat(settings.PULSE_RULES_VERSION),
        "reasons": Comment.RemovalReason.choices,
        "max_links": settings.PULSE_COMMENT_MAX_LINKS,
        "automatic_check": bool(settings.PULSE_COMMENT_CLASSIFIER),
    })
