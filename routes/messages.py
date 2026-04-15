"""
DriveShare – Messaging Routes
Handles: inbox, send message, mark as read.
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user

from models import db, Message, User

messages_bp = Blueprint("messages", __name__, url_prefix="/messages")


@messages_bp.route("/")
@login_required
def inbox():
    """Show all conversations involving the current user."""
    received = (Message.query
                .filter_by(receiver_id=current_user.id)
                .order_by(Message.timestamp.desc())
                .all())
    sent = (Message.query
            .filter_by(sender_id=current_user.id)
            .order_by(Message.timestamp.desc())
            .all())
    # Mark all received messages as read
    for msg in received:
        if not msg.is_read:
            msg.is_read = True
    db.session.commit()
    return render_template("messages/inbox.html", received=received, sent=sent)


@messages_bp.route("/send/<int:receiver_id>", methods=["GET", "POST"])
@login_required
def send_message(receiver_id):
    """Send a message to another user."""
    receiver = User.query.get_or_404(receiver_id)

    if request.method == "POST":
        body = request.form.get("body", "").strip()
        if not body:
            flash("Message cannot be empty.", "warning")
            return redirect(url_for("messages.send_message", receiver_id=receiver_id))

        msg = Message(sender_id=current_user.id, receiver_id=receiver_id, body=body)
        db.session.add(msg)
        db.session.commit()
        flash(f"Message sent to {receiver.username}.", "success")
        return redirect(url_for("messages.inbox"))

    return render_template("messages/send.html", receiver=receiver)
