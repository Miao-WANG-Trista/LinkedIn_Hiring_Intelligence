from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database import Base


class JobPosting(Base):
    __tablename__ = "job_postings"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False, index=True)

    title: Mapped[str | None] = mapped_column(String(255))
    location: Mapped[str | None] = mapped_column(String(255))
    seniority: Mapped[str | None] = mapped_column(String(100))
    employment_type: Mapped[str | None] = mapped_column(String(100))

    # ISO date string from LinkedIn (e.g. "2024-11-15")
    posted_date: Mapped[str | None] = mapped_column(String(20), index=True)

    # JSON array of matched category keys e.g. '["gtm_ai","software_engineering"]'
    keywords_matched: Mapped[str | None] = mapped_column(Text)

    # Original Apify result
    raw_json: Mapped[str | None] = mapped_column(Text)

    apify_job_id: Mapped[str | None] = mapped_column(String(255), unique=True)

    scraped_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    company: Mapped["Company"] = relationship(back_populates="job_postings")  # noqa: F821

    def __repr__(self) -> str:
        return f"<JobPosting {self.title} @ {self.company_id}>"
