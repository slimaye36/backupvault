from datetime import datetime, timedelta, timezone
from app.auth.security import create_access_token
from app.config.settings import settings

def test_access_token_contains_version_and_expiry():
    token = create_access_token("123", 7)
    from jose import jwt
    payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    assert payload["sub"] == "123"
    assert payload["ver"] == 7
    assert payload["exp"] > int(datetime.now(timezone.utc).timestamp())
    assert payload["jti"]
