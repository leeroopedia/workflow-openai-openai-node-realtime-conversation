#!/usr/bin/env python3
"""
Basic text chat example using the OpenAI Realtime API.

This minimal example shows the core workflow:
1. Connect to the Realtime API
2. Configure the session for text output
3. Send a message and receive a streamed response
4. Close the connection

Usage:
    export OPENAI_API_KEY="sk-..."
    python examples/basic_text_chat.py
"""

import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.connection import RealtimeClient
from src.session import SessionConfig, configure_session
from src.conversation import send_text_message, trigger_response
from src.streaming import ResponseHandler


def main() -> None:
    # Step 1: Create client and connect
    client = RealtimeClient(model="gpt-4o-realtime-preview")
    done = threading.Event()

    # Step 2: Configure session on connection
    def on_open(event):
        configure_session(client, SessionConfig(
            modalities=["text"],
            instructions="You are a helpful assistant. Be concise.",
        ))

    # Step 3: Send message after session is ready
    def on_session_created(event):
        print("Session ready! Sending message...\n")
        send_text_message(client, "What is the OpenAI Realtime API?")
        trigger_response(client)

    # Step 4: Handle streaming response
    def on_text_delta(delta, full_text):
        print(delta, end="", flush=True)

    def on_done(response):
        print("\n\n--- Response complete ---")
        client.close()
        done.set()

    def on_error(error):
        print(f"\nError: {error.get('error', {}).get('message', 'Unknown')}")
        client.close()
        done.set()

    # Register handlers
    client.on("connection.open", on_open)
    client.on("session.created", on_session_created)

    ResponseHandler(
        client,
        on_text_delta=on_text_delta,
        on_response_done=on_done,
        on_error=on_error,
    )

    # Connect (blocks until closed)
    client.connect(blocking=True)


if __name__ == "__main__":
    main()
