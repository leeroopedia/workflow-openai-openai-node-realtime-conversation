"""
Realtime WebSocket client for OpenAI Realtime API.

Establishes and manages a WebSocket connection to the OpenAI Realtime API,
providing an event-driven interface for sending and receiving messages.
"""

import json
import logging
import threading
from typing import Any, Callable, Optional
from urllib.parse import urlencode

import websocket

logger = logging.getLogger(__name__)


class RealtimeClient:
    """WebSocket client for the OpenAI Realtime API.

    Manages a persistent WebSocket connection to the OpenAI Realtime API,
    supporting bidirectional streaming of text and audio data.

    Args:
        api_key: OpenAI API key. If not provided, reads from OPENAI_API_KEY env var.
        model: Model identifier (e.g., 'gpt-4o-realtime-preview').
        base_url: Base URL for the API. Defaults to 'wss://api.openai.com/v1'.

    Example:
        >>> client = RealtimeClient(api_key="sk-...", model="gpt-4o-realtime-preview")
        >>> client.on("session.created", lambda event: print("Connected!"))
        >>> client.connect()
    """

    DEFAULT_BASE_URL = "wss://api.openai.com/v1"

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "gpt-4o-realtime-preview",
        base_url: Optional[str] = None,
    ) -> None:
        import os

        self.api_key = api_key or os.environ.get("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError(
                "API key is required. Provide it as an argument or set the "
                "OPENAI_API_KEY environment variable."
            )

        self.model = model
        self.base_url = (base_url or self.DEFAULT_BASE_URL).rstrip("/")
        self._ws: Optional[websocket.WebSocketApp] = None
        self._ws_thread: Optional[threading.Thread] = None
        self._event_handlers: dict[str, list[Callable[..., Any]]] = {}
        self._connected = threading.Event()

    @property
    def url(self) -> str:
        """Build the WebSocket URL with model query parameter."""
        params = urlencode({"model": self.model})
        return f"{self.base_url}/realtime?{params}"

    def on(self, event_type: str, handler: Callable[..., Any]) -> "RealtimeClient":
        """Register an event handler for a specific event type.

        Args:
            event_type: The event type to listen for (e.g., 'session.created',
                'response.text.delta', 'error').
            handler: Callback function that receives the event data dict.

        Returns:
            Self, for method chaining.
        """
        if event_type not in self._event_handlers:
            self._event_handlers[event_type] = []
        self._event_handlers[event_type].append(handler)
        return self

    def off(self, event_type: str, handler: Callable[..., Any]) -> "RealtimeClient":
        """Remove an event handler.

        Args:
            event_type: The event type.
            handler: The handler to remove.

        Returns:
            Self, for method chaining.
        """
        if event_type in self._event_handlers:
            self._event_handlers[event_type] = [
                h for h in self._event_handlers[event_type] if h != handler
            ]
        return self

    def _emit(self, event_type: str, event: dict[str, Any]) -> None:
        """Dispatch an event to all registered handlers."""
        # Emit to specific event type handlers
        for handler in self._event_handlers.get(event_type, []):
            try:
                handler(event)
            except Exception:
                logger.exception("Error in event handler for '%s'", event_type)

        # Emit to wildcard 'event' handlers (receive all events)
        if event_type != "event":
            for handler in self._event_handlers.get("event", []):
                try:
                    handler(event)
                except Exception:
                    logger.exception("Error in wildcard event handler")

    def connect(self, blocking: bool = True) -> None:
        """Establish the WebSocket connection.

        Args:
            blocking: If True, blocks until the connection is closed.
                If False, runs the connection in a background thread.
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "OpenAI-Beta": "realtime=v1",
        }

        def on_open(ws: Any) -> None:
            logger.info("WebSocket connection established to %s", self.url)
            self._connected.set()
            self._emit("connection.open", {"type": "connection.open"})

        def on_message(ws: Any, message: str) -> None:
            try:
                event = json.loads(message)
            except json.JSONDecodeError:
                logger.error("Failed to parse server event: %s", message[:200])
                return

            event_type = event.get("type", "unknown")
            logger.debug("Received event: %s", event_type)

            if event_type == "error":
                self._emit("error", event)
            else:
                self._emit(event_type, event)

        def on_error(ws: Any, error: Exception) -> None:
            logger.error("WebSocket error: %s", error)
            self._emit("error", {
                "type": "error",
                "error": {"message": str(error), "type": "websocket_error"},
            })

        def on_close(ws: Any, close_status_code: Any, close_msg: Any) -> None:
            logger.info(
                "WebSocket connection closed (code=%s, reason=%s)",
                close_status_code,
                close_msg,
            )
            self._connected.clear()
            self._emit("connection.close", {
                "type": "connection.close",
                "code": close_status_code,
                "reason": close_msg,
            })

        self._ws = websocket.WebSocketApp(
            self.url,
            header=headers,
            on_open=on_open,
            on_message=on_message,
            on_error=on_error,
            on_close=on_close,
        )

        if blocking:
            self._ws.run_forever()
        else:
            self._ws_thread = threading.Thread(
                target=self._ws.run_forever, daemon=True
            )
            self._ws_thread.start()
            self._connected.wait(timeout=10)

    def send(self, event: dict[str, Any]) -> None:
        """Send an event to the Realtime API.

        Args:
            event: A dict representing a RealtimeClientEvent. Must include a 'type' field.

        Raises:
            RuntimeError: If the WebSocket is not connected.
        """
        if not self._ws or not self._connected.is_set():
            raise RuntimeError("WebSocket is not connected. Call connect() first.")

        event_type = event.get("type", "unknown")
        logger.debug("Sending event: %s", event_type)

        try:
            self._ws.send(json.dumps(event))
        except Exception:
            logger.exception("Failed to send event: %s", event_type)
            raise

    def close(self, code: int = 1000, reason: str = "OK") -> None:
        """Close the WebSocket connection.

        Args:
            code: WebSocket close code. Default is 1000 (normal closure).
            reason: Close reason string.
        """
        if self._ws:
            logger.info("Closing WebSocket connection (code=%d, reason=%s)", code, reason)
            self._ws.close()
            self._connected.clear()

    def wait_for_connection(self, timeout: float = 10.0) -> bool:
        """Wait for the WebSocket connection to be established.

        Args:
            timeout: Maximum time to wait in seconds.

        Returns:
            True if connected within the timeout, False otherwise.
        """
        return self._connected.wait(timeout=timeout)

    @property
    def is_connected(self) -> bool:
        """Whether the WebSocket connection is currently active."""
        return self._connected.is_set()
