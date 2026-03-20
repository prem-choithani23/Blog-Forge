from extensions import db
from models.base import TimestampMixin


class Keywords(db.Model , TimestampMixin):
    __tablename__ = "keywords"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }