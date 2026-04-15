"""
DriveShare – PATTERN 3: Builder
===================================
Intent: Separate the construction of a complex object from its representation
        so that the same construction process can create different representations.

Application in DriveShare:
    A Car listing has many attributes — some required (make, model, year,
    location, price) and some optional (mileage, description, availability).
    The Builder pattern lets us construct a Car listing step-by-step using
    a fluent API without a constructor overloaded with optional parameters.

Roles:
    CarListingBuilder  →  Concrete Builder   (fluent setters + build())
    CarListing         →  Product            (the finished, immutable-ish object)
    ListingDirector    →  Director           (pre-built templates for common listing types)
"""

from dataclasses import dataclass, field


# ─── Product ──────────────────────────────────────────────────────────────────

@dataclass
class CarListing:
    """
    Product: the finished car listing object produced by the builder.
    All required fields are present; optional fields have sensible defaults.
    This object is converted into a SQLAlchemy Car row by the Flask route.
    """
    make:          str
    model:         str
    year:          int
    location:      str
    price_per_day: float
    mileage:       int   = 0
    description:   str   = ""
    is_available:  bool  = True

    def __str__(self) -> str:
        return (f"{self.year} {self.make} {self.model} | "
                f"{self.location} | ${self.price_per_day}/day")


# ─── Concrete Builder ─────────────────────────────────────────────────────────

class CarListingBuilder:
    """
    Concrete Builder that constructs a CarListing step-by-step.
    Every setter returns `self` to enable a fluent (method-chaining) API:

        listing = (
            CarListingBuilder()
            .set_make("Toyota")
            .set_model("Camry")
            .set_year(2021)
            .set_location("Detroit, MI")
            .set_price(45.00)
            .set_mileage(32000)
            .set_description("Clean, smoke-free interior.")
            .build()
        )
    """

    def __init__(self):
        # Reset internal state on each new builder instance
        self._reset()

    def _reset(self) -> None:
        """Initialize all fields to their default/empty state."""
        self._make:          str   = ""
        self._model:         str   = ""
        self._year:          int   = 0
        self._location:      str   = ""
        self._price_per_day: float = 0.0
        self._mileage:       int   = 0
        self._description:   str   = ""
        self._is_available:  bool  = True

    # ── Required field setters ────────────────────────────────────────────

    def set_make(self, make: str) -> "CarListingBuilder":
        """Set the vehicle manufacturer (e.g. 'Toyota', 'Ford')."""
        self._make = make
        return self

    def set_model(self, model: str) -> "CarListingBuilder":
        """Set the vehicle model name (e.g. 'Camry', 'F-150')."""
        self._model = model
        return self

    def set_year(self, year: int) -> "CarListingBuilder":
        """Set the model year. Must be a four-digit integer."""
        if year < 1900 or year > 2100:
            raise ValueError(f"Invalid year: {year}")
        self._year = year
        return self

    def set_location(self, location: str) -> "CarListingBuilder":
        """Set the pickup location (city, address, or landmark)."""
        self._location = location
        return self

    def set_price(self, price: float) -> "CarListingBuilder":
        """Set the rental price in USD per day. Must be positive."""
        if price <= 0:
            raise ValueError("Price must be greater than zero.")
        self._price_per_day = price
        return self

    # ── Optional field setters ────────────────────────────────────────────

    def set_mileage(self, mileage: int) -> "CarListingBuilder":
        """Set current odometer reading in miles (optional, defaults to 0)."""
        self._mileage = max(0, mileage)
        return self

    def set_description(self, description: str) -> "CarListingBuilder":
        """Add a free-text description (optional)."""
        self._description = description
        return self

    def set_available(self, available: bool) -> "CarListingBuilder":
        """Mark the listing as immediately available or not (defaults True)."""
        self._is_available = available
        return self

    # ── Build ─────────────────────────────────────────────────────────────

    def build(self) -> CarListing:
        """
        Validate required fields and return the finished CarListing product.
        Resets internal state afterwards so the builder can be reused.

        Raises:
            ValueError: if any required field is missing.
        """
        errors = []
        if not self._make:          errors.append("make")
        if not self._model:         errors.append("model")
        if not self._year:          errors.append("year")
        if not self._location:      errors.append("location")
        if not self._price_per_day: errors.append("price_per_day")

        if errors:
            raise ValueError(f"Missing required fields: {', '.join(errors)}")

        listing = CarListing(
            make          = self._make,
            model         = self._model,
            year          = self._year,
            location      = self._location,
            price_per_day = self._price_per_day,
            mileage       = self._mileage,
            description   = self._description,
            is_available  = self._is_available,
        )

        self._reset()   # ready for next use
        return listing


# ─── Director ─────────────────────────────────────────────────────────────────

class ListingDirector:
    """
    Director that knows how to construct common listing 'templates'.
    The Director drives the Builder through a predefined sequence of
    setter calls so owners don't have to remember which fields to set
    for each vehicle category.
    """

    def __init__(self, builder: CarListingBuilder):
        self._builder = builder

    def build_economy_listing(self, make, model, year, location) -> CarListing:
        """
        Economy car template: low price, all required fields.
        Owner only needs to provide identity info; price is preset.
        """
        return (
            self._builder
            .set_make(make)
            .set_model(model)
            .set_year(year)
            .set_location(location)
            .set_price(35.00)
            .set_description("Affordable economy car — great fuel efficiency.")
            .build()
        )

    def build_luxury_listing(self, make, model, year, location) -> CarListing:
        """
        Luxury car template: higher price, premium description.
        """
        return (
            self._builder
            .set_make(make)
            .set_model(model)
            .set_year(year)
            .set_location(location)
            .set_price(150.00)
            .set_description("Premium luxury vehicle — leather interior, full tech package.")
            .build()
        )


# ─── Helper used by Flask routes ──────────────────────────────────────────────

def build_car_from_form(form_data: dict) -> CarListing:
    """
    Convenience function: constructs a CarListing from a Flask form dict.
    Called by the 'new car' route so the route handler stays thin.

    Args:
        form_data: request.form dict from the submitted HTML form.

    Returns:
        CarListing ready to be persisted as a Car DB row.
    """
    builder = CarListingBuilder()
    return (
        builder
        .set_make(form_data.get("make", ""))
        .set_model(form_data.get("model", ""))
        .set_year(int(form_data.get("year", 0)))
        .set_location(form_data.get("location", ""))
        .set_price(float(form_data.get("price_per_day", 0)))
        .set_mileage(int(form_data.get("mileage", 0) or 0))
        .set_description(form_data.get("description", ""))
        .build()
    )
