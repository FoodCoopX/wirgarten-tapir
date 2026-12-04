from enum import Enum


class Organization(Enum):
    WIRGARTEN = "wirgarten"
    BIOTOP = "biotop"
    VEREIN = "verein"
    VIERLANDE = "vierlande"
    L2G = "l2g"
    MM = "mm"
    BAKERY = "bakery"
    SCHINKELER_HOEFE = "schinkeler_hoefe"
    SUPERSCHMELZ = "superschmelz"
    KATRINGER = "katringer"
    HALL = "hall"
    LANDLMUEHLE = "landlmuehle"
    FALKENHOF = "falkenhof"
    LEISTENMUEHLE = "leistenmuehle"
    TANNBERG = "tannberg"
    ODERSCHWALBE = "oderschwalbe"


MEMBER_IMPORT_STATUS_SKIPPED = "member_skipped"
MEMBER_IMPORT_STATUS_UPDATED = "member_updated"
MEMBER_IMPORT_STATUS_CREATED = "member_created"
