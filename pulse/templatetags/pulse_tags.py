"""Template tags for showing posts in the visitor's language."""
from django import template
from django.utils.translation import get_language

register = template.Library()


def _wanted_language(context):
    """The language posts should be shown in, or "" for their original language."""
    if context.get("posts_original"):
        return ""
    return (get_language() or "en")[:2]


@register.simple_tag(takes_context=True)
def post_text(context, post, field):
    """{% post_text post "title" %}: the title, summary or body in the visitor's language."""
    return post.text_in(field, _wanted_language(context))


@register.simple_tag(takes_context=True)
def post_translated(context, post):
    """True when the post is being shown in a translation, not in its own language."""
    return post.is_translated_into(_wanted_language(context))
