import datetime

LEGAL_STATUS_ASSOCIATION = "association"
LEGAL_STATUS_COOPERATIVE = "coop"
LEGAL_STATUS_COMPANY = "company"

LEGAL_STATUS_OPTIONS = [
    (LEGAL_STATUS_ASSOCIATION, "Verein"),
    (LEGAL_STATUS_COOPERATIVE, "Genossenschaft"),
    (LEGAL_STATUS_COMPANY, "Unternehmen (Einzel/GbR)"),
]

NOTICE_PERIOD_END_OF_MONTH = "month"
NOTICE_PERIOD_END_OF_QUARTER = "quarter"
NOTICE_PERIOD_END_OF_YEAR = "year"

NOTICE_PERIOD_END_OF_OPTIONS = [
    (NOTICE_PERIOD_END_OF_MONTH, "Monatsende"),
    (NOTICE_PERIOD_END_OF_QUARTER, "Quartalsende"),
    (NOTICE_PERIOD_END_OF_YEAR, "Jahresende"),
]

TEST_DATE_OVERRIDE_DISABLED = "disabled"
TEST_DATE_OVERRIDE_FIRST_DAY_THIS_YEAR = "first_day_this_year"
TEST_DATE_OVERRIDE_OCTOBER_TENTH_THIS_YEAR = "october_tenth_this_year"
TEST_DATE_OVERRIDE_DECEMBER_FIFTEENTH_THIS_YEAR = "december_fifteenth_this_year"
TEST_DATE_OVERRIDE_LAST_MINUTE_OF_THIS_YEAR = "last_minute_this_year"
TEST_DATE_OVERRIDE_END_OF_FIRST_DAY_NEXT_YEAR = "end_of_first_day_next_year"
TEST_DATE_OVERRIDE_MANUAL = "manual"

TEST_DATE_OVERRIDE_OPTIONS = [
    (TEST_DATE_OVERRIDE_DISABLED, "Nicht festgelegt"),
    (TEST_DATE_OVERRIDE_FIRST_DAY_THIS_YEAR, "01.01. dieses Jahr, 23:59 Uhr"),
    (TEST_DATE_OVERRIDE_OCTOBER_TENTH_THIS_YEAR, "10.10. dieses Jahr, 09 Uhr"),
    (TEST_DATE_OVERRIDE_DECEMBER_FIFTEENTH_THIS_YEAR, "15.12. dieses Jahr, 09 Uhr"),
    (TEST_DATE_OVERRIDE_LAST_MINUTE_OF_THIS_YEAR, "31.12. dieses Jahr, 23:59 Uhr"),
    (TEST_DATE_OVERRIDE_END_OF_FIRST_DAY_NEXT_YEAR, "01.01. nächstes Jahr, 23:59 Uhr"),
    (TEST_DATE_OVERRIDE_MANUAL, "Manuell"),
]

THEME_BIOTOP = "biotop"
THEME_WIRGARTEN = "wirgarten"
THEME_L2G = "l2g"
THEME_MM = "mm"
THEME_HUMUSWERKSTATT = "huw"
THEME_ERNTEUNIONOST = "ernteunion_ost"
THEME_KATRINGER_GRUENZEUG = "katringer"
THEME_SOLAWI_HALL = "solawi_hall"
THEME_LEISTENMUEHLE = "leistenmuehle"
THEME_GROSSHOECHBERG = "grosshoechberg"
THEME_SACHERL_TANNBERG = "sacherl_tannberg"
THEME_ALFTER = "alfter"
THEME_GKH = "gkh"
THEME_TEST = "test"
THEME_GEBAECK = "gbk"
THEME_SOLAWI_ODERSCHWALBE = "sos"
THEME_AUERGARDEN = "aug"
THEME_LANDLMUEHLE = "lnd"
THEME_SCHINKELER_HOEFE = "sch"
THEME_FALKENHOF = "fkh"
THEME_HECKENGAEU = "hkg"
THEME_ACKERNATIVE = "ack"
THEME_ACKERVIELFALT = "akv"
THEME_SUPERSCHMELZ = "sup"
THEME_VIERLANDE = "vie"
THEME_GEMUESEKOOP = "gemuesekoop"


THEME_OPTIONS = [
    (THEME_ACKERNATIVE, "Ackernative"),
    (THEME_ALFTER, "Alfter"),
    (THEME_AUERGARDEN, "Auergarden"),
    (THEME_BIOTOP, "Biotop Oberland"),
    (THEME_ERNTEUNIONOST, "Ernte Union Ost"),
    (THEME_FALKENHOF, "Falkenhof"),
    (THEME_GEBAECK, "Ge:Bäck"),
    (THEME_GKH, "GemüseKollektiv Hebenshausen"),
    (THEME_GEMUESEKOOP, "Gemüsekoop Köln e.V."),
    (THEME_GROSSHOECHBERG, "Grosshöchberg"),
    (THEME_HECKENGAEU, "Heckengäu"),
    (THEME_HUMUSWERKSTATT, "Humuswerkstatt"),
    (THEME_KATRINGER_GRUENZEUG, "Katringer Grünzeug"),
    (THEME_L2G, "L2G Dickendorf"),
    (THEME_LANDLMUEHLE, "Landlmühle"),
    (THEME_LEISTENMUEHLE, "Leistenmühle"),
    (THEME_MM, "Möllers Morgen"),
    (THEME_SACHERL_TANNBERG, "Sacherl Tannberg"),
    (THEME_SCHINKELER_HOEFE, "Schinkeler Höfe"),
    (THEME_ACKERVIELFALT, "Solawi Ackervielfalt"),
    (THEME_SOLAWI_ODERSCHWALBE, "Solawi Oderschwalbe"),
    (THEME_SOLAWI_HALL, "Solawi Hall"),
    (THEME_SUPERSCHMELZ, "Solawi Superschmelz"),
    (THEME_VIERLANDE, "Solawi Vierlande"),
    (THEME_WIRGARTEN, "WirGarten Lüneburg"),
    (THEME_TEST, "Test"),
]

EXTRA_EMAIL_CONFIRMATION_LINK_VALIDITY = datetime.timedelta(days=7)
