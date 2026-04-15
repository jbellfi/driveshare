"""
DriveShare – PATTERN 1: Singleton
===================================
Intent: Ensure a class has only ONE instance and provide a global point of
        access to it.

Application in DriveShare:
    SessionManager holds the currently authenticated user's data for the
    duration of their session. By making it a Singleton we guarantee that
    every part of the application (routes, other patterns, utilities) reads
    from the same session state — there is never a second, conflicting copy.

Roles:
    SessionManager  →  Singleton  (the one and only instance)
    AuthService     →  Client     (calls SessionManager.get_instance())
    Any Flask route →  Client     (reads session data via get_instance())
"""


class SessionManager:
    """
    Singleton class that stores the currently logged-in user's session data.

    Implementation strategy: classic 'private class-level variable' approach.
        - _instance holds the single object once created.
        - get_instance() creates it on first call, then returns the same
          object on every subsequent call.
        - Direct instantiation via SessionManager() is intentionally not
          prevented here (Python lacks private constructors) but callers
          must always use get_instance() as documented.
    """

    # ── Class-level state ─────────────────────────────────────────────────
    _instance = None   # Holds the one and only SessionManager object

    def __init__(self):
        # Session payload — populated after successful login
        self._user_id   = None
        self._username  = None
        self._email     = None
        self._logged_in = False

    # ── Singleton access point ────────────────────────────────────────────
    @classmethod
    def get_instance(cls) -> "SessionManager":
        """
        Return the single SessionManager instance, creating it on first call.

        Usage:
            session = SessionManager.get_instance()
            session.login(user)
        """
        if cls._instance is None:
            cls._instance = SessionManager()
        return cls._instance

    # ── Session operations ────────────────────────────────────────────────
    def login(self, user) -> None:
        """
        Populate session data from a User model object after authentication.
        Called by AuthService once username + password are verified.
        """
        self._user_id   = user.id
        self._username  = user.username
        self._email     = user.email
        self._logged_in = True

    def logout(self) -> None:
        """Clear all session data when the user logs out."""
        self._user_id   = None
        self._username  = None
        self._email     = None
        self._logged_in = False

    # ── Property accessors ────────────────────────────────────────────────
    @property
    def is_logged_in(self) -> bool:
        return self._logged_in

    @property
    def user_id(self) -> int | None:
        return self._user_id

    @property
    def username(self) -> str | None:
        return self._username

    @property
    def email(self) -> str | None:
        return self._email

    def __repr__(self) -> str:
        return f"<SessionManager user={self._username} logged_in={self._logged_in}>"


# ─── AuthService (Client) ─────────────────────────────────────────────────────

class AuthService:
    """
    Client that uses the SessionManager Singleton to authenticate users.
    Demonstrates how a 'client' class requests the instance rather than
    creating its own SessionManager.
    """

    @staticmethod
    def authenticate(user, password: str) -> bool:
        """
        Verify the user's password; if correct, record the login in the
        global SessionManager instance.

        Returns True on success, False on failure.
        """
        if user and user.check_password(password):
            # Access the ONE shared instance — not a new object
            session = SessionManager.get_instance()
            session.login(user)
            return True
        return False

    @staticmethod
    def sign_out() -> None:
        """Invalidate the current session via the Singleton."""
        SessionManager.get_instance().logout()
