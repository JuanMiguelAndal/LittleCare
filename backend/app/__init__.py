import os
from flask import Flask
from flask_cors import CORS
from app.config import Config, TestingConfig
from app.extensions import init_supabase
from app.utils.responses import error_response

def create_app(config_class=None):
    if config_class is None:
        if os.environ.get("TESTING") in ("1", "true") or os.environ.get("FLASK_ENV") == "testing":
            config_class = TestingConfig
        else:
            config_class = Config

    app = Flask(__name__)
    app.config.from_object(config_class)

    # Enable CORS for frontend origin
        # Enable CORS for LittleCare frontend
    CORS(app, resources={
        r"/api/*": {
            "origins": [
                "https://littlecare-frontend.vercel.app",
                "https://littlecare-frontend-5agapcj1v-migs17.vercel.app",
                "https://littlecare-frontend-b63hvt8g6-migs17.vercel.app",
                "http://localhost:5173",
                "http://localhost:3000",
                "http://127.0.0.1:5173"
                "https://littlecare-frontend-5agapcj1v-migs17.vercel.app",
                "https://littlecare-frontend.vercel.app/"
            ],
            "methods": ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            "allow_headers": [
                "Content-Type",
                "Authorization",
                "Idempotency-Key"
                
            ]
        }
    })

    # Initialize extensions
    init_supabase(app)

    # Register Blueprints
    from app.routes.public import public_bp
    from app.routes.auth import auth_bp
    from app.routes.children import children_bp
    from app.routes.records import records_bp
    from app.routes.growth import growth_bp
    from app.routes.immunizations import immunizations_bp
    from app.routes.doctors import doctors_bp
    from app.routes.appointments import appointments_bp
    from app.routes.consultations import consultations_bp
    from app.routes.doctor_portal import doctor_portal_bp
    from app.routes.admin import admin_bp
    from app.routes.ai_assistant import ai_assistant_bp
    from app.routes.notifications import notifications_bp
    app.register_blueprint(public_bp, url_prefix="/api/v1")
    app.register_blueprint(auth_bp, url_prefix="/api/v1")
    app.register_blueprint(children_bp, url_prefix="/api/v1")
    app.register_blueprint(records_bp, url_prefix="/api/v1")
    app.register_blueprint(growth_bp, url_prefix="/api/v1")
    app.register_blueprint(immunizations_bp, url_prefix="/api/v1")
    app.register_blueprint(doctors_bp, url_prefix="/api/v1")
    app.register_blueprint(appointments_bp, url_prefix="/api/v1")
    app.register_blueprint(consultations_bp, url_prefix="/api/v1")
    app.register_blueprint(doctor_portal_bp, url_prefix="/api/v1")
    app.register_blueprint(admin_bp, url_prefix="/api/v1")
    app.register_blueprint(ai_assistant_bp, url_prefix="/api/v1")
    app.register_blueprint(notifications_bp, url_prefix="/api/v1")

    # Global HTTP Error Handlers adhering to §8.0 specification
    @app.errorhandler(400)
    def handle_bad_request(e):
        return error_response(code="VALIDATION_ERROR", message=str(e), status_code=400)

    @app.errorhandler(401)
    def handle_unauthenticated(e):
        return error_response(code="UNAUTHENTICATED", message="Authentication credentials missing or invalid", status_code=401)

    @app.errorhandler(403)
    def handle_forbidden(e):
        return error_response(code="FORBIDDEN", message="Permission denied", status_code=403)

    @app.errorhandler(404)
    def handle_not_found(e):
        return error_response(code="NOT_FOUND", message="Requested resource not found", status_code=404)

    @app.errorhandler(405)
    def handle_method_not_allowed(e):
        return error_response(code="METHOD_NOT_ALLOWED", message="HTTP method not allowed for this route", status_code=405)

    @app.errorhandler(500)
    def handle_server_error(e):
        return error_response(code="INTERNAL_ERROR", message="An unexpected server error occurred", status_code=500)

    return app
