"""
DriveShare – Booking Routes
Handles: create booking, view my bookings, cancel booking.
Uses: Mediator (BookingMediator coordinates date selection + conflict check).
"""

from datetime import date
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user

from models import db, Car, Booking
from patterns.mediator import create_booking_mediator

bookings_bp = Blueprint("bookings", __name__, url_prefix="/bookings")


# ─── Create Booking (Mediator pattern) ────────────────────────────────────────

@bookings_bp.route("/new/<int:car_id>", methods=["GET", "POST"])
@login_required
def new_booking(car_id):
    """
    Create a new rental booking for a car.
    The BookingMediator coordinates: car selection, date selection,
    conflict checking, and total price computation — all in one place.
    """
    car = Car.query.get_or_404(car_id)

    if car.owner_id == current_user.id:
        flash("You cannot book your own car.", "warning")
        return redirect(url_for("cars.detail", car_id=car_id))

    if not car.is_available:
        flash("This car is not currently available.", "danger")
        return redirect(url_for("cars.detail", car_id=car_id))

    if request.method == "POST":
        try:
            start = date.fromisoformat(request.form.get("start_date", ""))
            end   = date.fromisoformat(request.form.get("end_date",   ""))
        except ValueError:
            flash("Invalid dates. Please use YYYY-MM-DD format.", "danger")
            return redirect(url_for("bookings.new_booking", car_id=car_id))

        if end <= start:
            flash("End date must be after start date.", "danger")
            return redirect(url_for("bookings.new_booking", car_id=car_id))

        # ── Mediator pattern: orchestrate the booking workflow ─────────────
        mediator = create_booking_mediator()

        # 1. SearchPanel notifies mediator of the selected car
        mediator._search_panel.select_car(car_id)

        # 2. BookingForm notifies mediator of the chosen dates
        mediator._booking_form.submit_dates(start, end)

        # 3. Read back the mediator's computed state
        state = mediator.get_state()

        if state["conflict"]:
            flash("These dates conflict with an existing booking. Please choose different dates.", "danger")
            return redirect(url_for("bookings.new_booking", car_id=car_id))

        total = state["total_price"]

        # Persist the booking (status='pending' until payment)
        booking = Booking(
            car_id      = car_id,
            renter_id   = current_user.id,
            start_date  = start,
            end_date    = end,
            total_price = total,
            status      = "pending",
        )
        db.session.add(booking)
        db.session.commit()

        flash(f"Booking created! Total: ${total:.2f}. Proceed to payment.", "success")
        return redirect(url_for("payments.pay", booking_id=booking.id))

    # GET: show the booking form
    today = date.today().isoformat()
    return render_template("bookings/new.html", car=car, today=today)


# ─── My Bookings ──────────────────────────────────────────────────────────────

@bookings_bp.route("/my")
@login_required
def my_bookings():
    """Show all bookings made by the current user."""
    bookings = (Booking.query
                .filter_by(renter_id=current_user.id)
                .order_by(Booking.created_at.desc())
                .all())
    return render_template("bookings/my_bookings.html", bookings=bookings)


# ─── Owner's Received Bookings ────────────────────────────────────────────────

@bookings_bp.route("/received")
@login_required
def received_bookings():
    """Show bookings placed for the current user's cars."""
    my_car_ids = [c.id for c in current_user.cars]
    bookings   = (Booking.query
                  .filter(Booking.car_id.in_(my_car_ids))
                  .order_by(Booking.created_at.desc())
                  .all())
    return render_template("bookings/received.html", bookings=bookings)


# ─── Cancel Booking ───────────────────────────────────────────────────────────

@bookings_bp.route("/<int:booking_id>/cancel", methods=["POST"])
@login_required
def cancel_booking(booking_id):
    """Cancel a pending booking (renter or car owner may cancel)."""
    booking = Booking.query.get_or_404(booking_id)

    # Only the renter or the car's owner can cancel
    is_renter = booking.renter_id == current_user.id
    is_owner  = booking.car.owner_id == current_user.id

    if not (is_renter or is_owner):
        flash("You do not have permission to cancel this booking.", "danger")
        return redirect(url_for("bookings.my_bookings"))

    if booking.status == "confirmed":
        flash("Cannot cancel a confirmed (paid) booking.", "warning")
        return redirect(url_for("bookings.my_bookings"))

    booking.status = "cancelled"
    db.session.commit()
    flash("Booking cancelled.", "info")
    return redirect(url_for("bookings.my_bookings"))
