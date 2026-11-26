import os
from datetime import datetime, timedelta, timezone
from fastapi import Cookie, Depends, HTTPException, Response, status
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session
from database import get_db
from models import User


class AuthService:
    def __init__(self):
        self.secret_key = os.getenv("JWT_SECRET_KEY", "change-this-secret-in-production")
        self.algorithm = "HS256"
        self.access_token_minutes = int(os.getenv("ACCESS_TOKEN_MINUTES", "120"))
        self.cookie_name = "helpdesk_access_token"
        self.cookie_secure = os.getenv("COOKIE_SECURE", "false").lower() == "true"
        self.password_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

    def verify_password(self, plain_password: str, password_hash: str) -> bool:
        return self.password_context.verify(plain_password, password_hash)

    def create_access_token(self, user: User) -> str:
        expires = datetime.now(timezone.utc) + timedelta(minutes=self.access_token_minutes)
        payload = {"sub": str(user.id), "email": user.email, "role": user.role, "exp": expires}
        return jwt.encode(payload, self.secret_key, algorithm=self.algorithm)

    def set_cookie(self, response: Response, token: str) -> None:
        response.set_cookie(key=self.cookie_name, value=token, httponly=True,
            secure=self.cookie_secure, samesite="lax",
            max_age=self.access_token_minutes * 60, path="/")

    def clear_cookie(self, response: Response) -> None:
        response.delete_cookie(key=self.cookie_name, path="/", httponly=True,
            secure=self.cookie_secure, samesite="lax")

    def decode_user(self, token: str, db: Session) -> User:
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            subject = payload.get("sub")
            if not isinstance(subject, str) or not subject.isdigit():
                raise ValueError("Invalid subject")
        except (JWTError, TypeError, ValueError):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session")
        user = db.query(User).filter(User.id == int(subject), User.active.is_(True)).first()
        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
        return user

    @staticmethod
    def serialize_user(user: User) -> dict:
        return {"id": user.id, "name": user.name, "email": user.email, "role": user.role}


_auth = AuthService()
verify_password = _auth.verify_password
create_access_token = _auth.create_access_token
set_auth_cookie = _auth.set_cookie
clear_auth_cookie = _auth.clear_cookie
user_response = AuthService.serialize_user

def get_current_user(access_token: str | None = Cookie(default=None, alias="helpdesk_access_token"), db: Session = Depends(get_db)) -> User:
    if not access_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    return _auth.decode_user(access_token, db)
