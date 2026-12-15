"""A starter list of blocked words in Croatian/Bosnian/Serbian, Italian and English.

A comment containing one of these (as a whole word, any capitals) waits for a moderator.
Moderators can add or remove words in the admin panel (Pulse > Blocked words).
"""
from django.db import migrations

WORDS = {
    # Croatian / Bosnian / Serbian
    "hr": [
        "idiot", "idiote", "idioti", "idiotu", "idiotkinja",
        "kreten", "kretenu", "kreteni", "kretenko",
        "debil", "debilu", "debili", "debilana",
        "glupan", "glupane", "glupača", "glupačo", "glupson",
        "budala", "budalo", "budale", "budaletina",
        "majmun", "majmune", "majmuni",
        "smeće", "ološ", "stoka", "stoko",
        "jebo", "jebem", "jebote", "jebi se", "odjebi", "jebeni", "jebena", "jebeno",
        "pička", "pičko", "pizda", "pizdo", "kurac", "kurca", "kurcu", "kurčina",
        "drkadžija", "šupak", "šupčino", "govno", "govnar", "govnaru",
        "kurva", "kurvo", "kurve", "drolja", "droljo", "flundra",
        "peder", "pederu", "pederi", "pedercina",
        "crknu", "crkni", "umri", "ubij se", "ubit ću te", "ubiću te",
        "retard", "retardu", "retardiran", "retardirana", "mongoloid",
    ],
    # Italian
    "it": [
        "idiota", "idioti", "cretino", "cretina", "cretini", "deficiente", "deficienti",
        "imbecille", "imbecilli", "stupido", "stupida", "coglione", "coglioni", "cogliona",
        "stronzo", "stronza", "stronzi", "testa di cazzo", "cazzo", "vaffanculo", "fanculo",
        "fottiti", "merda", "pezzo di merda", "puttana", "troia", "zoccola", "bastardo", "bastarda",
        "frocio", "froci", "ricchione", "mongoloide", "ritardato", "ritardata",
        "ammazzati", "crepa", "ti ammazzo",
    ],
    # English
    "en": [
        "idiot", "moron", "imbecile", "stupid", "dumbass", "retard", "retarded",
        "fuck", "fucking", "fucker", "fuck you", "motherfucker", "shit", "bullshit",
        "asshole", "bitch", "bastard", "cunt", "dick", "dickhead", "prick", "slut", "whore",
        "faggot", "fag", "kill yourself", "kys", "i will kill you",
    ],
}


def add_words(apps, schema_editor):
    BlockedWord = apps.get_model("pulse", "BlockedWord")
    for words in WORDS.values():
        for word in words:
            BlockedWord.objects.get_or_create(word=" ".join(word.casefold().split()))


def remove_words(apps, schema_editor):
    BlockedWord = apps.get_model("pulse", "BlockedWord")
    every = {" ".join(w.casefold().split()) for words in WORDS.values() for w in words}
    BlockedWord.objects.filter(word__in=every).delete()


class Migration(migrations.Migration):
    dependencies = [("pulse", "0011_post_translations")]
    operations = [migrations.RunPython(add_words, remove_words)]
