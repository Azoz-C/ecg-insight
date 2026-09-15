from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import settings


class RequestSizeLimit:
    """Bound request bytes before multipart parsing, including chunked uploads."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http" or scope["method"] not in ("POST", "PATCH"):
            await self.app(scope, receive, send)
            return
        upload = scope["path"] == "/api/ecg/upload"
        limit = settings.max_upload_mb * 1024 * 1024 + 65536 if upload else 65536
        headers = dict(scope.get("headers", []))
        try:
            declared = int(headers.get(b"content-length", b"0"))
        except ValueError:
            declared = limit + 1
        messages: list[Message] = []
        total = 0
        if declared <= limit:
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                total += len(message.get("body", b""))
                if total > limit:
                    break
                messages.append(message)
                if not message.get("more_body", False):
                    break
        if declared > limit or total > limit:
            response = JSONResponse(
                {"detail": "Request exceeds the supported upload or message size."}, status_code=413
            )
            await response(scope, receive, send)
            return
        index = 0

        async def replay() -> Message:
            nonlocal index
            if index < len(messages):
                message = messages[index]
                index += 1
                return message
            return await receive()

        await self.app(scope, replay, send)
