"""
DriveShare – Car Routes
Handles: browse cars, create listing, update listing, watch a car.
Uses: Builder (car creation), Observer (notify watchers on update).
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user

from models import db, Car, CarWatch, Notification
from patterns.builder import build_car_from_form
from patterns.observer import notify_car_watchers

cars_bp = Blueprint("cars", __name__, url_prefix="/cars")


# ─── Browse / Search ──────────────────────────────────────────────────────────

@cars_bp.route("/")
def list_cars():
    """Show all available cars; supports optional filters."""
    location = request.args.get("location", "").strip()
    max_price = request.args.get("max_price", type=float)

    query = Car.query

    if location:
        query = query.filter(Car.location.ilike(f"%{location}%"))
    if max_price:
        query = query.filter(Car.price_per_day <= max_price)

    cars = query.all()
    return render_template("cars/list.html", cars=cars,
                           location=location, max_price=max_price)


# ─── Car Detail ───────────────────────────────────────────────────────────────

@cars_bp.route("/<int:car_id>")
def detail(car_id):
    """Show a single car's details. Includes a 'Watch this car' button."""
    car = Car.query.get_or_404(car_id)

    # Check if current user is already watching this car
    watching = False
    if current_user.is_authenticated:
        watching = CarWatch.query.filter_by(
            car_id=car_id, user_id=current_user.id
        ).first() is not None

    return render_template("cars/detail.html", car=car, watching=watching)


# ─── New Listing (Builder pattern) ───────────────────────────────────────────

@cars_bp.route("/new", methods=["GET", "POST"])
@login_required
def new_car():
    """
    Allow the logged-in user to list a new car for rent.
    Uses the Builder pattern to construct the CarListing object from form data.
    """
    if request.method == "POST":
        try:
            # Builder pattern: build a validated CarListing from form fields
            listing = build_car_from_form(request.form)
        except ValueError as e:
            flash(str(e), "danger")
            return redirect(url_for("cars.new_car"))

        # Persist the CarListing as a Car database row
        car = Car(
            owner_id      = current_user.id,
            make          = listing.make,
            model         = listing.model,
            year          = listing.year,
            mileage       = listing.mileage,
            location      = listing.location,
            price_per_day = listing.price_per_day,
            description   = listing.description,
            is_available  = listing.is_available,
        )
        db.session.add(car)
        db.session.commit()

        flash("Car listed successfully!", "success")
        return redirect(url_for("cars.detail", car_id=car.id))

    return render_template("cars/new.html")


# ─── Edit / Update Listing (Observer pattern) ─────────────────────────────────

@cars_bp.route("/<int:car_id>/edit", methods=["GET", "POST"])
@login_required
def edit_car(car_id):
    """
    Allow the car owner to update price or availability.
    When price drops or car becomes available, the Observer pattern
    fires notifications to all watching renters.
    """
    car = Car.query.get_or_404(car_id)

    if car.owner_id != current_user.id:
        flash("You can only edit your own listings.", "danger")
        return redirect(url_for("cars.detail", car_id=car_id))

    if request.method == "POST":
        old_price     = car.price_per_day
        old_available = car.is_available

        new_price     = float(request.form.get("price_per_day", old_price))
        new_available = "is_available" in request.form
        description   = request.form.get("description", car.description)
        mileage       = int(request.form.get("mileage", car.mileage) or car.mileage)

        # Apply updates
        car.price_per_day = new_price
        car.is_available  = new_available
        car.description   = description
        car.mileage       = mileage
        db.session.commit()

        # ── Observer pattern: notify watchers of relevant changes ──────────
        if new_price < old_price:
            notify_car_watchers(car, "price_drop", new_price, old_price=old_price)
            flash(f"Price updated. Watchers notified of price drop to ${new_price:.2f}/day.", "info")

        if new_available and not old_available:
            notify_car_watchers(car, "available", True)
            flash("Car marked available. Watchers have been notified.", "info")

        flash("Listing updated.", "success")
        return redirect(url_for("cars.detail", car_id=car_id))

    return render_template("cars/edit.html", car=car)


# ─── Watch a Car (Observer – subscribe) ───────────────────────────────────────

@cars_bp.route("/<int:car_id>/watch", methods=["POST"])
@login_required
def watch_car(car_id):
    """Subscribe the current user to notifications for this car."""
    car = Car.query.get_or_404(car_id)

    # Don't let owners watch their own cars
    if car.owner_id == current_user.id:
        flash("You cannot watch your own listing.", "warning")
        return redirect(url_for("cars.detail", car_id=car_id))

    # Prevent duplicate watches
    existing = CarWatch.query.filter_by(
        car_id=car_id, user_id=current_user.id
    ).first()
    if existing:
        flash("You are already watching this car.", "info")
        return redirect(url_for("cars.detail", car_id=car_id))

    max_price = request.form.get("max_price", type=float)

    watch = CarWatch(car_id=car_id, user_id=current_user.id, max_price=max_price)
    db.session.add(watch)
    db.session.commit()

    flash("You are now watching this car. We'll notify you of price drops or availability changes.", "success")
    return redirect(url_for("cars.detail", car_id=car_id))


# ─── Unwatch a Car ────────────────────────────────────────────────────────────

@cars_bp.route("/<int:car_id>/unwatch", methods=["POST"])
@login_required
def unwatch_car(car_id):
    """Unsubscribe the current user from notifications for this car."""
    watch = CarWatch.query.filter_by(
        car_id=car_id, user_id=current_user.id
    ).first()
    if watch:
        db.session.delete(watch)
        db.session.commit()
        flash("You are no longer watching this car.", "info")
    return redirect(url_for("cars.detail", car_id=car_id))
