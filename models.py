"""
DriveShare – Database Models
Defines every table in the SQLite database using Flask-SQLAlchemy ORM.
Flask-Login requires the User model to implement a few helper properties.
"""

from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


# ─── User ────────────────────────────────────────────────────────────────────

class User(UserMixin, db.Model):
    """
    Represents a platform user who can act as an owner, renter, or both.
    Stores hashed password and three security Q&A pairs used by the
    Chain-of-Responsibility password-recovery flow.
    """
    __tablename__ = "users"

    id            = db.Column(db.Integer, primary_key=True)
    username      = db.Column(db.String(80),  unique=True, nullable=False)
    email         = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)

    # Security questions for password recovery (Chain of Responsibility)
    security_q1   = db.Column(db.String(200), nullable=False)
    security_a1   = db.Column(db.String(200), nullable=False)
    security_q2   = db.Column(db.String(200), nullable=False)
    security_a2   = db.Column(db.String(200), nullable=False)
    security_q3   = db.Column(db.String(200), nullable=False)
    security_a3   = db.Column(db.String(200), nullable=False)

    # Simulated wallet balance for the Proxy payment flow
    balance       = db.Column(db.Float, default=500.0)

    # Relationships
    cars          = db.relationship("Car",         back_populates="owner",  lazy=True)
    bookings      = db.relationship("Booking",     back_populates="renter", lazy=True)
    sent_messages = db.relationship("Message",     foreign_keys="Message.sender_id",
                                    back_populates="sender",   lazy=True)
    recv_messages = db.relationship("Message",     foreign_keys="Message.receiver_id",
                                    back_populates="receiver", lazy=True)
    watches       = db.relationship("CarWatch",    back_populates="user",   lazy=True)
    notifications = db.relationship("Notification",back_populates="user",   lazy=True)

    # ── password helpers ──────────────────────────────────────────────────
    def set_password(self, password: str) -> None:
        """Hash and store password using Werkzeug's PBKDF2 implementation."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        """Return True if the provided plaintext matches the stored hash."""
        return check_password_hash(self.password_hash, password)

    def __repr__(self) -> str:
        return f"<User {self.username}>"


# ─── Car ─────────────────────────────────────────────────────────────────────

class Car(db.Model):
    """
    Represents a vehicle listed for rent.
    Built using the Builder pattern (see patterns/builder.py).
    Acts as the Subject in the Observer pattern (see patterns/observer.py).
    """
    __tablename__ = "cars"

    id            = db.Column(db.Integer, primary_key=True)
    owner_id      = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    make          = db.Column(db.String(80),  nullable=False)
    model         = db.Column(db.String(80),  nullable=False)
    year          = db.Column(db.Integer,     nullable=False)
    mileage       = db.Column(db.Integer,     default=0)
    location      = db.Column(db.String(200), nullable=False)
    price_per_day = db.Column(db.Float,       nullable=False)
    description   = db.Column(db.Text,        default="")
    is_available  = db.Column(db.Boolean,     default=True)

    # Relationships
    owner    = db.relationship("User",     back_populates="cars")
    bookings = db.relationship("Booking",  back_populates="car",  lazy=True)
    watches  = db.relationship("CarWatch", back_populates="car",  lazy=True)

    def __repr__(self) -> str:
        return f"<Car {self.year} {self.make} {self.model}>"


# ─── Booking ──────────────────────────────────────────────────────────────────

class Booking(db.Model):
    """
    Represents a rental reservation.
    The Mediator pattern coordinates the booking workflow (patterns/mediator.py).
    The Proxy pattern handles payment when status moves to 'confirmed'.
    """
    __tablename__ = "bookings"

    id          = db.Column(db.Integer, primary_key=True)
    car_id      = db.Column(db.Integer, db.ForeignKey("cars.id"),   nullable=False)
    renter_id   = db.Column(db.Integer, db.ForeignKey("users.id"),  nullable=False)
    start_date  = db.Column(db.Date,    nullable=False)
    end_date    = db.Column(db.Date,    nullable=False)
    total_price = db.Column(db.Float,   nullable=False)
    # Possible statuses: 'pending' | 'confirmed' | 'cancelled'
    status      = db.Column(db.String(20), default="pending")
    created_at  = db.Column(db.DateTime,   default=datetime.utcnow)

    # Relationships
    car    = db.relationship("Car",  back_populates="bookings")
    renter = db.relationship("User", back_populates="bookings")

    def __repr__(self) -> str:
        return f"<Booking {self.id} – {self.status}>"


# ─── Message ──────────────────────────────────────────────────────────────────

class Message(db.Model):
    """In-app message exchanged between two users (owner ↔ renter)."""
    __tablename__ = "messages"

    id          = db.Column(db.Integer, primary_key=True)
    sender_id   = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    receiver_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    body        = db.Column(db.Text,    nullable=False)
    timestamp   = db.Column(db.DateTime, default=datetime.utcnow)
    is_read     = db.Column(db.Boolean,  default=False)

    sender   = db.relationship("User", foreign_keys=[sender_id],   back_populates="sent_messages")
    receiver = db.relationship("User", foreign_keys=[receiver_id], back_populates="recv_messages")

    def __repr__(self) -> str:
        return f"<Message {self.sender_id}→{self.receiver_id}>"


# ─── CarWatch ─────────────────────────────────────────────────────────────────

class CarWatch(db.Model):
    """
    Represents a renter 'watching' a car.
    Used by the Observer pattern: when a car's price or availability changes,
    all CarWatch entries for that car trigger notifications (patterns/observer.py).
    """
    __tablename__ = "car_watches"

    id        = db.Column(db.Integer, primary_key=True)
    car_id    = db.Column(db.Integer, db.ForeignKey("cars.id"),  nullable=False)
    user_id   = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    # Renter-defined max price — if price drops at or below this, notify them
    max_price = db.Column(db.Float, nullable=True)

    car  = db.relationship("Car",  back_populates="watches")
    user = db.relationship("User", back_populates="watches")

    def __repr__(self) -> str:
        return f"<CarWatch user={self.user_id} car={self.car_id}>"


# ─── Notification ─────────────────────────────────────────────────────────────

class Notification(db.Model):
    """
    In-app notification. Created by the Observer pattern when watched cars
    change, and by the Proxy pattern when a payment completes.
    """
    __tablename__ = "notifications"

    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    message    = db.Column(db.Text,    nullable=False)
    is_read    = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship("User", back_populates="notifications")

    def __repr__(self) -> str:
        return f"<Notification user={self.user_id}>"
