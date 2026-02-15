#!/usr/bin/env python3
"""
Run a text-based realtime conversation with OpenAI.

This script demonstrates the full Realtime API workflow:
1. Establish a WebSocket connection
2. Configure the session
3. Send text messages and trigger responses
4. Stream response text deltas in real time
5. Clean up the connection

Usage:
    python scripts/run_text_conversation.py
    python scripts/run_text_conversation.py --model gpt-4o-realtime-preview
    python scripts/run_text_conversation.py --config config/default.yaml
    python scripts/run_text_conversation.py --help

Environment:
    OPENAI_API_KEY: Required. Your OpenAI API key.
"""

import argparse
import logging
import sys
import threading
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.connection import RealtimeClient
from src.session import SessionConfig, configure_session
from src.conversation import send_text_message, trigger_response
from src.streaming import ResponseHandler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


def load_config_from_yaml(path: str) -> dict:
    """Load configuration from a YAML file."""
    import yaml

    with open(path) as f:
        return yaml.safe_load(f)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--model",
        default="gpt-4o-realtime-preview",
        help="Model to use (default: gpt-4o-realtime-preview)",
    )
    parser.add_argument(
        "--config",
        default=None,
        help="Path to YAML configuration file",
    )
    parser.add_argument(
        "--message",
        default=None,
        help="Single message to send (non-interactive mode)",
    )
    parser.add_argument(
        "--voice",
        default="alloy",
        help="Voice for audio output (default: alloy)",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable debug logging",
    )
    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Load configuration
    if args.config:
        raw_config = load_config_from_yaml(args.config)
        model = raw_config.get("model", args.model)
        session_raw = raw_config.get("session", {})
        session_config = SessionConfig(
            modalities=session_raw.get("modalities", ["text"]),
            instructions=session_raw.get("instructions"),
            voice=session_raw.get("voice", args.voice),
            temperature=session_raw.get("temperature", 0.8),
        )
    else:
        model = args.model
        session_config = SessionConfig(
            modalities=["text"],
            instructions="You are a helpful, concise assistant.",
            voice=args.voice,
        )

    # Create client
    logger.info("Connecting to OpenAI Realtime API (model=%s)...", model)
    client = RealtimeClient(model=model)

    # Track conversation state
    response_complete = threading.Event()

    # Set up response handler
    def on_text_delta(delta: str, full_text: str) -> None:
        print(delta, end="", flush=True)

    def on_response_done(response) -> None:
        print()  # newline after response
        response_complete.set()

    def on_error(error: dict) -> None:
        error_info = error.get("error", {})
        logger.error("API error: %s", error_info.get("message", str(error)))
        response_complete.set()

    # Register connection open handler
    def on_connection_open(event: dict) -> None:
        logger.info("Connected! Configuring session...")
        configure_session(client, session_config)

    # Register session created handler
    def on_session_created(event: dict) -> None:
        logger.info("Session configured successfully.")

        if args.message:
            # Non-interactive: send single message
            send_text_message(client, args.message)
            trigger_response(client)
        else:
            # Interactive mode: prompt for first message
            print("\nRealtime Conversation (type 'quit' to exit)")
            print("-" * 45)
            start_interactive_loop(client, response_complete)

    client.on("connection.open", on_connection_open)
    client.on("session.created", on_session_created)

    handler = ResponseHandler(
        client,
        on_text_delta=on_text_delta,
        on_response_done=on_response_done,
        on_error=on_error,
    )

    if args.message:
        # Non-interactive mode
        client.on("response.done", lambda e: client.close())
        client.connect(blocking=True)
    else:
        # Interactive mode
        client.connect(blocking=False)
        client.wait_for_connection(timeout=10)

        # Wait for session to be set up, then the interactive loop handles it
        try:
            while client.is_connected:
                response_complete.wait(timeout=1)
        except KeyboardInterrupt:
            print("\nDisconnecting...")
            client.close()


def start_interactive_loop(client: RealtimeClient, response_complete: threading.Event) -> None:
    """Run an interactive input loop in a separate thread."""
    def input_loop() -> None:
        import time
        time.sleep(0.5)  # Let session.created log print first

        while client.is_connected:
            try:
                user_input = input("\nYou: ")
            except (EOFError, KeyboardInterrupt):
                print("\nDisconnecting...")
                client.close()
                break

            if user_input.strip().lower() in ("quit", "exit", "q"):
                print("Goodbye!")
                client.close()
                break

            if not user_input.strip():
                continue

            response_complete.clear()
            print("Assistant: ", end="", flush=True)
            send_text_message(client, user_input)
            trigger_response(client)

            # Wait for response to complete
            response_complete.wait(timeout=30)

    thread = threading.Thread(target=input_loop, daemon=True)
    thread.start()


if __name__ == "__main__":
    main()
