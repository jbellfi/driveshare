"""
DriveShare – Payment Routes
Handles: pay for a booking.
Uses: Proxy pattern (PaymentProxy validates before PaymentService executes).
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user

from models import Booking
from patterns.proxy import payment_proxy

payments_bp = Blueprint("payments", __name__, url_prefix="/payments")


@payments_bp.route("/<int:booking_id>", methods=["GET", "POST"])
@login_required
def pay(booking_id):
    """
    Display payment summary and process it via the PaymentProxy.
    The proxy checks balance and booking validity before delegating
    to the real PaymentService.
    """
    booking = Booking.query.get_or_404(booking_id)

    if booking.renter_id != current_user.id:
        flash("You cannot pay for someone else's booking.", "danger")
        return redirect(url_for("bookings.my_bookings"))

    if request.method == "POST":
        owner_id = booking.car.owner_id

        # ── Proxy pattern: goes through PaymentProxy, never PaymentService directly
        result = payment_proxy.process_payment(
            renter_id  = current_user.id,
            owner_id   = owner_id,
            booking_id = booking_id,
            amount     = booking.total_price,
        )

        if result["success"]:
            flash(result["message"], "success")
            return redirect(url_for("bookings.my_bookings"))
        else:
            flash(result["message"], "danger")

    return render_template("payments/pay.html", booking=booking)
