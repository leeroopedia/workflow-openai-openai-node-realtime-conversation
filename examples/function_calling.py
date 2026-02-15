#!/usr/bin/env python3
"""
Function calling example with the OpenAI Realtime API.

Demonstrates how to define tools and handle function calls
within a realtime conversation session.

Usage:
    export OPENAI_API_KEY="sk-..."
    python examples/function_calling.py
"""

import json
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.connection import RealtimeClient
from src.session import SessionConfig, configure_session
from src.conversation import send_text_message, trigger_response
from src.streaming import ResponseHandler


# Define tool implementations
def get_weather(location: str, unit: str = "celsius") -> dict:
    """Simulated weather lookup."""
    # In production, this would call a real weather API
    return {
        "location": location,
        "temperature": 22 if unit == "celsius" else 72,
        "unit": unit,
        "condition": "sunny",
    }


# Tool definition for the Realtime API
WEATHER_TOOL = {
    "type": "function",
    "name": "get_weather",
    "description": "Get the current weather for a location.",
    "parameters": {
        "type": "object",
        "properties": {
            "location": {
                "type": "string",
                "description": "City name, e.g., 'San Francisco'",
            },
            "unit": {
                "type": "string",
                "enum": ["celsius", "fahrenheit"],
                "description": "Temperature unit",
            },
        },
        "required": ["location"],
    },
}

TOOL_DISPATCH = {
    "get_weather": get_weather,
}


def main() -> None:
    client = RealtimeClient(model="gpt-4o-realtime-preview")
    done = threading.Event()

    session_config = SessionConfig(
        modalities=["text"],
        instructions="You are a helpful weather assistant. Use the get_weather tool when asked about weather.",
        tools=[WEATHER_TOOL],
    )

    def on_open(event):
        configure_session(client, session_config)

    def on_session_created(event):
        print("Session ready with function calling!\n")
        send_text_message(client, "What's the weather like in Tokyo?")
        trigger_response(client)

    def on_function_call(event):
        """Handle function call arguments completion."""
        call_id = event.get("call_id", "")
        name = event.get("name", "")
        arguments_str = event.get("arguments", "{}")

        print(f"\n[Tool call: {name}({arguments_str})]")

        # Execute the function
        func = TOOL_DISPATCH.get(name)
        if func:
            args = json.loads(arguments_str)
            result = func(**args)
            result_str = json.dumps(result)
            print(f"[Tool result: {result_str}]\n")

            # Send function call result back
            client.send({
                "type": "conversation.item.create",
                "item": {
                    "type": "function_call_output",
                    "call_id": call_id,
                    "output": result_str,
                },
            })
            # Trigger a new response after providing the tool result
            trigger_response(client)
        else:
            print(f"[Unknown tool: {name}]")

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

    client.on("connection.open", on_open)
    client.on("session.created", on_session_created)
    client.on("response.function_call_arguments.done", on_function_call)

    ResponseHandler(
        client,
        on_text_delta=on_text_delta,
        on_response_done=on_done,
        on_error=on_error,
    )

    client.connect(blocking=True)


if __name__ == "__main__":
    main()
