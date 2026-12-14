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


# Fields of study: what students pick in the feed's Faculty filter. They are shared by all
# universities, so "IT & computer science" shows posts from FPMOZ, FSRE, DeMaCS and DIMES.
# Each entry: (slug, name, match pattern). The pattern (case ignored) finds the field in a
# post's text, in Croatian, Italian or English.
STUDY_FIELDS = [
    ("agriculture-food", "Agriculture & food technology",
     r"agronom\w*|poljoprivred\w*|prehramben\w*|agricolt\w*|agricultur\w*|food\s+(science|technology)|alimentar\w*"),
    ("arts-design", "Arts & design",
     r"likovn\w*|umjetnost\w*|glazb\w*|dizajn\w*|\barts?\b|\bdesign\b|\bmusica\b|\bmusic\b|teatr\w*|theatre|\bcinema\b"),
    ("biology-biotechnology", "Biology & biotechnology",
     r"biolog\w*|biotehnolog\w*|biotecnolog\w*|biotechnolog\w*|bioengineering|bioinženjer\w*|biomedic\w*|genetik\w*|genetic\w*"),
    ("chemistry", "Chemistry",
     r"kemij\w*|kemičar\w*|chimic\w*|chemistry|chemical"),
    ("civil-engineering-architecture", "Civil engineering & architecture",
     r"građevin\w*|arhitekt\w*|geodez\w*|ingegneria\s+civile|civil\s+engineering|architett\w*|architecture"),
    ("computer-electrical-engineering", "Computer & electrical engineering",
     r"računarstv\w*|elektrotehn\w*|elettronic\w*|electronic\w*|electrical\s+engineering|computer\s+engineering|ingegneria\s+informatica|telekomunikac\w*|telecomunicazion\w*"),
    ("economics-business", "Economics & business",
     r"ekonom\w*|econom\w*|\bbusiness\b|aziendal\w*|\bmanagement\b|menadžment\w*|\bfinanc\w*|finanz\w*|statistic\w*|statistik\w*|marketing"),
    ("education", "Education & teaching",
     r"odgoj\w*|pedagog\w*|učiteljsk\w*|nastavničk\w*|scienze\s+dell['’]educazione|formazione\s+primaria|teacher\s+(training|education)|educational\s+sciences?"),
    ("environmental-science", "Environmental science",
     r"okoliš\w*|ambiental\w*|\bambiente\b|environmental|ekolog\w*|ecolog\w*|klimat\w*|\bclimate\b"),
    ("health-sciences", "Health sciences",
     r"zdravstven\w*|sestrinstv\w*|fizioterap\w*|primaljstv\w*|\bnursing\b|physiotherap\w*|health\s+sciences?|infermier\w*|nutrizion\w*|nutrition"),
    ("humanities-languages", "Humanities & languages",
     r"filozof\w*|filolog\w*|književn\w*|lingvist\w*|kroatist\w*|anglist\w*|germanist\w*|talijanist\w*|umanistic\w*|humanities|linguistic\w*|literature|letteratur\w*|philosoph\w*"),
    ("it-computer-science", "IT & computer science",
     r"informati\w*|računalstv\w*|computer\s+science|programir\w*|programming|\bsoftware\b|data\s+science|umjetn\w*\s+inteligencij\w*|artificial\s+intelligence|intelligenza\s+artificiale|hackathon|\bcyber"),
    ("law", "Law",
     r"pravn\w*\s+(fakultet|znanost|studij)\w*|pravnik\w*|\blaw\b|\blegal\b|giurisprud\w*|giuridic\w*|\bdiritto\b"),
    ("mathematics-physics", "Mathematics & physics",
     r"matemati\w*|mathemat\w*|fizik\w*|\bfisica\b|physics"),
    ("mechanical-industrial-engineering", "Mechanical & industrial engineering",
     r"strojarstv\w*|meccanic\w*|mechanical|ingegneria\s+gestionale|management\s+engineering|industrial\s+engineering|energy\s+engineering|mehatronik\w*|mechatronic\w*"),
    ("medicine", "Medicine",
     r"\bmedicin\w*|\bmedical\b|\bmedico\b|liječni\w*"),
    ("pharmacy", "Pharmacy",
     r"farmac\w*|pharma\w*"),
    ("social-political-sciences", "Social & political sciences",
     r"politi\w*\s+znanost\w*|sociolog\w*|psiholog\w*|novinarstv\w*|komunikolog\w*|psycholog\w*|political\s+science|scienze\s+politiche|social\s+work|servizio\s+sociale|journalism|media\s+studies"),
    ("theology", "Theology",
     r"teolog\w*|katehet\w*|theolog\w*"),
    ("traffic-logistics", "Traffic & logistics",
     r"\bpromet\w*|logistik\w*|logistics|logistica|\btransport\w*|trasport\w*"),
]

# Which fields each faculty teaches, by (university short name, faculty name).
# A post with a faculty but no field named in its text gets these fields.
FACULTY_FIELDS = {
    ("SUM", "Agronomski i prehrambeno-tehnološki fakultet"): ["agriculture-food"],
    ("SUM", "Ekonomski fakultet"): ["economics-business"],
    ("SUM", "Fakultet građevinarstva, arhitekture i geodezije"): ["civil-engineering-architecture"],
    ("SUM", "Fakultet prirodoslovno-matematičkih i odgojnih znanosti"): [
        "it-computer-science", "mathematics-physics", "biology-biotechnology", "chemistry", "education"],
    ("SUM", "Fakultet strojarstva, računarstva i elektrotehnike"): [
        "mechanical-industrial-engineering", "computer-electrical-engineering", "it-computer-science"],
    ("SUM", "Fakultet zdravstvenih studija"): ["health-sciences"],
    ("SUM", "Farmaceutski fakultet"): ["pharmacy"],
    ("SUM", "Filozofski fakultet"): ["humanities-languages", "social-political-sciences", "education"],
    ("SUM", "Medicinski fakultet"): ["medicine"],
    ("SUM", "Pravni fakultet"): ["law"],
    ("SUM", "Akademija likovnih umjetnosti"): ["arts-design"],
    ("SUM", "Sveučilišni odjel: Promet i logistika"): ["traffic-logistics"],
    ("SUM", "Teološko-katehetski institut"): ["theology"],
    ("UNICAL", "Dipartimento di Chimica e Tecnologie Chimiche"): ["chemistry"],
    ("UNICAL", "Dipartimento di Matematica e Informatica"): ["mathematics-physics", "it-computer-science"],
    ("UNICAL", "Dipartimento di Economia, Statistica e Finanza"): ["economics-business"],
    ("UNICAL", "Dipartimento di Farmacia e Scienze della Salute e della Nutrizione"): [
        "pharmacy", "health-sciences"],
    ("UNICAL", "Dipartimento di Ingegneria dell'Ambiente"): ["environmental-science"],
    ("UNICAL", "Dipartimento di Biologia, Ecologia e Scienze della Terra"): [
        "biology-biotechnology", "environmental-science"],
    ("UNICAL", "Dipartimento di Culture, Educazione e Società"): ["education", "humanities-languages"],
    ("UNICAL", "Dipartimento di Ingegneria Meccanica, Energetica e Gestionale"): [
        "mechanical-industrial-engineering"],
    ("UNICAL", "Dipartimento di Ingegneria Informatica, Modellistica, Elettronica e Sistemistica"): [
        "computer-electrical-engineering", "it-computer-science"],
    ("UNICAL", "Dipartimento di Ingegneria Civile"): ["civil-engineering-architecture"],
    ("UNICAL", "Dipartimento di Scienze Aziendali e Giuridiche"): ["law", "economics-business"],
    ("UNICAL", "Dipartimento di Scienze Politiche e Sociali"): ["social-political-sciences"],
    ("UNICAL", "Dipartimento di Studi Umanistici"): ["humanities-languages", "arts-design"],
    ("UNICAL", "Dipartimento di Fisica"): ["mathematics-physics"],
}


def matching_fields(text, candidates):
    """Every candidate field whose match_pattern is found in text."""
    if not text:
        return []
    return [
        field for field in candidates
        if (field.match_pattern or "").strip() and re.search(field.match_pattern, text, re.IGNORECASE)
    ]


def fields_for(text, faculty, all_fields):
    """The fields of study for a post: those named in its text, otherwise its faculty's fields."""
    found = matching_fields(text, all_fields)
    if found:
        return found
    if faculty is not None:
        return list(faculty.fields.all())
    return []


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


def load_reference_data(University, Faculty, StudyField=None):
    """Add missing fields of study, set countries and add missing faculties.

    Takes the model classes so a data migration can pass its historical models.
    Existing rows are never overwritten, so changes made in the admin panel stay; a faculty
    only gets its fields of study when it has none yet.
    Returns the number of faculties added.
    """
    fields = {}
    if StudyField is not None:
        for slug, name, pattern in STUDY_FIELDS:
            fields[slug], _ = StudyField.objects.get_or_create(
                slug=slug, defaults={"name": name, "match_pattern": pattern},
            )
    added = 0
    for uni in University.objects.all():
        country = UNIVERSITY_COUNTRIES.get(uni.short_name)
        if country and not uni.country:
            uni.country = country
            uni.save(update_fields=["country"])
        for short, name, website, pattern in FACULTIES.get(uni.short_name, []):
            faculty, created = Faculty.objects.get_or_create(
                university=uni, name=name,
                defaults={"short_name": short, "website": website, "match_pattern": pattern},
            )
            added += created
            slugs = FACULTY_FIELDS.get((uni.short_name, name), [])
            if fields and slugs and not faculty.fields.exists():
                faculty.fields.set([fields[slug] for slug in slugs if slug in fields])
    return added
