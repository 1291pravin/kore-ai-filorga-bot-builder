"""JWT token generation for Kore.ai public APIs.

Kore.ai expects an HS256-signed JWT whose payload contains the Client ID
under the `appId` claim. Tokens are short-lived, so always generate a fresh
one per session rather than caching.
"""

import time
import jwt


def generate_jwt(client_id: str, client_secret: str, ttl_seconds: int = 3600) -> str:
    """Generate a JWT for Kore.ai API authorization.

    Args:
        client_id: Client ID from the Kore.ai JWT App.
        client_secret: Client Secret from the Kore.ai JWT App.
        ttl_seconds: Token lifetime; Kore.ai accepts up to 1 hour comfortably.

    Returns:
        Encoded JWT string to place in the Authorization: bearer <token> header.
    """
    now = int(time.time())
    payload = {
        "appId": client_id,
        "iat": now,
        "exp": now + ttl_seconds,
        "jti": f"kore-filorga-{now}",
    }
    return jwt.encode(payload, client_secret, algorithm="HS256")
