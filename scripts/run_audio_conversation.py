#!/usr/bin/env python3
"""
Run an audio-based realtime conversation with OpenAI.

Demonstrates sending audio input and receiving audio output through
the Realtime API. Audio is read from and written to files.

Usage:
    python scripts/run_audio_conversation.py --input audio/input.pcm
    python scripts/run_audio_conversation.py --input audio/input.pcm --output audio/output.pcm
    python scripts/run_audio_conversation.py --help

Environment:
    OPENAI_API_KEY: Required. Your OpenAI API key.

Note:
    Audio files should be in PCM16 format (16-bit, 24kHz, mono) by default.
    Adjust --audio-format if using a different format.
"""

import argparse
import logging
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.connection import RealtimeClient
from src.session import SessionConfig, configure_session
from src.conversation import send_audio_buffer, commit_audio_buffer, trigger_response
from src.streaming import ResponseHandler
from src.utils import load_audio_file, save_audio_file

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

CHUNK_SIZE = 4096  # bytes per audio chunk sent over WebSocket


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--input",
        required=True,
        help="Path to input audio file (PCM16 raw audio)",
    )
    parser.add_argument(
        "--output",
        default="output_audio.pcm",
        help="Path to save output audio (default: output_audio.pcm)",
    )
    parser.add_argument(
        "--model",
        default="gpt-4o-realtime-preview",
        help="Model to use (default: gpt-4o-realtime-preview)",
    )
    parser.add_argument(
        "--voice",
        default="alloy",
        help="Voice for audio output (default: alloy)",
    )
    parser.add_argument(
        "--audio-format",
        default="pcm16",
        choices=["pcm16", "g711_ulaw", "g711_alaw"],
        help="Audio format (default: pcm16)",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable debug logging",
    )
    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Load input audio
    audio_data = load_audio_file(args.input)
    logger.info("Loaded input audio: %d bytes", len(audio_data))

    # Configure session for audio
    session_config = SessionConfig(
        modalities=["text", "audio"],
        instructions="You are a helpful assistant. Respond naturally to the audio input.",
        voice=args.voice,
        input_audio_format=args.audio_format,
        output_audio_format=args.audio_format,
    )

    client = RealtimeClient(model=args.model)
    response_complete = threading.Event()

    def on_text_delta(delta: str, full: str) -> None:
        print(delta, end="", flush=True)

    def on_response_done(response) -> None:
        print()
        if response.audio_chunks:
            save_audio_file(response.audio_data, args.output)
            logger.info("Audio response saved to %s", args.output)
        response_complete.set()
        client.close()

    def on_error(error: dict) -> None:
        error_info = error.get("error", {})
        logger.error("API error: %s", error_info.get("message", str(error)))
        response_complete.set()
        client.close()

    def on_connection_open(event: dict) -> None:
        logger.info("Connected! Configuring audio session...")
        configure_session(client, session_config)

    def on_session_created(event: dict) -> None:
        logger.info("Session configured. Sending audio...")

        # Send audio in chunks
        for offset in range(0, len(audio_data), CHUNK_SIZE):
            chunk = audio_data[offset : offset + CHUNK_SIZE]
            send_audio_buffer(client, chunk)

        commit_audio_buffer(client)
        logger.info("Audio sent. Triggering response...")
        trigger_response(client)

    client.on("connection.open", on_connection_open)
    client.on("session.created", on_session_created)

    ResponseHandler(
        client,
        on_text_delta=on_text_delta,
        on_response_done=on_response_done,
        on_error=on_error,
    )

    print("Transcript: ", end="", flush=True)
    client.connect(blocking=True)


if __name__ == "__main__":
    main()
