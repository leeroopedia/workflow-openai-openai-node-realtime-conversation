#!/usr/bin/env python3
"""
Multi-turn conversation example using the OpenAI Realtime API.

Shows how to maintain a conversation with multiple back-and-forth
exchanges over a single WebSocket connection.

Usage:
    export OPENAI_API_KEY="sk-..."
    python examples/multi_turn_conversation.py
"""

import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.connection import RealtimeClient
from src.session import SessionConfig, configure_session
from src.conversation import send_text_message, trigger_response
from src.streaming import ResponseHandler


MESSAGES = [
    "What is Python?",
    "What are its main strengths?",
    "Give me a one-line code example.",
]


def main() -> None:
    client = RealtimeClient(model="gpt-4o-realtime-preview")
    response_complete = threading.Event()
    message_index = 0

    def on_open(event):
        configure_session(client, SessionConfig(
            modalities=["text"],
            instructions="You are a helpful assistant. Keep responses brief (2-3 sentences).",
        ))

    def send_next_message():
        nonlocal message_index
        if message_index < len(MESSAGES):
            msg = MESSAGES[message_index]
            print(f"\n>>> You: {msg}")
            print("<<< Assistant: ", end="", flush=True)
            send_text_message(client, msg)
            trigger_response(client)
            message_index += 1
        else:
            print("\n--- Conversation complete ---")
            client.close()

    def on_session_created(event):
        print("Session ready! Starting multi-turn conversation...\n")
        send_next_message()

    def on_text_delta(delta, full_text):
        print(delta, end="", flush=True)

    def on_done(response):
        print()
        response_complete.set()
        time.sleep(0.3)  # Brief pause between turns
        send_next_message()

    def on_error(error):
        print(f"\nError: {error.get('error', {}).get('message', 'Unknown')}")
        client.close()

    client.on("connection.open", on_open)
    client.on("session.created", on_session_created)

    ResponseHandler(
        client,
        on_text_delta=on_text_delta,
        on_response_done=on_done,
        on_error=on_error,
    )

    client.connect(blocking=True)


if __name__ == "__main__":
    main()
