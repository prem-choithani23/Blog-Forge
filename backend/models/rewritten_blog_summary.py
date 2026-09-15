from sqlalchemy import ForeignKey, Integer, UniqueConstraint

from extensions import db
from models.base import TimestampMixin
from models.summary import Summary


class RewrittenBlogSummary(db.Model, TimestampMixin):
    """Associates one rewritten blog with one source summary."""

    __tablename__ = "rewritten_blog_summaries"
    __table_args__ = (
        UniqueConstraint(
            "rewritten_blog_id",
            "summary_id",
            name="uq_rewritten_blog_summary",
        ),
    )

    id = db.Column(Integer, primary_key=True)
    rewritten_blog_id = db.Column(
        Integer,
        ForeignKey("rewritten_blogs.id", ondelete="CASCADE"),
        nullable=False,
    )
    summary_id = db.Column(
        Integer,
        ForeignKey("summaries.id", ondelete="CASCADE"),
        nullable=False,
    )
    rewritten_blog = db.relationship(
        "RewrittenBlog",
        back_populates="summary_links",
    )
    summary = db.relationship(Summary)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "rewritten_blog_id": self.rewritten_blog_id,
            "summary_id": self.summary_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
