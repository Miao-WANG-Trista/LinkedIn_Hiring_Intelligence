from datetime import datetime, timezone

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database import Base


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    linkedin_url: Mapped[str | None] = mapped_column(String(512))
    industry: Mapped[str | None] = mapped_column(String(255))
    size: Mapped[str | None] = mapped_column(String(100))
    hq_location: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    last_employee_scrape: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_job_scrape: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_news_scrape: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    employees: Mapped[list["Employee"]] = relationship(back_populates="company", cascade="all, delete-orphan")  # noqa: F821
    job_postings: Mapped[list["JobPosting"]] = relationship(back_populates="company", cascade="all, delete-orphan")  # noqa: F821
    news_articles: Mapped[list["NewsArticle"]] = relationship(back_populates="company", cascade="all, delete-orphan")  # noqa: F821
    scrape_runs: Mapped[list["ScrapeRun"]] = relationship(back_populates="company", cascade="all, delete-orphan")  # noqa: F821

    def __repr__(self) -> str:
        return f"<Company {self.name}>"
