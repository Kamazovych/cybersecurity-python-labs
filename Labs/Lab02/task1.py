import hashlib
import hmac
import os
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

# Константи для безпеки
ITERATIONS = 100_000
SESSION_TIMEOUT_SEC = 900


class User:
    def __init__(
        self, username: str, email: str, role: str = "user", active: bool = True
    ):
        self.username = username
        self.role = role
        self.active = active
        self._email = None
        self.email = email  # Викликає setter для валідації
        self.__password_hash = b""
        self.__password_salt = b""

    @property
    def email(self):
        return self._email

    @email.setter
    def email(self, value: str):
        # Перевірка формату email через регулярний вираз
        pattern = r"^[A-Za-z][A-Za-z0-9_\-]{2,63}@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"
        if not re.match(pattern, value):
            raise ValueError(f"Невірний формат email: {value}")
        self._email = value

    def set_password(self, password: str):
        self.__password_salt = os.urandom(16)
        self.__password_hash = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), self.__password_salt, ITERATIONS
        )

    def check_password(self, password: str) -> bool:
        if not self.__password_hash or not self.__password_salt:
            return False
        check_hash = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), self.__password_salt, ITERATIONS
        )
        return hmac.compare_digest(self.__password_hash, check_hash)

    def deactivate(self):
        self.active = False

    def __str__(self):
        status = "Active" if self.active else "Inactive"
        return (
            f"User(username='{self.username}', role='{self.role}', status='{status}')"
        )


class Admin(User):
    def __init__(
        self,
        username: str,
        email: str,
        active: bool = True,
        permissions: list = None,  # noqa: RUF013
    ):
        super().__init__(username, email, role="admin", active=active)
        self.permissions = set(permissions) if permissions else set()

    def grant_permission(self, permission: str):
        self.permissions.add(permission)

    def revoke_permission(self, permission: str):
        self.permissions.discard(permission)

    def has_permission(self, permission: str) -> bool:
        return permission in self.permissions

    def __str__(self):
        base_str = super().__str__()
        return f"{base_str}, Permissions: {list(self.permissions)}"


class Session:
    def __init__(self, ip: str):
        self.ip = ip
        self.login_time = datetime.now(timezone.utc)
        self.last_activity = self.login_time

    def touch(self):
        self.last_activity = datetime.now(timezone.utc)

    def is_active(self, timeout_sec: int) -> bool:
        if timeout_sec <= 0:
            raise ValueError("Таймаут має бути більше нуля")
        return (datetime.now(timezone.utc) - self.last_activity) <= timedelta(
            seconds=timeout_sec
        )


@dataclass
class LogEntry:
    timestamp: datetime
    username: str
    action: str


class AuditLog:
    def __init__(self):
        self.records = []

    def add_log(self, username: str, action: str):
        entry = LogEntry(
            timestamp=datetime.now(timezone.utc), username=username, action=action
        )
        self.records.append(entry)

    def show_all(self):
        for record in self.records:
            print(
                f"[{record.timestamp.isoformat()}] {record.username}: {record.action}"
            )


class UserAccount:
    def __init__(self, user: User, audit_log: AuditLog = None):
        self.user = user
        self.audit_log = audit_log or AuditLog()
        self.session = None

    def login(self, username: str, password: str, ip: str) -> bool:
        if self.user.username != username or not self.user.active:
            self.audit_log.add_log(username, "login_failure")
            return False

        if self.user.check_password(password):
            self.session = Session(ip)
            self.session.touch()
            self.audit_log.add_log(username, "login_success")
            return True

        self.audit_log.add_log(username, "login_failure")
        return False

    def is_authenticated(self) -> bool:
        if self.session and self.session.is_active(SESSION_TIMEOUT_SEC):  # noqa: SIM103
            return True
        return False

    def logout(self):
        if self.session:
            self.audit_log.add_log(self.user.username, "logout")
            self.session = None

    def __getitem__(self, key: str):
        if key in ["user", "session", "audit_log"]:
            return getattr(self, key)
        raise KeyError(f"Доступ до ключа '{key}' заборонено або він не існує")

    def __setitem__(self, key: str, value):
        if key == "user" and isinstance(value, User):
            self.user = value
        elif key == "session" and (isinstance(value, Session) or value is None):
            self.session = value
        elif key == "audit_log" and isinstance(value, AuditLog):
            self.audit_log = value
        else:
            raise TypeError(f"Невірний тип даних для '{key}'")
