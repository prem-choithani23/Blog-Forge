from extensions import db
from models.base import TimestampMixin


class Summary(db.Model, TimestampMixin):
    __tablename__ = "summaries"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String, nullable=True)
    content = db.Column(db.Text, nullable=True)
    scraped_blog_id = db.Column(db.Integer, db.ForeignKey("scraped_blogs.id"), unique=True, nullable=True)
    is_processed = db.Column(db.Boolean, nullable=False, default=False)


    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "content": self.content,
            "scraped_blog_id": self.scraped_blog_id,
            "is_processed": self.is_processed,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
