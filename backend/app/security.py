import ipaddress, secrets, socket, threading, time, logging
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from .config import settings

log = logging.getLogger("omrag.security")
MIN_PW = 8
_ph = PasswordHasher()
_revoked: set[str] = set()


def hash_password(p: str) -> str:
    if len(p) < MIN_PW:
        raise ValueError(f"Password must be at least {MIN_PW} characters long.")
    return _ph.hash(p)


def verify_password(h: str, p: str) -> bool:
    try:
        return _ph.verify(h, p)
    except (VerifyMismatchError, InvalidHashError):
        return False


def _secret() -> str:
    f = settings.DATA_DIR / "secret.key"
    if not f.exists():
        settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
        f.write_text(secrets.token_hex(32))
        try: f.chmod(0o600)
        except OSError: pass
    return f.read_text().strip()


def make_token(user_id: str, username: str, role: str) -> str:
    t = int(time.time())
    return jwt.encode({"sub": user_id, "usr": username, "role": role, "iat": t,
                       "exp": t + settings.SESSION_MINUTES * 60, "jti": secrets.token_hex(8)}, _secret(), algorithm="HS256")


def decode_token(token: str) -> dict:
    p = jwt.decode(token, _secret(), algorithms=["HS256"])
    if p.get("jti") in _revoked:
        raise jwt.InvalidTokenError("revoked")
    return p


def revoke(token: str) -> None:
    try:
        _revoked.add(jwt.decode(token, _secret(), algorithms=["HS256"], options={"verify_exp": False}).get("jti"))
    except jwt.PyJWTError:
        pass


class LoginLimiter:
    """5 failures -> 60 s lockout (in memory)."""
    def __init__(self, max_fail=5, lock_s=60):
        self.max_fail, self.lock_s, self.d, self.l = max_fail, lock_s, {}, threading.Lock()

    def locked_for(self, key: str) -> int:
        with self.l:
            c, until = self.d.get(key, (0, 0.0))
            return max(0, int(until - time.time())) if until > time.time() else 0

    def fail(self, key: str) -> None:
        with self.l:
            c, until = self.d.get(key, (0, 0.0))
            c += 1
            self.d[key] = (0, time.time() + self.lock_s) if c >= self.max_fail else (c, 0.0)

    def ok(self, key: str) -> None:
        with self.l:
            self.d.pop(key, None)


limiter = LoginLimiter()

# ---------------- runtime offline guard (FR-SEC-1)
_violations: list[str] = []
_installed = False
_LOCAL_NAMES = {None, "", "localhost", "127.0.0.1", "::1", "0.0.0.0", "::"}


def _host_allowed(host) -> bool:
    if host in _LOCAL_NAMES:
        return True
    try:
        ip = ipaddress.ip_address(str(host).split("%")[0])
    except ValueError:
        return False  # a real hostname => DNS lookup => refuse
    return ip.is_loopback or ip.is_unspecified or (settings.LAN_ACCESS and ip.is_private)


def violations() -> list[str]:
    return list(_violations)


def install_offline_guard() -> None:
    global _installed
    if _installed:
        return
    _installed = True
    orig_connect, orig_gai = socket.socket.connect, socket.getaddrinfo

    def guarded_connect(self, addr):
        if isinstance(addr, tuple) and not _host_allowed(addr[0]):
            msg = f"blocked outbound connection to {addr[0]}"
            _violations.append(msg); log.error(msg)
            raise ConnectionRefusedError("OMRAG is offline: " + msg)
        return orig_connect(self, addr)

    def guarded_gai(host, *a, **k):
        if not _host_allowed(host):
            msg = f"blocked DNS lookup for {host}"
            _violations.append(msg); log.error(msg)
            raise socket.gaierror("OMRAG is offline: " + msg)
        return orig_gai(host, *a, **k)

    socket.socket.connect = guarded_connect  # type: ignore[assignment]
    socket.getaddrinfo = guarded_gai  # type: ignore[assignment]
