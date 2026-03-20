from extensions import db

class ScrapedBlog(db.Model):
    __tablename__ = "scraped_blogs"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String)
    content = db.Column(db.Text)
    source_url = db.Column(db.String ,unique=True)
    scraped_at = db.Column(db.DateTime)
    matched = db.Column(db.Boolean)
    url_id = db.Column(db.Integer, db.ForeignKey('urls.id'))
