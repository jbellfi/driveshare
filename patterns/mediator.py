"""
DriveShare – PATTERN 6: Mediator
===================================
Intent: Define an object that encapsulates how a set of objects interact.
        Mediator promotes loose coupling by keeping objects from referring
        to each other explicitly, letting you vary their interaction independently.

Application in DriveShare:
    The booking workflow involves multiple components: a SearchPanel (finds cars),
    a BookingForm (collects dates), and a CalendarView (shows availability).
    Without a mediator each component would call the others directly, creating
    tight coupling.  BookingMediator owns the shared state (selected car,
    selected dates) and orchestrates the interaction between components.

Roles:
    BookingMediatorInterface  →  Mediator interface
    BookingMediator           →  Concrete Mediator
    SearchPanel               →  Colleague
    BookingForm               →  Colleague
    CalendarView              →  Colleague
"""

from abc import ABC, abstractmethod
from datetime import date


# ─── Mediator interface ───────────────────────────────────────────────────────

class BookingMediatorInterface(ABC):
    """Abstract interface that all mediator implementations must satisfy."""

    @abstractmethod
    def notify(self, sender: str, event: str, data: dict) -> None:
        """
        Called by a Colleague when something important happens.

        Args:
            sender: name of the component sending the event.
            event:  descriptive event name (e.g. 'car_selected').
            data:   event payload dictionary.
        """

    @abstractmethod
    def get_state(self) -> dict:
        """Return the mediator's current shared state snapshot."""


# ─── Concrete Mediator ────────────────────────────────────────────────────────

class BookingMediator(BookingMediatorInterface):
    """
    Concrete Mediator that coordinates all booking-related UI components.

    Shared state owned by the mediator (no component stores this itself):
        selected_car_id  — which car the renter is looking at
        start_date       — desired rental start date
        end_date         — desired rental end date
        conflict         — True if the selected dates are already booked
        total_price      — computed rental cost
    """

    def __init__(self):
        # ── Shared state ─────────────────────────────────────────────────
        self._selected_car_id: int | None  = None
        self._start_date:      date | None = None
        self._end_date:        date | None = None
        self._conflict:        bool        = False
        self._total_price:     float       = 0.0

        # ── Registered colleagues ─────────────────────────────────────────
        self._search_panel:  "SearchPanel | None"   = None
        self._booking_form:  "BookingForm | None"   = None
        self._calendar_view: "CalendarView | None"  = None

    # ── Colleague registration ────────────────────────────────────────────
    def register_search_panel(self, panel: "SearchPanel") -> None:
        self._search_panel = panel

    def register_booking_form(self, form: "BookingForm") -> None:
        self._booking_form = form

    def register_calendar_view(self, cal: "CalendarView") -> None:
        self._calendar_view = cal

    # ── Core mediator method ──────────────────────────────────────────────
    def notify(self, sender: str, event: str, data: dict) -> None:
        """
        React to component events and coordinate the other components.

        Event routing table:
            SearchPanel  → 'car_selected'   : update shared car; refresh calendar & form
            BookingForm  → 'dates_selected' : check for conflicts; recompute total
            CalendarView → 'date_clicked'   : forward date to booking form
        """

        if sender == "SearchPanel" and event == "car_selected":
            self._selected_car_id = data.get("car_id")
            self._total_price     = 0.0
            self._conflict        = False

            # Inform other components a new car is selected
            if self._calendar_view:
                self._calendar_view.on_mediator_update("car_selected", data)
            if self._booking_form:
                self._booking_form.on_mediator_update("car_selected", data)

        elif sender == "BookingForm" and event == "dates_selected":
            self._start_date = data.get("start_date")
            self._end_date   = data.get("end_date")

            # Check for booking conflicts with existing reservations
            self._conflict = self._check_conflict(
                self._selected_car_id, self._start_date, self._end_date
            )

            # Compute total price if no conflict
            if not self._conflict and self._selected_car_id:
                self._total_price = self._compute_total(
                    self._selected_car_id, self._start_date, self._end_date
                )

            # Update the calendar view to highlight the selected range
            if self._calendar_view:
                self._calendar_view.on_mediator_update("dates_selected", {
                    "start": self._start_date,
                    "end":   self._end_date,
                    "conflict": self._conflict
                })

        elif sender == "CalendarView" and event == "date_clicked":
            # Forward a date selection from the calendar to the booking form
            if self._booking_form:
                self._booking_form.on_mediator_update("date_suggested", data)

    def get_state(self) -> dict:
        """Return a snapshot of shared booking state for routes to read."""
        return {
            "car_id":      self._selected_car_id,
            "start_date":  self._start_date,
            "end_date":    self._end_date,
            "conflict":    self._conflict,
            "total_price": self._total_price,
        }

    # ── Private helpers ───────────────────────────────────────────────────
    @staticmethod
    def _check_conflict(car_id: int | None,
                        start: date | None,
                        end:   date | None) -> bool:
        """
        Query the database to see if any confirmed/pending booking overlaps
        with the requested date range for this car.
        """
        if not all([car_id, start, end]):
            return False

        from models import Booking
        overlap = Booking.query.filter(
            Booking.car_id == car_id,
            Booking.status != "cancelled",
            Booking.start_date <= end,
            Booking.end_date   >= start,
        ).first()

        return overlap is not None

    @staticmethod
    def _compute_total(car_id: int, start: date, end: date) -> float:
        """Calculate rental cost = price_per_day × number of days."""
        if not all([car_id, start, end]) or end <= start:
            return 0.0

        from models import Car
        car = Car.query.get(car_id)
        if not car:
            return 0.0

        days = (end - start).days
        return round(car.price_per_day * days, 2)


