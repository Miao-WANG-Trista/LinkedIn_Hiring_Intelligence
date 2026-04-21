from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database import Base


class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False, index=True)

    # Identity
    name: Mapped[str | None] = mapped_column(String(255))
    linkedin_url: Mapped[str | None] = mapped_column(String(512), unique=True)
    headline: Mapped[str | None] = mapped_column(String(512))

    # Current role
    current_title: Mapped[str | None] = mapped_column(String(255))
    llm_role_category: Mapped[str | None] = mapped_column(String(100))  # e.g. "gtm_ai"

    # What they did before — extracted from full_profile_json at ingest
    last_title_before_current: Mapped[str | None] = mapped_column(String(255))
    last_company_before_current: Mapped[str | None] = mapped_column(String(255))

    # Education — highest / most notable entry
    top_school: Mapped[str | None] = mapped_column(String(255))
    education_degree: Mapped[str | None] = mapped_column(String(255))

    # Location
    location: Mapped[str | None] = mapped_column(String(255))

    # Full raw profile stored as JSON string for hover preview
    full_profile_json: Mapped[str | None] = mapped_column(Text)

    scraped_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    company: Mapped["Company"] = relationship(back_populates="employees")  # noqa: F821

    def __repr__(self) -> str:
        return f"<Employee {self.name} @ {self.company_id}>"
