"""
DriveShare – PATTERN 4: Proxy
===================================
Intent: Provide a surrogate or placeholder for another object to control
        access to it.

Application in DriveShare:
    DriveShare simulates a payment system (no real money moves). The
    PaymentProxy intercepts every payment request, validates the session and
    checks the renter's balance BEFORE delegating to the real PaymentService.
    Neither the UI nor any other code calls PaymentService directly.

Roles:
    IPaymentService  →  Subject interface  (shared contract)
    PaymentService   →  Real Subject       (updates balances, sends notifications)
    PaymentProxy     →  Proxy              (validates, then delegates)
"""

from abc import ABC, abstractmethod


# ─── Subject interface ────────────────────────────────────────────────────────

class IPaymentService(ABC):
    """
    Shared interface implemented by both PaymentProxy and PaymentService.
    This guarantees the proxy is a drop-in replacement for the real service
    — callers only ever depend on IPaymentService.
    """

    @abstractmethod
    def process_payment(self, renter_id: int, owner_id: int,
                        booking_id: int, amount: float) -> dict:
        """
        Execute or simulate a payment.

        Args:
            renter_id:  ID of the user paying.
            owner_id:   ID of the user receiving funds.
            booking_id: Booking being paid for.
            amount:     Dollar amount to transfer.

        Returns:
            dict with keys: success (bool), message (str).
        """


# ─── Real Subject ─────────────────────────────────────────────────────────────

class PaymentService(IPaymentService):
    """
    Real Subject: performs the actual (simulated) money transfer.
    Deducts amount from renter's balance, adds to owner's balance,
    updates booking status to 'confirmed', and sends Notifications to both.

    This class MUST NOT be called directly by Flask routes —
    always go through PaymentProxy.
    """

    def process_payment(self, renter_id: int, owner_id: int,
                        booking_id: int, amount: float) -> dict:
        """
        Simulate a payment by mutating User.balance values and creating
        Notification records for both parties.
        """
        from models import db, User, Booking, Notification

        renter  = User.query.get(renter_id)
        owner   = User.query.get(owner_id)
        booking = Booking.query.get(booking_id)

        # Deduct from renter, credit to owner
        renter.balance  -= amount
        owner.balance   += amount
        booking.status   = "confirmed"

        # Notify renter
        db.session.add(Notification(
            user_id = renter_id,
            message = (f"Payment of ${amount:.2f} sent for booking #{booking_id}. "
                       f"Your new balance is ${renter.balance:.2f}.")
        ))

        # Notify owner
        db.session.add(Notification(
            user_id = owner_id,
            message = (f"Payment of ${amount:.2f} received for booking #{booking_id}. "
                       f"Your new balance is ${owner.balance:.2f}.")
        ))

        db.session.commit()

        return {
            "success": True,
            "message": f"Payment of ${amount:.2f} processed successfully."
        }


# ─── Proxy ────────────────────────────────────────────────────────────────────

class PaymentProxy(IPaymentService):
    """
    Proxy: intercepts payment requests and applies pre-condition checks
    before delegating to the real PaymentService.

    Pre-conditions enforced by the proxy:
        1. The renter must exist in the database.
        2. The booking must exist and belong to the renter.
        3. The renter's balance must be sufficient.
        4. The booking must not already be confirmed (no double-charge).

    If all checks pass, the proxy forwards the call to PaymentService.
    """

    def __init__(self):
        # Lazy instantiation of real service — created only if proxy allows the call
        self._real_service: PaymentService | None = None

    def _get_real_service(self) -> PaymentService:
        """Create the real service instance on first use."""
        if self._real_service is None:
            self._real_service = PaymentService()
        return self._real_service

    def process_payment(self, renter_id: int, owner_id: int,
                        booking_id: int, amount: float) -> dict:
        """
        Run pre-condition checks; delegate to PaymentService only if valid.

        Returns a dict with success=False and a message if any check fails,
        so the route can display an appropriate error without exposing internals.
        """
        from models import User, Booking

        # ── Check 1: renter exists ────────────────────────────────────────
        renter = User.query.get(renter_id)
        if not renter:
            return {"success": False, "message": "Renter account not found."}

        # ── Check 2: booking exists and belongs to renter ─────────────────
        booking = Booking.query.get(booking_id)
        if not booking or booking.renter_id != renter_id:
            return {"success": False,
                    "message": "Booking not found or does not belong to you."}

        # ── Check 3: booking not already paid ─────────────────────────────
        if booking.status == "confirmed":
            return {"success": False, "message": "This booking has already been paid."}

        # ── Check 4: sufficient balance ───────────────────────────────────
        if renter.balance < amount:
            return {
                "success": False,
                "message": (f"Insufficient balance. "
                            f"You have ${renter.balance:.2f} but need ${amount:.2f}.")
            }

        # ── All checks passed — delegate to real service ──────────────────
        return self._get_real_service().process_payment(
            renter_id, owner_id, booking_id, amount
        )


# ─── Module-level proxy instance ──────────────────────────────────────────────

# Flask routes import this single proxy; they never touch PaymentService directly.
payment_proxy = PaymentProxy()
