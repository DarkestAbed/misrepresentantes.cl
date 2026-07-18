"""initial schema: geo, offices, parties, persons, contacts, votes, initiatives, summaries

Revision ID: 0001_initial
Revises:
Create Date: 2026-06-08 00:00:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "regions",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("roman_numeral", sa.String(length=8), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            server_onupdate=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("name", name="uq_regions_name"),
        sa.UniqueConstraint("roman_numeral", name="uq_regions_roman_numeral"),
    )
    op.create_index("ix_regions_name", "regions", ["name"])
    op.create_index("ix_regions_roman_numeral", "regions", ["roman_numeral"])

    op.create_table(
        "provinces",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("region_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            server_onupdate=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["region_id"], ["regions.id"], name="fk_provinces_region_id"),
    )
    op.create_index("ix_provinces_region_id", "provinces", ["region_id"])
    op.create_index("ix_provinces_name", "provinces", ["name"])

    op.create_table(
        "communes",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("province_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            server_onupdate=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["province_id"], ["provinces.id"], name="fk_communes_province_id"),
        sa.UniqueConstraint("slug", name="uq_communes_slug"),
    )
    op.create_index("ix_communes_province_id", "communes", ["province_id"])
    op.create_index("ix_communes_name", "communes", ["name"])
    op.create_index("ix_communes_slug", "communes", ["slug"])

    op.create_table(
        "offices",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("level", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            server_onupdate=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("code", name="uq_offices_code"),
    )
    op.create_index("ix_offices_code", "offices", ["code"])

    op.create_table(
        "parties",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("abbreviation", sa.String(length=16), nullable=False),
        sa.Column("color_hex", sa.String(length=7), nullable=False),
        sa.Column("ideology_lean", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            server_onupdate=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("name", name="uq_parties_name"),
        sa.UniqueConstraint("abbreviation", name="uq_parties_abbreviation"),
    )
    op.create_index("ix_parties_name", "parties", ["name"])
    op.create_index("ix_parties_abbreviation", "parties", ["abbreviation"])

    op.create_table(
        "pacts",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("election_year", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            server_onupdate=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("name", name="uq_pacts_name"),
    )
    op.create_index("ix_pacts_name", "pacts", ["name"])
    op.create_index("ix_pacts_election_year", "pacts", ["election_year"])

    op.create_table(
        "representatives",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("full_name", sa.String(length=200), nullable=False),
        sa.Column("rut", sa.String(length=16), nullable=True),
        sa.Column("commune_id", sa.BigInteger(), nullable=False),
        sa.Column("office_id", sa.BigInteger(), nullable=False),
        sa.Column("party_id", sa.BigInteger(), nullable=True),
        sa.Column("pact_id", sa.BigInteger(), nullable=True),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=True),
        sa.Column("term_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("photo_url", sa.String(length=500), nullable=True),
        sa.Column("bio_summary", sa.String(length=2000), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            server_onupdate=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["commune_id"], ["communes.id"], name="fk_reps_commune_id"),
        sa.ForeignKeyConstraint(["office_id"], ["offices.id"], name="fk_reps_office_id"),
        sa.ForeignKeyConstraint(["party_id"], ["parties.id"], name="fk_reps_party_id"),
        sa.ForeignKeyConstraint(["pact_id"], ["pacts.id"], name="fk_reps_pact_id"),
    )
    op.create_index("ix_representatives_full_name", "representatives", ["full_name"])
    op.create_index("ix_representatives_rut", "representatives", ["rut"])
    op.create_index("ix_representatives_commune_id", "representatives", ["commune_id"])
    op.create_index("ix_representatives_office_id", "representatives", ["office_id"])
    op.create_index("ix_representatives_party_id", "representatives", ["party_id"])
    op.create_index("ix_representatives_period_end", "representatives", ["period_end"])
    op.create_index("ix_reps_commune_office", "representatives", ["commune_id", "office_id"])

    op.create_table(
        "representative_contacts",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("representative_id", sa.BigInteger(), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("value", sa.String(length=300), nullable=False),
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            server_onupdate=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["representative_id"], ["representatives.id"], name="fk_contacts_representative_id"
        ),
    )
    op.create_index("ix_rep_contacts_representative_id", "representative_contacts", ["representative_id"])

    op.create_table(
        "social_accounts",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("representative_id", sa.BigInteger(), nullable=False),
        sa.Column("platform", sa.String(length=32), nullable=False),
        sa.Column("handle", sa.String(length=120), nullable=False),
        sa.Column("url", sa.String(length=500), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            server_onupdate=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["representative_id"], ["representatives.id"], name="fk_social_representative_id"
        ),
    )
    op.create_index("ix_social_representative_id", "social_accounts", ["representative_id"])

    op.create_table(
        "roll_calls",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("chamber", sa.String(length=32), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("matter", sa.String(length=500), nullable=False),
        sa.Column("result", sa.String(length=200), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            server_onupdate=sa.func.now(),
            nullable=False,
        ),
    )

    op.create_table(
        "votes",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("roll_call_id", sa.BigInteger(), nullable=False),
        sa.Column("representative_id", sa.BigInteger(), nullable=False),
        sa.Column("position", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            server_onupdate=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["roll_call_id"], ["roll_calls.id"], name="fk_votes_roll_call_id"),
        sa.ForeignKeyConstraint(
            ["representative_id"], ["representatives.id"], name="fk_votes_representative_id"
        ),
    )
    op.create_index("ix_votes_roll_call_id", "votes", ["roll_call_id"])
    op.create_index("ix_votes_representative_id", "votes", ["representative_id"])

    op.create_table(
        "attendance_sessions",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("representative_id", sa.BigInteger(), nullable=False),
        sa.Column("chamber", sa.String(length=32), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("present", sa.Boolean(), nullable=False),
        sa.Column(
            "justified_absence",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            server_onupdate=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["representative_id"], ["representatives.id"], name="fk_att_sess_representative_id"
        ),
    )
    op.create_index(
        "ix_attendance_sessions_representative_id", "attendance_sessions", ["representative_id"]
    )

    op.create_table(
        "attendance_summaries",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("representative_id", sa.BigInteger(), nullable=False),
        sa.Column("period", sa.String(length=16), nullable=False),
        sa.Column("total_sessions", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("attended", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("justified_absence", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "unjustified_absence",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            server_onupdate=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["representative_id"], ["representatives.id"], name="fk_att_sum_representative_id"
        ),
    )
    op.create_index(
        "ix_attendance_summaries_representative_id",
        "attendance_summaries",
        ["representative_id"],
    )
    op.create_index(
        "ix_att_sum_rep_period", "attendance_summaries", ["representative_id", "period"]
    )

    op.create_table(
        "initiatives",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("representative_id", sa.BigInteger(), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("summary", sa.String(length=2000), nullable=False),
        sa.Column("filed_at", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=80), nullable=False),
        sa.Column("url", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            server_onupdate=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["representative_id"], ["representatives.id"], name="fk_initiatives_representative_id"
        ),
    )
    op.create_index("ix_initiatives_representative_id", "initiatives", ["representative_id"])

    op.create_table(
        "work_summaries",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("representative_id", sa.BigInteger(), nullable=False),
        sa.Column("period", sa.String(length=16), nullable=False),
        sa.Column("theme", sa.String(length=32), nullable=False),
        sa.Column("text", sa.String(length=4000), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            server_onupdate=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["representative_id"], ["representatives.id"], name="fk_work_sum_representative_id"
        ),
    )
    op.create_index("ix_work_sum_representative_id", "work_summaries", ["representative_id"])

    op.create_table(
        "facts",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("representative_id", sa.BigInteger(), nullable=False),
        sa.Column("claim", sa.String(length=1000), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=True),
        sa.Column("verified", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            server_onupdate=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["representative_id"], ["representatives.id"], name="fk_facts_representative_id"
        ),
    )
    op.create_index("ix_facts_representative_id", "facts", ["representative_id"])

    op.create_table(
        "seed_runs",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("completed_at", sa.DateTime(), nullable=False),
        sa.Column("count_by_table", sa.JSON(), nullable=False),
    )
    op.create_index("ix_seed_runs_version", "seed_runs", ["version"], unique=True)


def downgrade() -> None:
    op.drop_table("seed_runs")
    op.drop_table("facts")
    op.drop_table("work_summaries")
    op.drop_table("initiatives")
    op.drop_table("attendance_summaries")
    op.drop_table("attendance_sessions")
    op.drop_table("votes")
    op.drop_table("roll_calls")
    op.drop_table("social_accounts")
    op.drop_table("representative_contacts")
    op.drop_table("representatives")
    op.drop_table("pacts")
    op.drop_table("parties")
    op.drop_table("offices")
    op.drop_table("communes")
    op.drop_table("provinces")
    op.drop_table("regions")
