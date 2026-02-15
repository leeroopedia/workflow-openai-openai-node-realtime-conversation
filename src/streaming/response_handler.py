"""
Response streaming handler for OpenAI Realtime API.

Provides a structured way to handle streaming response events,
accumulating text and audio deltas into complete responses.
"""

import base64
import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)


@dataclass
class AccumulatedResponse:
    """Accumulated data from a streaming response.

    Attributes:
        text: Full accumulated text content.
        audio_chunks: List of raw audio byte chunks.
        transcript: Accumulated audio transcript.
        response_id: The response ID from the API.
        done: Whether the response is complete.
    """

    text: str = ""
    audio_chunks: list[bytes] = field(default_factory=list)
    transcript: str = ""
    response_id: Optional[str] = None
    done: bool = False

    @property
    def audio_data(self) -> bytes:
        """Concatenate all audio chunks into a single bytes object."""
        return b"".join(self.audio_chunks)


class ResponseHandler:
    """Manages streaming response events from the Realtime API.

    Registers event handlers on a RealtimeClient to accumulate
    text and audio deltas, providing callbacks for real-time processing.

    Args:
        client: A connected RealtimeClient instance.
        on_text_delta: Callback for each text delta. Receives (delta_text, accumulated_text).
        on_audio_delta: Callback for each audio delta. Receives (audio_bytes,).
        on_transcript_delta: Callback for transcript deltas. Receives (delta_text, accumulated_transcript).
        on_response_done: Callback when a response completes. Receives (AccumulatedResponse,).
        on_error: Callback for error events. Receives (error_dict,).

    Example:
        >>> handler = ResponseHandler(
        ...     client,
        ...     on_text_delta=lambda delta, full: print(delta, end="", flush=True),
        ...     on_response_done=lambda resp: print("\\nDone!"),
        ... )
    """

    def __init__(
        self,
        client: Any,
        on_text_delta: Optional[Callable[[str, str], None]] = None,
        on_audio_delta: Optional[Callable[[bytes], None]] = None,
        on_transcript_delta: Optional[Callable[[str, str], None]] = None,
        on_response_done: Optional[Callable[["AccumulatedResponse"], None]] = None,
        on_error: Optional[Callable[[dict[str, Any]], None]] = None,
    ) -> None:
        self._client = client
        self._on_text_delta = on_text_delta
        self._on_audio_delta = on_audio_delta
        self._on_transcript_delta = on_transcript_delta
        self._on_response_done = on_response_done
        self._on_error = on_error
        self._current_response = AccumulatedResponse()

        self._register_handlers()

    def _register_handlers(self) -> None:
        """Register event handlers on the client."""
        self._client.on("response.text.delta", self._handle_text_delta)
        self._client.on("response.output_text.delta", self._handle_text_delta)
        self._client.on("response.audio.delta", self._handle_audio_delta)
        self._client.on(
            "response.audio_transcript.delta", self._handle_transcript_delta
        )
        self._client.on("response.done", self._handle_response_done)
        self._client.on("response.created", self._handle_response_created)

        if self._on_error:
            self._client.on("error", self._on_error)

    def _handle_response_created(self, event: dict[str, Any]) -> None:
        """Reset accumulator for a new response."""
        response_id = event.get("response", {}).get("id")
        self._current_response = AccumulatedResponse(response_id=response_id)
        logger.debug("New response started: %s", response_id)

    def _handle_text_delta(self, event: dict[str, Any]) -> None:
        """Process a text delta event."""
        delta = event.get("delta", "")
        self._current_response.text += delta

        if self._on_text_delta:
            self._on_text_delta(delta, self._current_response.text)

    def _handle_audio_delta(self, event: dict[str, Any]) -> None:
        """Process an audio delta event."""
        audio_b64 = event.get("delta", "")
        if audio_b64:
            audio_bytes = base64.b64decode(audio_b64)
            self._current_response.audio_chunks.append(audio_bytes)

            if self._on_audio_delta:
                self._on_audio_delta(audio_bytes)

    def _handle_transcript_delta(self, event: dict[str, Any]) -> None:
        """Process an audio transcript delta event."""
        delta = event.get("delta", "")
        self._current_response.transcript += delta

        if self._on_transcript_delta:
            self._on_transcript_delta(delta, self._current_response.transcript)

    def _handle_response_done(self, event: dict[str, Any]) -> None:
        """Handle response completion."""
        self._current_response.done = True
        logger.info(
            "Response complete: %s (text_length=%d, audio_chunks=%d)",
            self._current_response.response_id,
            len(self._current_response.text),
            len(self._current_response.audio_chunks),
        )

        if self._on_response_done:
            self._on_response_done(self._current_response)

    @property
    def current_response(self) -> AccumulatedResponse:
        """Access the current accumulated response data."""
        return self._current_response
