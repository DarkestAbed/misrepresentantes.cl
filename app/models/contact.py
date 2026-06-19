"""Contact channels and social accounts for a Representative."""

from typing import Optional

from sqlmodel import Field, Relationship, SQLModel

from app.models.base import ContactKind, SocialPlatform, TimestampMixin


class RepresentativeContact(TimestampMixin, table=True):
    __tablename__ = "representative_contacts"

    id: Optional[int] = Field(default=None, primary_key=True)
    representative_id: int = Field(foreign_key="representatives.id", nullable=False, index=True)
    kind: ContactKind
    value: str = Field(max_length=300)
    is_verified: bool = Field(default=False)

    representative: "Representative" = Relationship(back_populates="contacts")


class SocialAccount(TimestampMixin, table=True):
    __tablename__ = "social_accounts"

    id: Optional[int] = Field(default=None, primary_key=True)
    representative_id: int = Field(foreign_key="representatives.id", nullable=False, index=True)
    platform: SocialPlatform
    handle: str = Field(max_length=120)
    url: str = Field(max_length=500)

    representative: "Representative" = Relationship(back_populates="social_accounts")
