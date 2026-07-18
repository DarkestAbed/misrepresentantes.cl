"""Initial schema for Mis Representantes.

Revision ID: 0001
Revises:
Create Date: 2026-07-18 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "regions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("roman_numeral", sa.String(length=8), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("roman_numeral"),
    )
    op.create_index(op.f("ix_regions_name"), "regions", ["name"], unique=False)

    op.create_table(
        "provinces",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("region_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.ForeignKeyConstraint(["region_id"], ["regions.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_provinces_name"), "provinces", ["name"], unique=False)
    op.create_index(op.f("ix_provinces_region_id"), "provinces", ["region_id"], unique=False)

    op.create_table(
        "communes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("province_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.ForeignKeyConstraint(["province_id"], ["provinces.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_index(op.f("ix_communes_name"), "communes", ["name"], unique=False)
    op.create_index(op.f("ix_communes_province_id"), "communes", ["province_id"], unique=False)

    op.create_table(
        "offices",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("level", sa.String(length=40), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index(op.f("ix_offices_code"), "offices", ["code"], unique=False)

    op.create_table(
        "parties",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("abbreviation", sa.String(length=20), nullable=False),
        sa.Column("color_hex", sa.String(length=7), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("abbreviation"),
        sa.UniqueConstraint("name"),
    )
    op.create_index(op.f("ix_parties_abbreviation"), "parties", ["abbreviation"], unique=False)
    op.create_index(op.f("ix_parties_name"), "parties", ["name"], unique=False)

    op.create_table(
        "representatives",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("full_name", sa.String(length=200), nullable=False),
        sa.Column("email", sa.String(length=200), nullable=False),
        sa.Column("photo_url", sa.String(length=500), nullable=True),
        sa.Column("jurisdiction", sa.String(length=120), nullable=True),
        sa.Column("commune_id", sa.Integer(), nullable=False),
        sa.Column("office_id", sa.Integer(), nullable=False),
        sa.Column("party_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["commune_id"], ["communes.id"]),
        sa.ForeignKeyConstraint(["office_id"], ["offices.id"]),
        sa.ForeignKeyConstraint(["party_id"], ["parties.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index(
        op.f("ix_representatives_commune_id"), "representatives", ["commune_id"], unique=False
    )
    op.create_index(
        op.f("ix_representatives_full_name"), "representatives", ["full_name"], unique=False
    )
    op.create_index(
        op.f("ix_representatives_office_id"), "representatives", ["office_id"], unique=False
    )
    op.create_index(
        op.f("ix_representatives_party_id"), "representatives", ["party_id"], unique=False
    )

    op.create_table(
        "terms",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("representative_id", sa.Integer(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(["representative_id"], ["representatives.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_terms_representative_id"), "terms", ["representative_id"], unique=False)

    op.create_table(
        "social_accounts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("representative_id", sa.Integer(), nullable=False),
        sa.Column("platform", sa.String(length=40), nullable=False),
        sa.Column("url", sa.String(length=500), nullable=False),
        sa.ForeignKeyConstraint(["representative_id"], ["representatives.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_social_accounts_representative_id"),
        "social_accounts",
        ["representative_id"],
        unique=False,
    )

    op.create_table(
        "seed_runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("version", sa.String(length=20), nullable=False),
        sa.Column("completed_at", sa.String(length=30), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_seed_runs_version"), "seed_runs", ["version"], unique=False)


def downgrade() -> None:
    op.drop_table("seed_runs")
    op.drop_index(op.f("ix_social_accounts_representative_id"), table_name="social_accounts")
    op.drop_table("social_accounts")
    op.drop_index(op.f("ix_terms_representative_id"), table_name="terms")
    op.drop_table("terms")
    op.drop_index(op.f("ix_representatives_party_id"), table_name="representatives")
    op.drop_index(op.f("ix_representatives_office_id"), table_name="representatives")
    op.drop_index(op.f("ix_representatives_full_name"), table_name="representatives")
    op.drop_index(op.f("ix_representatives_commune_id"), table_name="representatives")
    op.drop_table("representatives")
    op.drop_index(op.f("ix_parties_name"), table_name="parties")
    op.drop_index(op.f("ix_parties_abbreviation"), table_name="parties")
    op.drop_table("parties")
    op.drop_index(op.f("ix_offices_code"), table_name="offices")
    op.drop_table("offices")
    op.drop_index(op.f("ix_communes_province_id"), table_name="communes")
    op.drop_index(op.f("ix_communes_name"), table_name="communes")
    op.drop_table("communes")
    op.drop_index(op.f("ix_provinces_region_id"), table_name="provinces")
    op.drop_index(op.f("ix_provinces_name"), table_name="provinces")
    op.drop_table("provinces")
    op.drop_index(op.f("ix_regions_name"), table_name="regions")
    op.drop_table("regions")
