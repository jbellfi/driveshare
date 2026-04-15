"""
DriveShare – Flask Application Entry Point
==========================================
Creates and configures the Flask app, registers blueprints,
initialises the database, and sets up Flask-Login.
"""

from flask import Flask, render_template, redirect, url_for
from flask_login import LoginManager, login_required, current_user

from config import Config
from models import db, User, Notification


def create_app() -> Flask:
    """Application factory — creates and returns a configured Flask app."""
    app = Flask(__name__)
    app.config.from_object(Config)

    # ── Initialise extensions ──────────────────────────────────────────────
    db.init_app(app)

    login_manager = LoginManager(app)
    login_manager.login_view      = "auth.login"   # redirect if not logged in
    login_manager.login_message   = "Please log in to access this page."
    login_manager.login_message_category = "warning"

    @login_manager.user_loader
    def load_user(user_id: str):
        """Flask-Login callback: load user by primary key."""
        return User.query.get(int(user_id))

    # ── Register blueprints ────────────────────────────────────────────────
    from routes.auth     import auth_bp
    from routes.cars     import cars_bp
    from routes.bookings import bookings_bp
    from routes.messages import messages_bp
    from routes.payments import payments_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(cars_bp)
    app.register_blueprint(bookings_bp)
    app.register_blueprint(messages_bp)
    app.register_blueprint(payments_bp)

    # ── Main / dashboard routes ────────────────────────────────────────────
    from flask import Blueprint
    main_bp = Blueprint("main", __name__)

    @main_bp.route("/")
    def index():
        if current_user.is_authenticated:
            return redirect(url_for("main.dashboard"))
        return redirect(url_for("auth.login"))

    @main_bp.route("/dashboard")
    @login_required
    def dashboard():
        """
        Personalised home page showing:
          - unread notifications
          - the user's own car listings
          - the user's active bookings
        """
        notifications = (Notification.query
                         .filter_by(user_id=current_user.id, is_read=False)
                         .order_by(Notification.created_at.desc())
                         .all())
        # Mark notifications as read
        for n in notifications:
            n.is_read = True
        db.session.commit()

        my_cars     = current_user.cars
        my_bookings = current_user.bookings

        return render_template(
            "dashboard.html",
            notifications=notifications,
            my_cars=my_cars,
            my_bookings=my_bookings,
        )

    app.register_blueprint(main_bp)

    # ── Create tables on first run ─────────────────────────────────────────
    with app.app_context():
        db.create_all()

    return app


# ── Entry point ────────────────────────────────────────────────────────────────

app = create_app()

if __name__ == "__main__":
    app.run(debug=True, port=5000)
