
import json
import jwt

from app.mcp.context import current_user_id
from app.core.security import JWT_SECRET, JWT_ALGORITHM
from app.db.database import SessionLocal
from app.models import User


class MCPAuthMiddleware:

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        print(
            "MCP REQUEST:",
            scope.get("method"),
            scope.get("path"),
        )

        headers = dict(scope.get("headers", []))
        authorization = headers.get(b"authorization", b"").decode()

        if not authorization.startswith("Bearer "):
            await self.reject(send, "Missing bearer token")
            return

        token = authorization[7:].strip()

        try:
            payload = jwt.decode(
                token,
                JWT_SECRET,
                algorithms=[JWT_ALGORITHM],
            )
            user_id = int(payload["sub"])

        except (jwt.InvalidTokenError, ValueError, KeyError):
            await self.reject(send, "Invalid authentication token")
            return

        db = SessionLocal()

        try:
            user = db.get(User, user_id)

            if not user or not user.is_active:
                await self.reject(send, "User not found or inactive")
                return

        finally:
            db.close()

        context_token = current_user_id.set(user_id)

        try:
            await self.app(scope, receive, send)
        finally:
            current_user_id.reset(context_token)

    async def reject(self, send, message):
        print("MCP AUTH REJECTED:", message)

        body = json.dumps({"detail": message}).encode()

        await send({
            "type": "http.response.start",
            "status": 401,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
            ],
        })

        await send({
            "type": "http.response.body",
            "body": body,
        })
