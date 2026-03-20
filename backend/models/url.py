from extensions import db
from models.base import TimestampMixin


class Url(db.Model ,TimestampMixin):
    __tablename__ = "urls"
    id = db.Column(db.Integer, primary_key=True)
    url = db.Column(db.String, unique=True, nullable=False)
    is_active = db.Column(db.Boolean)

    def to_dict(self):
        return {
            "id": self.id,
            "url": self.url,
            "is_active": self.is_active ,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }