"""
DriveShare – Auth Routes
Handles: register, login, logout, forgot-password (Chain of Responsibility).
Uses: Singleton (SessionManager / AuthService), Chain of Responsibility.
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user

from models import db, User
from patterns.singleton import AuthService
from patterns.chain import build_recovery_chain

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


# ─── Register ─────────────────────────────────────────────────────────────────

@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email    = request.form.get("email",    "").strip()
        password = request.form.get("password", "")

        # Security Q&A (required for Chain of Responsibility recovery)
        q1, a1 = request.form.get("q1",""), request.form.get("a1","")
        q2, a2 = request.form.get("q2",""), request.form.get("a2","")
        q3, a3 = request.form.get("q3",""), request.form.get("a3","")

        # Basic validation
        if User.query.filter_by(username=username).first():
            flash("Username already taken.", "danger")
            return redirect(url_for("auth.register"))
        if User.query.filter_by(email=email).first():
            flash("Email already registered.", "danger")
            return redirect(url_for("auth.register"))

        # Create and persist the new user
        user = User(
            username=username, email=email,
            security_q1=q1, security_a1=a1,
            security_q2=q2, security_a2=a2,
            security_q3=q3, security_a3=a3,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        flash("Account created! Please log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html")


# ─── Login ────────────────────────────────────────────────────────────────────

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = User.query.filter_by(username=username).first()

        # AuthService (Singleton client) validates credentials and records session
        if AuthService.authenticate(user, password):
            login_user(user)            # Flask-Login cookie session
            flash(f"Welcome back, {user.username}!", "success")
            return redirect(url_for("main.dashboard"))

        flash("Invalid username or password.", "danger")

    return render_template("auth/login.html")


# ─── Logout ───────────────────────────────────────────────────────────────────

@auth_bp.route("/logout")
@login_required
def logout():
    AuthService.sign_out()   # clear Singleton session
    logout_user()            # clear Flask-Login cookie
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))


# ─── Forgot Password (Chain of Responsibility) ────────────────────────────────

@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    """
    Multi-step password recovery using the Chain of Responsibility pattern.
    Step 1: user provides their email/username so we can fetch their questions.
    Step 2: user answers all three security questions + sets a new password.
    The chain validates each answer in order; any wrong answer stops the process.
    """
    user     = None
    questions = None

    if request.method == "POST":
        step = request.form.get("step", "1")

        # ── Step 1: look up the user ──────────────────────────────────────
        if step == "1":
            identifier = request.form.get("identifier", "").strip()
            user = (User.query.filter_by(username=identifier).first() or
                    User.query.filter_by(email=identifier).first())
            if not user:
                flash("No account found with that username or email.", "danger")
                return render_template("auth/forgot_password.html",
                                       step=1, user=None)
            # Render step 2 with the user's security questions displayed
            return render_template("auth/forgot_password.html",
                                   step=2, user=user)

        # ── Step 2: run the chain ─────────────────────────────────────────
        if step == "2":
            user_id = request.form.get("user_id")
            user    = User.query.get(user_id)
            if not user:
                flash("Session expired. Please start again.", "danger")
                return redirect(url_for("auth.forgot_password"))

            # Build the recovery request payload
            recovery_request = {
                "user":         user,
                "answer1":      request.form.get("answer1", ""),
                "answer2":      request.form.get("answer2", ""),
                "answer3":      request.form.get("answer3", ""),
                "new_password": request.form.get("new_password", ""),
            }

            # Run the chain: Q1 → Q2 → Q3 → Reset
            chain  = build_recovery_chain()
            result = chain.handle(recovery_request)

            if result["success"] and result.get("reset"):
                flash("Password reset successfully! Please log in.", "success")
                return redirect(url_for("auth.login"))
            else:
                flash(result["message"], "danger")
                return render_template("auth/forgot_password.html",
                                       step=2, user=user)

    return render_template("auth/forgot_password.html", step=1, user=None)
