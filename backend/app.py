from flask import Flask
from config import Config
from extensions import db
from routes.health import health_bp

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

    return app


#  create app
app = create_app()