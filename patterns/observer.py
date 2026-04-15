"""
DriveShare – PATTERN 2: Observer
===================================
Intent: Define a one-to-many dependency so that when one object (Subject)
        changes state, all its dependents (Observers) are notified and
        updated automatically.

Application in DriveShare:
    Renters can "watch" cars they are interested in. When an owner updates
    a car's price or toggles availability, the Car (Subject) notifies all
    watching Renters (Observers) by creating in-app Notifications.

Roles:
    CarSubject      →  Subject interface  (defines attach/detach/notify)
    Car             →  Concrete Subject   (holds state; notifies on change)
    WatcherObserver →  Observer interface (defines update())
    RenterObserver  →  Concrete Observer  (creates Notification records)
"""

from abc import ABC, abstractmethod


# ─── Observer interface ───────────────────────────────────────────────────────

class WatcherObserver(ABC):
    """
    Abstract base class for all observers that watch a car for changes.
    Any class that wants to be notified must implement update().
    """

    @abstractmethod
    def update(self, car_id: int, event: str, new_value) -> None:
        """
        Called by the Subject when a change occurs.

        Args:
            car_id:    ID of the car that changed.
            event:     Type of change ('price_drop' | 'available').
            new_value: The updated value (new price or True/False).
        """


# ─── Subject interface ────────────────────────────────────────────────────────

class CarSubject(ABC):
    """
    Abstract Subject that all observable cars must implement.
    Defines the three core Subject operations: attach, detach, notify.
    """

    @abstractmethod
    def attach(self, observer: WatcherObserver) -> None:
        """Register a new observer to receive updates."""

    @abstractmethod
    def detach(self, observer: WatcherObserver) -> None:
        """Unregister an observer so it stops receiving updates."""

    @abstractmethod
    def notify_observers(self, event: str, new_value) -> None:
        """Push a change notification to all registered observers."""


# ─── Concrete Subject ─────────────────────────────────────────────────────────

class CarNotifier(CarSubject):
    """
    Concrete Subject that wraps a Car's mutable state.
    Maintains an in-memory list of observers and notifies them whenever
    price or availability is updated.

    In production this would integrate with the database Car row;
    here we keep it as a pure-Python object to demonstrate the pattern
    cleanly.  The Flask routes call notify_car_watchers() (below) which
    creates the actual DB Notification records via RenterObserver.
    """

    def __init__(self, car_id: int, price: float, available: bool):
        self._car_id    = car_id
        self._price     = price
        self._available = available
        self._observers: list[WatcherObserver] = []

    # ── Subject interface ─────────────────────────────────────────────────
    def attach(self, observer: WatcherObserver) -> None:
        """Add observer to the notification list (idempotent)."""
        if observer not in self._observers:
            self._observers.append(observer)

    def detach(self, observer: WatcherObserver) -> None:
        """Remove observer; silently ignore if not present."""
        self._observers = [o for o in self._observers if o is not observer]

    def notify_observers(self, event: str, new_value) -> None:
        """Iterate over all observers and push the event to each one."""
        for observer in self._observers:
            observer.update(self._car_id, event, new_value)

    # ── State setters (trigger notifications) ────────────────────────────
    def set_price(self, new_price: float) -> None:
        """Update price and notify watchers of the price drop."""
        if new_price < self._price:          # only notify on a price *drop*
            self._price = new_price
            self.notify_observers("price_drop", new_price)
        else:
            self._price = new_price          # update silently for price rises

    def set_available(self, available: bool) -> None:
        """Toggle availability and notify watchers when car becomes available."""
        self._available = available
        if available:
            self.notify_observers("available", True)

    @property
    def car_id(self) -> int:
        return self._car_id


# ─── Concrete Observer ────────────────────────────────────────────────────────

class RenterObserver(WatcherObserver):
    """
    Concrete Observer for a single renter watching a specific car.
    On update, it writes a Notification record to the database so the
    renter sees the alert in their dashboard.

    Args:
        user_id:   Database ID of the watching renter.
        max_price: The renter's price threshold (notify if price ≤ max_price).
                   None means "notify on any price drop".
    """

    def __init__(self, user_id: int, max_price: float | None = None):
        self._user_id   = user_id
        self._max_price = max_price

    def update(self, car_id: int, event: str, new_value) -> None:
        """
        Receive a change event from the Subject.
        Create a DB Notification if the renter's conditions are met.
        Import is deferred to avoid circular imports at module load time.
        """
        from models import db, Notification, Car

        car = Car.query.get(car_id)
        if car is None:
            return

        # Determine whether to fire a notification based on event type
        if event == "price_drop":
            # Only notify if the new price is at or below the renter's threshold
            if self._max_price is None or new_value <= self._max_price:
                msg = (f"Price alert: '{car.year} {car.make} {car.model}' "
                       f"is now ${new_value:.2f}/day — matches your watch criteria!")
                self._create_notification(msg)

        elif event == "available":
            msg = (f"Availability alert: '{car.year} {car.make} {car.model}' "
                   f"is now available for booking!")
            self._create_notification(msg)

    def _create_notification(self, message: str) -> None:
        """Persist the notification to the database."""
        from models import db, Notification
        notif = Notification(user_id=self._user_id, message=message)
        db.session.add(notif)
        db.session.commit()

    def __repr__(self) -> str:
        return f"<RenterObserver user={self._user_id} max_price={self._max_price}>"


# ─── Helper used by Flask routes ──────────────────────────────────────────────

def notify_car_watchers(car, event: str, new_value, old_price=None) -> None:
    """
    Convenience function called by car-update routes.
    Builds a CarNotifier, attaches a RenterObserver for every DB CarWatch
    entry on this car, then fires the notification.

    Args:
        car:       SQLAlchemy Car object being updated.
        event:     'price_drop' or 'available'.
        new_value: Updated price (float) or availability (bool).
    """
    from models import CarWatch

    # Build the in-memory subject (no DB state mutation here)
    notifier = CarNotifier(
    car_id    = car.id,
    price     = old_price if old_price is not None else car.price_per_day,
    available = car.is_available
    )

    # Attach one RenterObserver per watcher record in the database
    for watch in CarWatch.query.filter_by(car_id=car.id).all():
        observer = RenterObserver(
            user_id   = watch.user_id,
            max_price = watch.max_price
        )
        notifier.attach(observer)

    # Trigger the notification pipeline
    if event == "price_drop":
        notifier.set_price(new_value)
    elif event == "available":
        notifier.set_available(new_value)
