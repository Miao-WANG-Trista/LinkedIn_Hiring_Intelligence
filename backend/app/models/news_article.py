from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database import Base


class NewsArticle(Base):
    __tablename__ = "news_articles"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False, index=True)

    title: Mapped[str | None] = mapped_column(String(512))
    url: Mapped[str | None] = mapped_column(String(1024), unique=True)
    snippet: Mapped[str | None] = mapped_column(Text)
    published_date: Mapped[str | None] = mapped_column(String(50))

    # OpenAI-extracted hiring signal, e.g.:
    # "Signed $50M deal with Salesforce — indicates enterprise GTM push"
    llm_signal: Mapped[str | None] = mapped_column(Text)

    scraped_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    company: Mapped["Company"] = relationship(back_populates="news_articles")  # noqa: F821

    def __repr__(self) -> str:
        return f"<NewsArticle {self.title[:40] if self.title else ''}>"