# ─── Colleague base class ─────────────────────────────────────────────────────

class Colleague(ABC):
    """
    Base class for all components that communicate via the mediator.
    Each colleague holds a reference to the mediator instead of other colleagues.
    """

    def __init__(self, mediator: BookingMediatorInterface):
        self._mediator = mediator

    @abstractmethod
    def on_mediator_update(self, event: str, data: dict) -> None:
        """Called by the mediator to push an update to this component."""


# ─── Concrete Colleagues ──────────────────────────────────────────────────────

class SearchPanel(Colleague):
    """
    Colleague: handles car search/filter logic.
    When a renter selects a car, notifies the mediator.
    """

    def select_car(self, car_id: int) -> None:
        """Renter picks a car from search results."""
        self._mediator.notify("SearchPanel", "car_selected", {"car_id": car_id})

    def on_mediator_update(self, event: str, data: dict) -> None:
        # SearchPanel doesn't react to mediator events in this implementation
        pass


class BookingForm(Colleague):
    """
    Colleague: collects start/end dates from the renter.
    Notifies the mediator when dates are submitted.
    """
    def __init__(self, mediator: BookingMediatorInterface):
        super().__init__(mediator)
        self._suggested_start: date | None = None

    def submit_dates(self, start: date, end: date) -> None:
        """Renter submits their desired rental window."""
        self._mediator.notify("BookingForm", "dates_selected",
                              {"start_date": start, "end_date": end})

    def on_mediator_update(self, event: str, data: dict) -> None:
        """Accept a date suggestion forwarded from CalendarView."""
        if event == "date_suggested":
            self._suggested_start = data.get("date")


class CalendarView(Colleague):
    """
    Colleague: displays an availability calendar for the selected car.
    Forwards clicked dates to the mediator for the BookingForm.
    """

    def click_date(self, clicked_date: date) -> None:
        """User clicks a date on the calendar widget."""
        self._mediator.notify("CalendarView", "date_clicked",
                              {"date": clicked_date})

    def on_mediator_update(self, event: str, data: dict) -> None:
        # In a real UI this would re-render the calendar; logged here for demo
        if event == "car_selected":
            print(f"[CalendarView] Loading availability for car {data.get('car_id')}")
        elif event == "dates_selected":
            status = "CONFLICT" if data.get("conflict") else "OK"
            print(f"[CalendarView] Date range {data.get('start')} → "
                  f"{data.get('end')} status: {status}")


# ─── Factory used by Flask routes ─────────────────────────────────────────────

def create_booking_mediator() -> BookingMediator:
    """
    Build and wire a fresh BookingMediator with all three colleagues.
    Flask routes call this to get a ready-to-use mediator for one request cycle.
    """
    mediator     = BookingMediator()
    search_panel = SearchPanel(mediator)
    booking_form = BookingForm(mediator)
    calendar     = CalendarView(mediator)

    mediator.register_search_panel(search_panel)
    mediator.register_booking_form(booking_form)
    mediator.register_calendar_view(calendar)

    return mediator
