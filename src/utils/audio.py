"""
Audio utility functions.

Helpers for loading and saving audio files in formats compatible
with the OpenAI Realtime API (PCM16, G.711).
"""

import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def load_audio_file(path: str | Path) -> bytes:
    """Load raw audio bytes from a file.

    Args:
        path: Path to the audio file (PCM16 raw audio or WAV).

    Returns:
        Raw audio bytes.

    Raises:
        FileNotFoundError: If the file does not exist.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Audio file not found: {path}")

    logger.info("Loading audio file: %s (%d bytes)", path, path.stat().st_size)
    return path.read_bytes()


def save_audio_file(data: bytes, path: str | Path) -> Path:
    """Save raw audio bytes to a file.

    Args:
        data: Raw audio bytes to save.
        path: Output file path.

    Returns:
        The Path object for the saved file.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    logger.info("Saved audio file: %s (%d bytes)", path, len(data))
    return path
