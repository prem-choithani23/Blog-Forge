from extensions import db
from datetime import datetime

from models.base import TimestampMixin


class ScrapedBlog(db.Model ,TimestampMixin):
    __tablename__ = "scraped_blogs"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String)
    content = db.Column(db.Text)
    source_url = db.Column(db.String ,unique=True)
    scraped_at = db.Column(db.DateTime, nullable=True)
    matched = db.Column(db.Boolean)
    url_id = db.Column(db.Integer, db.ForeignKey('urls.id'))

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "content": self.content,
            "source_url": self.source_url,
            "scraped_at": self.scraped_at.isoformat() if self.scraped_at else None,
            "matched": self.matched if self.matched is not None else False,
            "url_id": self.url_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }