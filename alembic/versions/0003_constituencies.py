"""constituencies: districts, senate and CORE circunscripciones; real-data fields

Representatives are no longer tied to one commune: each links to the
constituency its office is elected in. Email becomes optional (most officials
publish none). seed_runs is replaced by data_releases.

Revision ID: 0003
Revises: 100f0b15531d
Create Date: 2026-12-02

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "100f0b15531d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Lets batch mode name the unnamed UNIQUE(email) constraint from 0001 on SQLite.
NAMING = {"uq": "uq_%(table_name)s_%(column_0_name)s"}


def upgrade() -> None:
    op.create_table(
        "districts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_districts_number"), "districts", ["number"], unique=True)

    op.create_table(
        "senate_circumscriptions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("region_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["region_id"], ["regions.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_senate_circumscriptions_number"),
        "senate_circumscriptions",
        ["number"],
        unique=True,
    )
    op.create_index(
        op.f("ix_senate_circumscriptions_region_id"),
        "senate_circumscriptions",
        ["region_id"],
        unique=False,
    )

    op.create_table(
        "core_circumscriptions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("region_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.ForeignKeyConstraint(["region_id"], ["regions.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("region_id", "name"),
    )
    op.create_index(
        op.f("ix_core_circumscriptions_region_id"),
        "core_circumscriptions",
        ["region_id"],
        unique=False,
    )

    with op.batch_alter_table("regions") as batch:
        batch.add_column(sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"))
        batch.create_index(batch.f("ix_regions_sort_order"), ["sort_order"], unique=False)

    with op.batch_alter_table("communes") as batch:
        batch.add_column(sa.Column("cut", sa.String(length=8), nullable=True))
        batch.add_column(sa.Column("district_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("senate_circumscription_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("core_circumscription_id", sa.Integer(), nullable=True))
        batch.create_index(batch.f("ix_communes_cut"), ["cut"], unique=True)
        batch.create_index(batch.f("ix_communes_district_id"), ["district_id"], unique=False)
        batch.create_index(
            batch.f("ix_communes_senate_circumscription_id"),
            ["senate_circumscription_id"],
            unique=False,
        )
        batch.create_index(
            batch.f("ix_communes_core_circumscription_id"),
            ["core_circumscription_id"],
            unique=False,
        )
        batch.create_foreign_key(
            "fk_communes_district_id", "districts", ["district_id"], ["id"]
        )
        batch.create_foreign_key(
            "fk_communes_senate_circumscription_id",
            "senate_circumscriptions",
            ["senate_circumscription_id"],
            ["id"],
        )
        batch.create_foreign_key(
            "fk_communes_core_circumscription_id",
            "core_circumscriptions",
            ["core_circumscription_id"],
            ["id"],
        )

    with op.batch_alter_table("representatives", naming_convention=NAMING) as batch:
        batch.drop_constraint("uq_representatives_email", type_="unique")
        batch.alter_column("email", existing_type=sa.String(length=200), nullable=True)
        batch.alter_column(
            "jurisdiction", existing_type=sa.String(length=120), type_=sa.String(length=200)
        )
        batch.alter_column("commune_id", existing_type=sa.Integer(), nullable=True)
        batch.add_column(sa.Column("pacto", sa.String(length=200), nullable=True))
        batch.add_column(sa.Column("source_url", sa.String(length=500), nullable=True))
        batch.add_column(sa.Column("source_id", sa.String(length=300), nullable=True))
        batch.add_column(sa.Column("region_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("district_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("senate_circumscription_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("core_circumscription_id", sa.Integer(), nullable=True))
        batch.create_index(batch.f("ix_representatives_email"), ["email"], unique=False)
        batch.create_index(batch.f("ix_representatives_source_id"), ["source_id"], unique=True)
        for column in (
            "region_id",
            "district_id",
            "senate_circumscription_id",
            "core_circumscription_id",
        ):
            batch.create_index(batch.f(f"ix_representatives_{column}"), [column], unique=False)
        batch.create_foreign_key("fk_representatives_region_id", "regions", ["region_id"], ["id"])
        batch.create_foreign_key(
            "fk_representatives_district_id", "districts", ["district_id"], ["id"]
        )
        batch.create_foreign_key(
            "fk_representatives_senate_circumscription_id",
            "senate_circumscriptions",
            ["senate_circumscription_id"],
            ["id"],
        )
        batch.create_foreign_key(
            "fk_representatives_core_circumscription_id",
            "core_circumscriptions",
            ["core_circumscription_id"],
            ["id"],
        )

    op.drop_index(op.f("ix_seed_runs_version"), table_name="seed_runs")
    op.drop_table("seed_runs")
    op.create_table(
        "data_releases",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("version", sa.String(length=20), nullable=False),
        sa.Column("loaded_at", sa.String(length=30), nullable=False),
        sa.Column("source_date", sa.String(length=10), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_data_releases_version"), "data_releases", ["version"], unique=False)


def downgrade() -> None:
    # Only meaningful on a DB without real data: email and commune_id become
    # required again, which real officials (no email, no commune) violate.
    op.drop_index(op.f("ix_data_releases_version"), table_name="data_releases")
    op.drop_table("data_releases")
    op.create_table(
        "seed_runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("version", sa.String(length=20), nullable=False),
        sa.Column("completed_at", sa.String(length=30), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_seed_runs_version"), "seed_runs", ["version"], unique=False)

    with op.batch_alter_table("representatives") as batch:
        for name in (
            "fk_representatives_core_circumscription_id",
            "fk_representatives_senate_circumscription_id",
            "fk_representatives_district_id",
            "fk_representatives_region_id",
        ):
            batch.drop_constraint(name, type_="foreignkey")
        for column in (
            "core_circumscription_id",
            "senate_circumscription_id",
            "district_id",
            "region_id",
            "source_id",
            "email",
        ):
            batch.drop_index(batch.f(f"ix_representatives_{column}"))
        for column in (
            "core_circumscription_id",
            "senate_circumscription_id",
            "district_id",
            "region_id",
            "source_id",
            "source_url",
            "pacto",
        ):
            batch.drop_column(column)
        batch.alter_column("commune_id", existing_type=sa.Integer(), nullable=False)
        batch.alter_column(
            "jurisdiction", existing_type=sa.String(length=200), type_=sa.String(length=120)
        )
        batch.alter_column("email", existing_type=sa.String(length=200), nullable=False)
        batch.create_unique_constraint("uq_representatives_email", ["email"])

    with op.batch_alter_table("communes") as batch:
        for name in (
            "fk_communes_core_circumscription_id",
            "fk_communes_senate_circumscription_id",
            "fk_communes_district_id",
        ):
            batch.drop_constraint(name, type_="foreignkey")
        for column in ("core_circumscription_id", "senate_circumscription_id", "district_id", "cut"):
            batch.drop_index(batch.f(f"ix_communes_{column}"))
            batch.drop_column(column)

    with op.batch_alter_table("regions") as batch:
        batch.drop_index(batch.f("ix_regions_sort_order"))
        batch.drop_column("sort_order")

    op.drop_index(op.f("ix_core_circumscriptions_region_id"), table_name="core_circumscriptions")
    op.drop_table("core_circumscriptions")
    op.drop_index(
        op.f("ix_senate_circumscriptions_region_id"), table_name="senate_circumscriptions"
    )
    op.drop_index(op.f("ix_senate_circumscriptions_number"), table_name="senate_circumscriptions")
    op.drop_table("senate_circumscriptions")
    op.drop_index(op.f("ix_districts_number"), table_name="districts")
    op.drop_table("districts")
