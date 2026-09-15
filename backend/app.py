from flask import Flask

from config import Config
from extensions import db
from models import rewritten_blog

from routes.health import health_bp
from routes.urls import url_bp
from routes.keywords import keywords_bp
from routes.scraped_blogs import scraped_blog_bp
from routes.tags import tag_bp
from routes.rewritten_blogs import rewritten_blog_bp
from routes.summaries import summary_bp

def create_app():
    # initialise app
    app = Flask(__name__)

    # load config
    app.config.from_object(Config)

    # init db
    db.init_app(app)

    # create tables for this app
    with app.app_context():
        db.create_all()

    # register routes
    app.register_blueprint(health_bp)
    app.register_blueprint(url_bp)
    app.register_blueprint(keywords_bp)
    app.register_blueprint(scraped_blog_bp)
    app.register_blueprint(tag_bp)

    app.register_blueprint(rewritten_blog_bp)
    app.register_blueprint(summary_bp)

    return app


#  create app
app = create_app()

if __name__ == '__main__':
    app.run(debug=True)
