"""
Conversation interaction helpers for OpenAI Realtime API.

Provides functions to send messages, audio, and control events
during a Realtime API conversation.
"""

import base64
import logging
from typing import Any, Optional

logger = logging.getLogger(__name__)


def send_text_message(
    client: Any,
    text: str,
    role: str = "user",
) -> None:
    """Send a text message as a conversation item.

    Args:
        client: A connected RealtimeClient instance.
        text: The text content to send.
        role: Message role ('user' or 'system'). Defaults to 'user'.

    Example:
        >>> send_text_message(client, "Hello, how are you?")
    """
    event = {
        "type": "conversation.item.create",
        "item": {
            "type": "message",
            "role": role,
            "content": [{"type": "input_text", "text": text}],
        },
    }
    logger.info("Sending text message (role=%s, length=%d)", role, len(text))
    client.send(event)


def send_audio_buffer(
    client: Any,
    audio_data: bytes,
) -> None:
    """Append audio data to the input audio buffer.

    Args:
        client: A connected RealtimeClient instance.
        audio_data: Raw audio bytes to append (format must match session config).

    Example:
        >>> with open("audio.pcm", "rb") as f:
        ...     send_audio_buffer(client, f.read())
    """
    encoded = base64.b64encode(audio_data).decode("ascii")
    event = {
        "type": "input_audio_buffer.append",
        "audio": encoded,
    }
    logger.debug("Appending audio buffer (%d bytes)", len(audio_data))
    client.send(event)


def commit_audio_buffer(client: Any) -> None:
    """Commit the current input audio buffer.

    Signals that the audio input is complete and should be processed.

    Args:
        client: A connected RealtimeClient instance.
    """
    logger.info("Committing audio buffer")
    client.send({"type": "input_audio_buffer.commit"})


def trigger_response(
    client: Any,
    response_config: Optional[dict[str, Any]] = None,
) -> None:
    """Trigger the model to generate a response.

    Args:
        client: A connected RealtimeClient instance.
        response_config: Optional response configuration overrides.

    Example:
        >>> trigger_response(client)
        >>> trigger_response(client, {"modalities": ["text", "audio"]})
    """
    event: dict[str, Any] = {"type": "response.create"}
    if response_config:
        event["response"] = response_config
    logger.info("Triggering response generation")
    client.send(event)


def delete_conversation_item(client: Any, item_id: str) -> None:
    """Delete a conversation item by ID.

    Args:
        client: A connected RealtimeClient instance.
        item_id: The ID of the conversation item to delete.
    """
    event = {
        "type": "conversation.item.delete",
        "item_id": item_id,
    }
    logger.info("Deleting conversation item: %s", item_id)
    client.send(event)


def cancel_response(client: Any) -> None:
    """Cancel the currently streaming response.

    Args:
        client: A connected RealtimeClient instance.
    """
    logger.info("Cancelling current response")
    client.send({"type": "response.cancel"})
