from extensions import db


class Keywords(db.Model):
    __tablename__ = "keywords"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String)

