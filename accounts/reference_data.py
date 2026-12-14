"""
Reference data: the country of each university and the list of faculties / departments.

Used by a data migration (so existing databases get it on `migrate`), by setup_sources and
by seed_demo. Edit the lists here to add a university's faculties; admins can also add or
change faculties later in the admin panel.

Sources for the lists (checked December 2026):
- SUM: the University of Mostar student guide 2022/23 (sum.ba/dokumenti/vodic20222023.pdf).
- UNICAL: the 14 departments listed in the EUPeace UNICAL fact sheet and on unical.it.
"""
import re

# short_name of a University -> ISO 3166 country code ("EU" = the alliance itself)
UNIVERSITY_COUNTRIES = {
    "SUM": "BA",
    "UNICAL": "IT",
    "EUPeace": "EU",
}

# Country codes students can filter by. Covers the EUPeace partners and the rest of Europe,
# so adding a university later needs no code change.
COUNTRY_CHOICES = [
    ("EU", "EUPeace (Europe-wide)"),
    ("AL", "Albania"), ("AT", "Austria"), ("BA", "Bosnia and Herzegovina"), ("BE", "Belgium"),
    ("BG", "Bulgaria"), ("CH", "Switzerland"), ("CY", "Cyprus"), ("CZ", "Czechia"),
    ("DE", "Germany"), ("DK", "Denmark"), ("EE", "Estonia"), ("ES", "Spain"), ("FI", "Finland"),
    ("FR", "France"), ("GR", "Greece"), ("HR", "Croatia"), ("HU", "Hungary"), ("IE", "Ireland"),
    ("IT", "Italy"), ("LT", "Lithuania"), ("LU", "Luxembourg"), ("LV", "Latvia"),
    ("ME", "Montenegro"), ("MK", "North Macedonia"), ("MT", "Malta"), ("NL", "Netherlands"),
    ("NO", "Norway"), ("PL", "Poland"), ("PT", "Portugal"), ("RO", "Romania"), ("RS", "Serbia"),
    ("SE", "Sweden"), ("SI", "Slovenia"), ("SK", "Slovakia"), ("TR", "Türkiye"), ("UA", "Ukraine"),
]

# Each entry: (short name, full name, website, match pattern).
# The match pattern is a regular expression (case ignored) that finds the faculty in a
# post's title, summary or text, so imported news gets its faculty automatically.
# Croatian names are matched by their stem (\w*) so "Ekonomskog fakulteta" also matches.
FACULTIES = {
    "SUM": [
        ("APTF", "Agronomski i prehrambeno-tehnološki fakultet", "https://aptf.sum.ba",
         r"\bAPTF\b|agronomsk\w*\s+i\s+prehrambeno|prehrambeno-tehnološk"),
        ("EF", "Ekonomski fakultet", "https://ef.sum.ba",
         r"ekonomsk\w*\s+fakultet"),
        ("FGAG", "Fakultet građevinarstva, arhitekture i geodezije", "https://fgag.sum.ba",
         r"\bFGAG\b|građevinarstva,?\s+arhitekture"),
        ("FPMOZ", "Fakultet prirodoslovno-matematičkih i odgojnih znanosti", "https://fpmoz.sum.ba",
         r"\bFPMOZ\b|prirodoslovno-matematičk\w*\s+i\s+odgojn"),
        ("FSRE", "Fakultet strojarstva, računarstva i elektrotehnike", "https://fsre.sum.ba",
         r"\bFSRE\b|strojarstva,?\s+računarstva"),
        ("FZS", "Fakultet zdravstvenih studija", "https://fzs.sum.ba",
         r"\bFZS\b|fakultet\w*\s+zdravstvenih\s+studija"),
        ("FARF", "Farmaceutski fakultet", "https://farf.sum.ba",
         r"\bFARF\b|farmaceutsk\w*\s+fakultet"),
        ("FF", "Filozofski fakultet", "https://ff.sum.ba",
         r"filozofsk\w*\s+fakultet"),
        ("MEF", "Medicinski fakultet", "https://mef.sum.ba",
         r"\bMEF\b|medicinsk\w*\s+fakultet"),
        ("PF", "Pravni fakultet", "https://pf.sum.ba",
         r"pravn\w*\s+fakultet"),
        ("ALU", "Akademija likovnih umjetnosti", "https://alu.sum.ba",
         r"\bALU\b|akademij\w*\s+likovnih\s+umjetnosti"),
        ("", "Sveučilišni odjel: Promet i logistika", "",
         r"promet\w*\s+i\s+logistik"),
        ("", "Teološko-katehetski institut", "",
         r"teološko-katehetsk"),
    ],
    "UNICAL": [
        ("CTC", "Dipartimento di Chimica e Tecnologie Chimiche", "",
         r"\bCTC\b|chimica\s+e\s+tecnologie\s+chimiche|chemistry\s+and\s+chemical\s+technolog"),
        ("DeMaCS", "Dipartimento di Matematica e Informatica", "",
         r"\bDeMaCS\b|dipartimento\s+di\s+matematica\s+e\s+informatica|mathematics\s+and\s+computer\s+science"),
        ("DESF", "Dipartimento di Economia, Statistica e Finanza", "",
         r"\bDESF\b|economia,?\s+statistica\s+e\s+finanza|economics,?\s+statistics\s+and\s+finance"),
        ("DFSSN", "Dipartimento di Farmacia e Scienze della Salute e della Nutrizione", "",
         r"\bDFSSN\b|farmacia\s+e\s+scienze\s+della\s+salute|pharmacy\s+and\s+health"),
        ("DIAm", "Dipartimento di Ingegneria dell'Ambiente", "",
         r"\bDIAm\b|ingegneria\s+dell['’]ambiente|environmental\s+engineering"),
        ("DiBEST", "Dipartimento di Biologia, Ecologia e Scienze della Terra", "",
         r"\bDiBEST\b|biologia,?\s+ecologia|biology,?\s+ecology"),
        ("DiCES", "Dipartimento di Culture, Educazione e Società", "",
         r"\bDiCES\b|culture,?\s+educazione\s+e\s+società|cultures?,?\s+education\s+and\s+society"),
        ("DIMEG", "Dipartimento di Ingegneria Meccanica, Energetica e Gestionale",
         "https://dimeg.unical.it",
         r"\bDIMEG\b|ingegneria\s+meccanica,?\s+energetica|mechanical,?\s+energy\s+and\s+management"),
        ("DIMES", "Dipartimento di Ingegneria Informatica, Modellistica, Elettronica e Sistemistica", "",
         r"\bDIMES\b|ingegneria\s+informatica,?\s+modellistica"),
        ("DINCI", "Dipartimento di Ingegneria Civile", "",
         r"\bDINCI\b|ingegneria\s+civile|civil\s+engineering"),
        ("DiScAG", "Dipartimento di Scienze Aziendali e Giuridiche", "",
         r"\bDiScAG\b|scienze\s+aziendali\s+e\s+giuridiche|business\s+and\s+legal\s+sciences"),
        ("DiSPeS", "Dipartimento di Scienze Politiche e Sociali", "",
         r"\bDiSPeS\b|scienze\s+politiche\s+e\s+sociali|political\s+and\s+social\s+sciences"),
        ("DiSU", "Dipartimento di Studi Umanistici", "",
         r"\bDiSU\b|studi\s+umanistici|humanistic\s+studies"),
        ("FIS", "Dipartimento di Fisica", "",
         r"dipartimento\s+di\s+fisica|department\s+of\s+physics"),
    ],
}


def matching_faculty(text, candidates):
    """Return the one candidate whose match_pattern is found in text, or None.

    candidates: objects with a `match_pattern` attribute (Faculty rows, also historical ones
    in migrations). When two or more faculties match, the post is about several of them, so
    none is picked and an editor can choose.
    """
    if not text:
        return None
    found = []
    for faculty in candidates:
        pattern = (faculty.match_pattern or "").strip()
        if pattern and re.search(pattern, text, re.IGNORECASE):
            found.append(faculty)
    return found[0] if len(found) == 1 else None


def load_reference_data(University, Faculty):
    """Set countries and add missing faculties for the universities that exist.

    Takes the model classes so a data migration can pass its historical models.
    Existing faculties are never overwritten, so changes made in the admin panel stay.
    Returns the number of faculties added.
    """
    added = 0
    for uni in University.objects.all():
        country = UNIVERSITY_COUNTRIES.get(uni.short_name)
        if country and not uni.country:
            uni.country = country
            uni.save(update_fields=["country"])
        for short, name, website, pattern in FACULTIES.get(uni.short_name, []):
            _, created = Faculty.objects.get_or_create(
                university=uni, name=name,
                defaults={"short_name": short, "website": website, "match_pattern": pattern},
            )
            added += created
    return added
