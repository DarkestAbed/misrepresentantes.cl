"""Schema smoke tests for SQLModel models."""
from __future__ import annotations

from app.models import (
    AttendanceSession,
    AttendanceSummary,
    Commune,
    ContactKind,
    Fact,
    Initiative,
    InitiativeKind,
    Office,
    OfficeCode,
    OfficeLevel,
    Pact,
    Party,
    Province,
    Region,
    Representative,
    RepresentativeContact,
    RepresentativeStatus,
    RollCall,
    SeedRun,
    SocialAccount,
    SocialPlatform,
    Vote,
    VotePosition,
    WorkSummary,
    WorkTheme,
    Chamber,
)


def test_models_importable():
    assert Office.__tablename__ == "offices"
    assert Party.__tablename__ == "parties"
    assert Representative.__tablename__ == "representatives"
    assert RepresentativeContact.__tablename__ == "representative_contacts"
    assert SocialAccount.__tablename__ == "social_accounts"
    assert RollCall.__tablename__ == "roll_calls"
    assert Vote.__tablename__ == "votes"
    assert AttendanceSession.__tablename__ == "attendance_sessions"
    assert AttendanceSummary.__tablename__ == "attendance_summaries"
    assert Initiative.__tablename__ == "initiatives"
    assert WorkSummary.__tablename__ == "work_summaries"
    assert Fact.__tablename__ == "facts"
    assert SeedRun.__tablename__ == "seed_runs"
    assert Region.__tablename__ == "regions"
    assert Province.__tablename__ == "provinces"
    assert Commune.__tablename__ == "communes"
    assert Pact.__tablename__ == "pacts"


def test_office_codes_complete():
    assert OfficeCode.DIPUTADO.value == "DIPUTADO"
    assert OfficeCode.SENADOR.value == "SENADOR"
    assert OfficeCode.ALCALDE.value == "ALCALDE"
    assert OfficeCode.CONCEJAL.value == "CONCEJAL"
    assert OfficeCode.GOBERNADOR_REGIONAL.value == "GOBERNADOR_REGIONAL"
    assert OfficeCode.CONSEJERO_REGIONAL.value == "CONSEJERO_REGIONAL"
    assert len(list(OfficeCode)) == 6


def test_levels():
    assert OfficeLevel.NACIONAL.value == "NACIONAL"
    assert OfficeLevel.REGIONAL.value == "REGIONAL"
    assert OfficeLevel.COMUNAL.value == "COMUNAL"


def test_representative_status():
    assert RepresentativeStatus.EN_EJERCICIO.value == "EN_EJERCICIO"
    assert RepresentativeStatus.CESADO.value == "CESADO"


def test_contact_and_social():
    assert ContactKind.EMAIL_PRIMARY.value == "EMAIL_PRIMARY"
    assert SocialPlatform.TWITTER.value == "TWITTER"


def test_chambers_and_positions():
    assert Chamber.CAMARA.value == "CAMARA"
    assert VotePosition.AFIRMATIVO.value == "AFIRMATIVO"


def test_initiative_and_theme():
    assert InitiativeKind.PROYECTO_LEY.value == "PROYECTO_LEY"
    assert WorkTheme.SEGURIDAD.value == "SEGURIDAD"
