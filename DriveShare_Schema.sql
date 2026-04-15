
CREATE TABLE users (
    id            INTEGER      PRIMARY KEY AUTOINCREMENT,
    username      VARCHAR(80)  NOT NULL UNIQUE,
    email         VARCHAR(120) NOT NULL UNIQUE,
    password_hash VARCHAR(256) NOT NULL,           -- PBKDF2 hashed via Werkzeug

    -- Chain of Responsibility: three security questions for password recovery
    security_q1   VARCHAR(200) NOT NULL,
    security_a1   VARCHAR(200) NOT NULL,
    security_q2   VARCHAR(200) NOT NULL,
    security_a2   VARCHAR(200) NOT NULL,
    security_q3   VARCHAR(200) NOT NULL,
    security_a3   VARCHAR(200) NOT NULL,

    -- Proxy pattern: simulated wallet balance for payment processing
    balance       FLOAT        DEFAULT 500.0
);


-- ── cars ─────────────────────────────────────────────────────────────
-- Vehicles listed for rent by owners.
-- Built using the Builder pattern (CarListingBuilder).
-- Acts as the Subject in the Observer pattern.

CREATE TABLE cars (
    id            INTEGER      PRIMARY KEY AUTOINCREMENT,
    owner_id      INTEGER      NOT NULL,
    make          VARCHAR(80)  NOT NULL,            -- e.g. 'Toyota'
    model         VARCHAR(80)  NOT NULL,            -- e.g. 'Camry'
    year          INTEGER      NOT NULL,
    mileage       INTEGER      DEFAULT 0,
    location      VARCHAR(200) NOT NULL,            -- pickup location
    price_per_day FLOAT        NOT NULL,
    description   TEXT         DEFAULT '',
    is_available  BOOLEAN      DEFAULT TRUE,        -- Observer: triggers notifications on change

    FOREIGN KEY (owner_id) REFERENCES users(id)
);


-- ── bookings ─────────────────────────────────────────────────────────
-- Rental reservations placed by renters on cars.
-- Created via the Mediator pattern (BookingMediator checks conflicts).
-- Confirmed via the Proxy pattern (PaymentProxy processes payment).
-- status: 'pending' | 'confirmed' | 'cancelled'

CREATE TABLE bookings (
    id            INTEGER      PRIMARY KEY AUTOINCREMENT,
    car_id        INTEGER      NOT NULL,
    renter_id     INTEGER      NOT NULL,
    start_date    DATE         NOT NULL,
    end_date      DATE         NOT NULL,
    total_price   FLOAT        NOT NULL,            -- price_per_day * days, computed by Mediator
    status        VARCHAR(20)  DEFAULT 'pending',   -- updated to 'confirmed' by PaymentService
    created_at    DATETIME     DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (car_id)    REFERENCES cars(id),
    FOREIGN KEY (renter_id) REFERENCES users(id)
);


-- ── messages ─────────────────────────────────────────────────────────
-- In-app messages between owners and renters.

CREATE TABLE messages (
    id          INTEGER  PRIMARY KEY AUTOINCREMENT,
    sender_id   INTEGER  NOT NULL,
    receiver_id INTEGER  NOT NULL,
    body        TEXT     NOT NULL,
    timestamp   DATETIME DEFAULT CURRENT_TIMESTAMP,
    is_read     BOOLEAN  DEFAULT FALSE,

    FOREIGN KEY (sender_id)   REFERENCES users(id),
    FOREIGN KEY (receiver_id) REFERENCES users(id)
);


-- ── car_watches ───────────────────────────────────────────────────────
-- Observer pattern: links a renter (user) to a car they are watching.
-- max_price is the renter-defined alert threshold:
--   NULL  = notify on any price drop or availability change
--   value = only notify if new price <= max_price

CREATE TABLE car_watches (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    car_id    INTEGER NOT NULL,
    user_id   INTEGER NOT NULL,
    max_price FLOAT   DEFAULT NULL,                 -- Observer: renter's alert threshold

    FOREIGN KEY (car_id)  REFERENCES cars(id),
    FOREIGN KEY (user_id) REFERENCES users(id)
);


-- ── notifications ─────────────────────────────────────────────────────
-- In-app notifications created by:
--   • Observer pattern (price drop / availability alerts)
--   • Proxy pattern (payment confirmation to both renter and owner)

CREATE TABLE notifications (
    id         INTEGER  PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER  NOT NULL,
    message    TEXT     NOT NULL,
    is_read    BOOLEAN  DEFAULT FALSE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (user_id) REFERENCES users(id)
);


-- ═══════════════════════════════════════════════════════════════════
-- INDEXES
-- ═══════════════════════════════════════════════════════════════════

-- Speed up lookups by owner / renter / car
CREATE INDEX idx_cars_owner       ON cars(owner_id);
CREATE INDEX idx_bookings_car     ON bookings(car_id);
CREATE INDEX idx_bookings_renter  ON bookings(renter_id);
CREATE INDEX idx_messages_receiver ON messages(receiver_id);
CREATE INDEX idx_watches_car      ON car_watches(car_id);
CREATE INDEX idx_watches_user     ON car_watches(user_id);
CREATE INDEX idx_notifs_user      ON notifications(user_id);


