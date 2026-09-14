from datetime import datetime
from email.policy import default

from extensions import db
from models.base import TimestampMixin

class ScrapedBlog(db.Model, TimestampMixin):
    __tablename__ = "scraped_blogs"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String)
    content = db.Column(db.Text)
    source_url = db.Column(db.String, unique=True, nullable=False)
    scraped_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=True)
    is_processed = db.Column(db.Boolean, default=False, nullable=False)
    match_score = db.Column(db.Integer, default=0, nullable=False)
    url_id = db.Column(db.Integer, db.ForeignKey('urls.id'))

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "content": self.content,
            "source_url": self.source_url,
            "is_processed": self.is_processed,
            "scraped_at": self.scraped_at.isoformat() if self.scraped_at else None,
            "match_score": self.match_score if self.match_score is not None else 0,
            "url_id": self.url_id,
            "created_at": self.created_at.isoformat() if getattr(self, "created_at", None) else None,
            "updated_at": self.updated_at.isoformat() if getattr(self, "updated_at", None) else None,
        }
