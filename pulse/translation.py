"""
Machine translation of posts into the site's languages (English, Croatian, Italian).

Translations are made once, stored on the post (Post.translations) and shown from the
database, so pages open at once in the visitor's language.

Which service translates:
- DeepL, when DEEPL_API_KEY is set (recommended for the live site; free plan: 500,000
  characters a month, keys ending in ":fx" use the free API).
- Otherwise Google Translate's public web endpoint. It needs no key and is fine for
  development and testing, but it has no guarantees and may stop working.

    python manage.py translate_posts          # translate posts that miss a translation
"""
import re
import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

TIMEOUT = 20
CHUNK = 4000  # characters per request; longer texts are split at paragraph breaks
DEEPL_TARGETS = {"en": "EN-GB", "hr": "HR", "it": "IT"}


class TranslationError(Exception):
    pass


def site_languages():
    return [code for code, _ in settings.LANGUAGES]


def _chunks(text):
    """Split text into pieces of at most CHUNK characters, at paragraph or line breaks."""
    if len(text) <= CHUNK:
        return [text]
    pieces, current = [], ""
    for paragraph in text.split("\n"):
        while len(paragraph) > CHUNK:  # a single huge paragraph: cut it
            pieces.append(paragraph[:CHUNK])
            paragraph = paragraph[CHUNK:]
        if len(current) + len(paragraph) + 1 > CHUNK:
            pieces.append(current)
            current = paragraph
        else:
            current = f"{current}\n{paragraph}" if current else paragraph
    if current:
        pieces.append(current)
    return pieces


def _google(text, target, source):
    response = requests.post(
        "https://translate.googleapis.com/translate_a/single",
        params={"client": "gtx", "sl": source or "auto", "tl": target, "dt": "t"},
        data={"q": text},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    data = response.json()
    return "".join(part[0] for part in data[0] if part and part[0])


def _deepl(text, target, source):
    key = settings.DEEPL_API_KEY
    host = "api-free.deepl.com" if key.endswith(":fx") else "api.deepl.com"
    payload = {"text": [text], "target_lang": DEEPL_TARGETS.get(target, target.upper())}
    if source:
        payload["source_lang"] = source.upper()
    response = requests.post(
        f"https://{host}/v2/translate",
        headers={"Authorization": f"DeepL-Auth-Key {key}"},
        json=payload,
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    return response.json()["translations"][0]["text"]


# Names a machine translator gets wrong. Croatian keeps the Italian spelling of Calabria.
_TERMS = {
    "hr": [(re.compile(r"\bKalabrija\b"), "Calabria"), (re.compile(r"\bKalabrij"), "Calabrij"),
           (re.compile(r"\bkalabrij"), "calabrij")],
}


def fix_terms(text, lang):
    """Applies the fixed spellings above to a translated text."""
    for pattern, replacement in _TERMS.get((lang or "")[:2], []):
        text = pattern.sub(replacement, text)
    return text


def translate_text(text, target, source=None):
    """Translate one text. Raises TranslationError when the service can't be reached."""
    if not text or not text.strip():
        return text
    service = _deepl if getattr(settings, "DEEPL_API_KEY", "") else _google
    try:
        return fix_terms("".join(service(piece, target, source) for piece in _chunks(text)), target)
    except (requests.RequestException, ValueError, KeyError, IndexError) as exc:
        raise TranslationError(f"Translation into {target} failed: {exc}") from exc


def translate_post(post, languages=None, force=False):
    """Fill post.translations for every site language except the post's own, and save it.

    Returns the languages that were translated. Already translated languages are skipped
    unless force is set. Stops at the first error and keeps what was done so far.
    """
    languages = languages or site_languages()
    translations = dict(post.translations or {})
    done = []
    try:
        for lang in languages:
            if lang == post.language or (lang in translations and not force):
                continue
            translations[lang] = {
                field: translate_text(getattr(post, field) or "", lang, post.language or None)
                for field in post.TRANSLATED_FIELDS
            }
            done.append(lang)
    finally:
        if done:
            post.translations = translations
            post.save(update_fields=["translations"])
    return done


def translate_missing(queryset, log=None):
    """Translate every post in queryset that misses a translation. Returns (posts done, errors)."""
    count, errors = 0, []
    for post in queryset:
        missing = [lang for lang in site_languages() if lang != post.language and lang not in (post.translations or {})]
        if not missing:
            continue
        try:
            translate_post(post, missing)
            count += 1
            if log:
                log(f"  translated: {post.title[:70]}")
        except TranslationError as exc:
            errors.append(f"{post.title[:60]}: {exc}")
            logger.warning("Could not translate post %s: %s", post.pk, exc)
            if len(errors) >= 3 and count == 0:
                errors.append("Stopped: the translation service seems unreachable.")
                break
    return count, errors
