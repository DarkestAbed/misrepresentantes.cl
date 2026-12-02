"""Fixed reference data the loader needs besides the two CSV inputs."""

from __future__ import annotations

from typing import TypedDict


class OfficeRef(TypedDict):
    code: str
    name: str
    level: str


class PartyRef(TypedDict):
    name: str
    abbreviation: str
    color_hex: str | None
    spectrum: str | None


# `level` names the constituency the office is elected in. List order is display
# order: offices get ids in this order and pages sort by office id.
OFFICES: list[OfficeRef] = [
    {"code": "ALCALDE", "name": "Alcalde", "level": "comuna"},
    {"code": "CONCEJAL", "name": "Concejal", "level": "comuna"},
    {"code": "GOBERNADOR", "name": "Gobernador Regional", "level": "region"},
    {"code": "CORE", "name": "Consejero Regional", "level": "circunscripcion_provincial"},
    {"code": "DIPUTADO", "name": "Diputado", "level": "distrito"},
    {"code": "SENADOR", "name": "Senador", "level": "circunscripcion_senatorial"},
]

# Keyed by north-to-south order, as in geography.csv's `region_order`.
REGION_ROMAN_NUMERALS: dict[int, str] = {
    1: "XV",
    2: "I",
    3: "II",
    4: "III",
    5: "IV",
    6: "V",
    7: "RM",
    8: "VI",
    9: "VII",
    10: "XVI",
    11: "VIII",
    12: "IX",
    13: "XIV",
    14: "X",
    15: "XI",
    16: "XII",
}

PARTIES: list[PartyRef] = [
    {
        "name": "Partido Comunista de Chile",
        "abbreviation": "PC",
        "color_hex": "#8B0000",
        "spectrum": "izquierda",
    },
    {
        "name": "Partido Socialista de Chile",
        "abbreviation": "PS",
        "color_hex": "#FF0000",
        "spectrum": "izquierda",
    },
    {
        "name": "Frente Amplio",
        "abbreviation": "FA",
        "color_hex": "#800080",
        "spectrum": "izquierda",
    },
    {
        "name": "Partido por la Democracia",
        "abbreviation": "PPD",
        "color_hex": "#FF4500",
        "spectrum": "centroizquierda",
    },
    {
        "name": "Partido Demócrata Cristiano",
        "abbreviation": "DC",
        "color_hex": "#006400",
        "spectrum": "centroizquierda",
    },
    {
        "name": "Partido Radical de Chile",
        "abbreviation": "PR",
        "color_hex": "#FFD700",
        "spectrum": "centroizquierda",
    },
    {
        "name": "Federación Regionalista Verde Social",
        "abbreviation": "FRVS",
        "color_hex": "#228B22",
        "spectrum": "centro",
    },
    {
        "name": "Partido Liberal de Chile",
        "abbreviation": "PL",
        "color_hex": "#FFA500",
        "spectrum": "centro",
    },
    {
        "name": "Evolución Política",
        "abbreviation": "EVO",
        "color_hex": "#FF69B4",
        "spectrum": "centroderecha",
    },
    {
        "name": "Renovación Nacional",
        "abbreviation": "RN",
        "color_hex": "#0000FF",
        "spectrum": "derecha",
    },
    {
        "name": "Unión Demócrata Independiente",
        "abbreviation": "UDI",
        "color_hex": "#00008B",
        "spectrum": "derecha",
    },
    {
        "name": "Partido Republicano",
        "abbreviation": "PRCh",
        "color_hex": "#1E90FF",
        "spectrum": "ultraderecha",
    },
    {
        "name": "Partido Nacional Libertario",
        "abbreviation": "PNL",
        "color_hex": "#4B0082",
        "spectrum": "ultraderecha",
    },
    {"name": "Demócratas", "abbreviation": "PDC", "color_hex": "#8B4513", "spectrum": "centro"},
    {
        "name": "Partido Social Cristiano",
        "abbreviation": "PSC",
        "color_hex": "#800000",
        "spectrum": "centroderecha",
    },
    {
        "name": "Partido de la Gente",
        "abbreviation": "PDG",
        "color_hex": "#FF8C00",
        "spectrum": "centro",
    },
    {
        "name": "Partido Acción Humanista",
        "abbreviation": "AH",
        "color_hex": "#2E8B57",
        "spectrum": "izquierda",
    },
    {
        "name": "Partido Popular",
        "abbreviation": "POP",
        "color_hex": "#4169E1",
        "spectrum": "izquierda",
    },
    {"name": "Igualdad", "abbreviation": "IG", "color_hex": "#708090", "spectrum": "izquierda"},
    {
        "name": "Radical Social Demócrata",
        "abbreviation": "RSD",
        "color_hex": "#A0522D",
        "spectrum": "centroizquierda",
    },
]

# Seats per diputado district (Ley 20.840; 155 in total).
DISTRICT_SEATS: dict[int, int] = {
    1: 3, 2: 3, 3: 5, 4: 5, 5: 7, 6: 8, 7: 8, 8: 8, 9: 7, 10: 8,
    11: 6, 12: 7, 13: 5, 14: 6, 15: 5, 16: 4, 17: 7, 18: 4, 19: 5, 20: 8,
    21: 5, 22: 4, 23: 7, 24: 5, 25: 4, 26: 5, 27: 3, 28: 3,
}  # fmt: skip

# Seats per senate circunscripción (SERVEL numbering; 50 in total).
SENATE_SEATS: dict[int, int] = {
    1: 2, 2: 2, 3: 3, 4: 2, 5: 3, 6: 5, 7: 5, 8: 3,
    9: 5, 10: 3, 11: 5, 12: 3, 13: 3, 14: 2, 15: 2, 16: 2,
}  # fmt: skip

# Same official scraped twice under name variants the scraper's merge missed:
# the row on the left is folded into the one on the right, which keeps its own
# values and takes the other's only where its own are empty.
DUPLICATE_ROWS: dict[str, str] = {
    "senado:rojo-edwards-silva": "bcn:José_Manuel_Rojo_Edwards_Silva",
    "senado:loreto-carvajal-ambiado": "bcn:María_Loreto_Carvajal_Ambiado",
    "camara:803": "bcn:René_Alinco_Bustos",
}
