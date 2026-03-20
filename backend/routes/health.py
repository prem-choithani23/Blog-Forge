from flask import jsonify,Blueprint

health_bp = Blueprint("health",__name__)


@health_bp.route('/health')
def health():
    return jsonify({"status": "ok"})