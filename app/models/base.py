"""Shared SQLModel base, enums, and timestamp mixin."""

from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import DateTime, func
from sqlmodel import Field, SQLModel


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin(SQLModel):
    created_at: datetime = Field(
        default_factory=_utcnow,
        sa_type=DateTime(timezone=False),
        sa_column_kwargs={"server_default": func.now(), "nullable": False},
    )
    updated_at: datetime = Field(
        default_factory=_utcnow,
        sa_type=DateTime(timezone=False),
        sa_column_kwargs={
            "server_default": func.now(),
            "onupdate": func.now(),
            "nullable": False,
        },
    )


# --- Enums ---

class OfficeCode(str, Enum):
    DIPUTADO = "DIPUTADO"
    SENADOR = "SENADOR"
    ALCALDE = "ALCALDE"
    CONCEJAL = "CONCEJAL"
    GOBERNADOR_REGIONAL = "GOBERNADOR_REGIONAL"
    CONSEJERO_REGIONAL = "CONSEJERO_REGIONAL"


class OfficeLevel(str, Enum):
    NACIONAL = "NACIONAL"
    REGIONAL = "REGIONAL"
    COMUNAL = "COMUNAL"


class RepresentativeStatus(str, Enum):
    ELECTO = "ELECTO"
    EN_EJERCICIO = "EN_EJERCICIO"
    CESADO = "CESADO"
    RENUNCIO = "RENUNCIO"
    FALLECIO = "FALLECIO"


class ContactKind(str, Enum):
    EMAIL_PRIMARY = "EMAIL_PRIMARY"
    EMAIL_INSTITUCIONAL = "EMAIL_INSTITUCIONAL"
    PHONE = "PHONE"
    WEBSITE = "WEBSITE"


class SocialPlatform(str, Enum):
    TWITTER = "TWITTER"
    INSTAGRAM = "INSTAGRAM"
    FACEBOOK = "FACEBOOK"
    TIKTOK = "TIKTOK"
    YOUTUBE = "YOUTUBE"
    LINKEDIN = "LINKEDIN"


class Chamber(str, Enum):
    CAMARA = "CAMARA"
    SENADO = "SENADO"
    CONSEJO_REGIONAL = "CONSEJO_REGIONAL"
    CONCEJO_MUNICIPAL = "CONCEJO_MUNICIPAL"


class VotePosition(str, Enum):
    AFIRMATIVO = "AFIRMATIVO"
    NEGATIVO = "NEGATIVO"
    ABSTENCION = "ABSTENCION"
    DISPENSADO = "DISPENSADO"
    AUSENTE = "AUSENTE"


class InitiativeKind(str, Enum):
    PROYECTO_LEY = "PROYECTO_LEY"
    MOCION = "MOCION"
    INTERPELACION = "INTERPELACION"
    AUDIENCIA = "AUDIENCIA"
    OTRO = "OTRO"


class WorkTheme(str, Enum):
    SEGURIDAD = "SEGURIDAD"
    SALUD = "SALUD"
    EDUCACION = "EDUCACION"
    ECONOMIA = "ECONOMIA"
    MEDIO_AMBIENTE = "MEDIO_AMBIENTE"
    TRABAJO = "TRABAJO"
    VIVIENDA = "VIVIENDA"
    TRANSPORTE = "TRANSPORTE"
    CULTURA = "CULTURA"
    OTRO = "OTRO"
