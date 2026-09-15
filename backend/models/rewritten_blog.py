from enum import Enum
from sqlalchemy import Enum as SQLEnum, ForeignKey, Integer, String, Text

from extensions import db
from models.base import TimestampMixin


class BlogStatus(Enum):
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"


class RewrittenBlog(db.Model, TimestampMixin):
    __tablename__ = "rewritten_blogs"

    id = db.Column(Integer, primary_key=True)
    title = db.Column(String, nullable=True)
    content = db.Column(Text, nullable=True)
    source_scraped_blog_id = db.Column(Integer, ForeignKey("scraped_blogs.id"), unique=True, nullable=False)
    status = db.Column(SQLEnum(BlogStatus), default=BlogStatus.DRAFT, nullable=False)
    summary_links = db.relationship(
        "RewrittenBlogSummary",
        back_populates="rewritten_blog",
        cascade="all, delete-orphan",
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "content": self.content,
            "source_scraped_blog_id": self.source_scraped_blog_id,
            "status": self.status.value if self.status else None,
            "summary_ids": [link.summary_id for link in self.summary_links],
            "created_at": self.created_at.isoformat() if getattr(self, "created_at", None) else None,
            "updated_at": self.updated_at.isoformat() if getattr(self, "updated_at", None) else None,
        }
