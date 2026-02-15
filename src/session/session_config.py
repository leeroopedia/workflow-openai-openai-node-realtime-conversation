"""
Session configuration for OpenAI Realtime API.

Manages session-level settings such as modalities, voice, instructions,
and turn detection that control the model's behavior throughout a conversation.
"""

import logging
from dataclasses import dataclass, field
from typing import Any, Optional

logger = logging.getLogger(__name__)


@dataclass
class SessionConfig:
    """Configuration for a Realtime API session.

    Args:
        modalities: Output modalities. Options: ["text"], ["text", "audio"], ["audio"].
        instructions: System-level instructions for the model.
        voice: Voice for audio output (e.g., 'alloy', 'echo', 'shimmer', 'ash',
            'coral', 'sage', 'ballad', 'verse').
        input_audio_format: Format of input audio ('pcm16', 'g711_ulaw', 'g711_alaw').
        output_audio_format: Format of output audio ('pcm16', 'g711_ulaw', 'g711_alaw').
        turn_detection: Turn detection settings. Set to None to disable.
        tools: List of tool definitions for function calling.
        temperature: Sampling temperature (0.6 - 1.2).
        max_response_output_tokens: Maximum tokens in a response. Use "inf" for unlimited.

    Example:
        >>> config = SessionConfig(
        ...     modalities=["text"],
        ...     instructions="You are a helpful assistant.",
        ...     voice="alloy",
        ... )
        >>> event = config.to_event()
    """

    modalities: list[str] = field(default_factory=lambda: ["text"])
    instructions: Optional[str] = None
    voice: str = "alloy"
    input_audio_format: str = "pcm16"
    output_audio_format: str = "pcm16"
    turn_detection: Optional[dict[str, Any]] = None
    tools: list[dict[str, Any]] = field(default_factory=list)
    temperature: float = 0.8
    max_response_output_tokens: Optional[int | str] = None

    def to_dict(self) -> dict[str, Any]:
        """Convert to a session configuration dict suitable for the API.

        Returns:
            Dict with non-None fields for the session.update event payload.
        """
        config: dict[str, Any] = {
            "modalities": self.modalities,
            "voice": self.voice,
            "input_audio_format": self.input_audio_format,
            "output_audio_format": self.output_audio_format,
            "temperature": self.temperature,
        }

        if self.instructions is not None:
            config["instructions"] = self.instructions

        if self.turn_detection is not None:
            config["turn_detection"] = self.turn_detection

        if self.tools:
            config["tools"] = self.tools

        if self.max_response_output_tokens is not None:
            config["max_response_output_tokens"] = self.max_response_output_tokens

        return config

    def to_event(self) -> dict[str, Any]:
        """Build a session.update event from this configuration.

        Returns:
            A complete session.update event dict ready to send via WebSocket.
        """
        return {
            "type": "session.update",
            "session": self.to_dict(),
        }


def configure_session(
    client: Any,
    config: SessionConfig,
) -> None:
    """Send a session.update event to configure the Realtime API session.

    Args:
        client: A connected RealtimeClient instance.
        config: Session configuration to apply.
    """
    event = config.to_event()
    logger.info(
        "Configuring session: modalities=%s, voice=%s",
        config.modalities,
        config.voice,
    )
    client.send(event)
