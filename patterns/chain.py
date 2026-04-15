"""
DriveShare – PATTERN 5: Chain of Responsibility
=================================================
Intent: Avoid coupling the sender of a request to its receiver by giving
        more than one object a chance to handle the request. Chain the
        receiving objects and pass the request along the chain until one
        handles it.

Application in DriveShare:
    Password recovery requires the user to correctly answer all three
    security questions set during registration. Each question is one
    handler in the chain. A wrong answer at any node breaks the chain
    and resets the process — the user never gets a reset link unless all
    three questions are answered correctly in sequence.

Roles:
    SecurityHandler   →  Abstract Handler   (defines set_next() and handle())
    Question1Handler  →  Concrete Handler   (validates security answer 1)
    Question2Handler  →  Concrete Handler   (validates security answer 2)
    Question3Handler  →  Concrete Handler   (validates security answer 3)
    ResetHandler      →  Concrete Handler   (grants password reset on success)
"""

from abc import ABC, abstractmethod


# ─── Abstract Handler ─────────────────────────────────────────────────────────

class SecurityHandler(ABC):
    """
    Abstract base class for all handlers in the recovery chain.

    Provides:
        set_next()  — links this handler to the next in the chain.
        handle()    — template method: subclasses implement _check().
    """

    def __init__(self):
        # Reference to the next handler; None means end of chain
        self._next_handler: "SecurityHandler | None" = None

    def set_next(self, handler: "SecurityHandler") -> "SecurityHandler":
        """
        Link the next handler and return it so calls can be chained:
            h1.set_next(h2).set_next(h3)
        """
        self._next_handler = handler
        return handler          # enables fluent chaining

    def handle(self, request: dict) -> dict:
        """
        Template method:
            1. Run this node's check via _check().
            2. If check passes AND there's a next handler, forward the request.
            3. If check fails, return a failure result immediately (chain stops).
        """
        result = self._check(request)

        if not result["success"]:
            # Wrong answer — chain breaks here; do NOT forward
            return result

        if self._next_handler:
            # Answer correct — pass to next handler in the chain
            return self._next_handler.handle(request)

        # No next handler and check passed — end of chain (success)
        return result

    @abstractmethod
    def _check(self, request: dict) -> dict:
        """
        Subclasses implement their specific validation here.
        Must return a dict: { success: bool, message: str, ... }.
        """


# ─── Concrete Handlers ────────────────────────────────────────────────────────

class Question1Handler(SecurityHandler):
    """
    Handler 1: validates the answer to the user's first security question.
    Case-insensitive comparison so capitalisation differences don't penalise users.
    """

    def _check(self, request: dict) -> dict:
        user    = request.get("user")
        answer1 = request.get("answer1", "").strip().lower()

        if user and answer1 == user.security_a1.strip().lower():
            return {"success": True, "message": "Question 1 answered correctly."}
        return {
            "success": False,
            "message": "Incorrect answer to security question 1. Please try again.",
            "failed_at": 1
        }


class Question2Handler(SecurityHandler):
    """Handler 2: validates the answer to the user's second security question."""

    def _check(self, request: dict) -> dict:
        user    = request.get("user")
        answer2 = request.get("answer2", "").strip().lower()

        if user and answer2 == user.security_a2.strip().lower():
            return {"success": True, "message": "Question 2 answered correctly."}
        return {
            "success": False,
            "message": "Incorrect answer to security question 2. Please try again.",
            "failed_at": 2
        }


class Question3Handler(SecurityHandler):
    """Handler 3: validates the answer to the user's third security question."""

    def _check(self, request: dict) -> dict:
        user    = request.get("user")
        answer3 = request.get("answer3", "").strip().lower()

        if user and answer3 == user.security_a3.strip().lower():
            return {"success": True, "message": "Question 3 answered correctly."}
        return {
            "success": False,
            "message": "Incorrect answer to security question 3. Please try again.",
            "failed_at": 3
        }


class ResetHandler(SecurityHandler):
    """
    Final handler: reached only if all three previous handlers succeeded.
    Updates the user's password in the database and returns a success result.
    """

    def _check(self, request: dict) -> dict:
        user         = request.get("user")
        new_password = request.get("new_password", "")

        if not new_password or len(new_password) < 6:
            return {
                "success": False,
                "message": "New password must be at least 6 characters."
            }

        # Persist the new hashed password
        user.set_password(new_password)

        from models import db
        db.session.commit()

        return {
            "success":  True,
            "message":  "Password reset successfully! You can now log in.",
            "reset":    True
        }


# ─── Chain builder ────────────────────────────────────────────────────────────

def build_recovery_chain() -> SecurityHandler:
    """
    Assemble the complete chain:
        Question1Handler → Question2Handler → Question3Handler → ResetHandler

    Returns the head of the chain (Question1Handler).
    Routes call: result = build_recovery_chain().handle(request_dict)
    """
    q1    = Question1Handler()
    q2    = Question2Handler()
    q3    = Question3Handler()
    reset = ResetHandler()

    # Wire the chain: q1 → q2 → q3 → reset
    q1.set_next(q2).set_next(q3).set_next(reset)

    return q1   # caller interacts only with the head
