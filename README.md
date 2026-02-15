# OpenAI Realtime Conversation

> Build low-latency, multi-modal conversational experiences using the OpenAI Realtime API over WebSocket connections.

## Overview

### What is this?

A Python workflow for conducting real-time conversations with OpenAI models through persistent WebSocket connections. Unlike traditional HTTP-based chat APIs that follow a request-response pattern, this uses the Realtime API to stream text and audio bidirectionally with minimal latency.

### Why use this?

The standard Chat Completions API introduces latency from HTTP round-trips on every message. For voice assistants, live customer service bots, or interactive tutoring applications, that latency breaks the conversational experience. The Realtime API maintains a persistent WebSocket connection, enabling sub-second response times and simultaneous text/audio streaming. This workflow provides a structured Python interface over that protocol.

### When to use this?

Use this workflow when you need:

- **Voice assistants** with natural, low-latency speech interaction
- **Interactive conversations** where HTTP request-response latency is unacceptable
- **Multi-modal applications** combining text and audio input/output
- **Function calling** within real-time sessions (e.g., live tool use during a voice call)

**Example use cases:**
- Voice-controlled AI assistant with real-time audio streaming
- Interactive language tutoring with spoken input and output
- Customer service bot with live voice conversation
- Real-time transcription and response system

---

## Quick Start

### Prerequisites

- Python 3.10+
- An OpenAI API key with access to the Realtime API
- No special hardware required for text-only mode; audio mode uses PCM16 files

### Installation

```bash
git clone https://github.com/leeroopedia/workflow-openai-openai-node-realtime-conversation.git
cd workflow-openai-openai-node-realtime-conversation
pip install -r requirements.txt
```

### Basic Usage

```bash
# Set your API key
export OPENAI_API_KEY="sk-..."

# Run an interactive text conversation
python scripts/run_text_conversation.py

# Send a single message
python scripts/run_text_conversation.py --message "Explain quantum computing in one sentence"

# Run with a custom config file
python scripts/run_text_conversation.py --config config/default.yaml
```

---

## Project Structure

```
workflow-openai-openai-node-realtime-conversation/
├── README.md
├── requirements.txt
├── .gitignore
├── config/
│   └── default.yaml              # Default session configuration
├── src/
│   ├── __init__.py
│   ├── connection/
│   │   ├── __init__.py
│   │   └── realtime_client.py    # WebSocket connection management
│   ├── session/
│   │   ├── __init__.py
│   │   └── session_config.py     # Session configuration (modalities, voice, tools)
│   ├── conversation/
│   │   ├── __init__.py
│   │   └── interaction.py        # Send messages, audio, trigger responses
│   ├── streaming/
│   │   ├── __init__.py
│   │   └── response_handler.py   # Accumulate streaming text/audio deltas
│   └── utils/
│       ├── __init__.py
│       └── audio.py              # Audio file I/O helpers
├── scripts/
│   ├── run_text_conversation.py  # Interactive text conversation entry point
│   └── run_audio_conversation.py # Audio input/output conversation entry point
└── examples/
    ├── basic_text_chat.py        # Minimal single-message example
    ├── function_calling.py       # Tool/function calling in realtime session
    └── multi_turn_conversation.py # Multi-turn conversation example
```

**Why this structure?**

The Realtime API workflow has five distinct phases: connection, session configuration, conversation interaction, response streaming, and cleanup. Each phase maps to a module under `src/`, making it clear where each concern lives. The `scripts/` directory provides ready-to-run entry points, while `examples/` shows focused patterns for specific features.

---

## Configuration

Session behavior is controlled via `config/default.yaml` or command-line arguments.

### Key Parameters

| Parameter | Description | Default |
|-----------|-------------|---------|
| `model` | Realtime-capable model ID | `gpt-4o-realtime-preview` |
| `session.modalities` | Output types: `["text"]`, `["audio"]`, or `["text", "audio"]` | `["text"]` |
| `session.voice` | Voice for audio output | `alloy` |
| `session.instructions` | System prompt for the model | `You are a helpful, concise assistant.` |
| `session.temperature` | Sampling temperature (0.6 - 1.2) | `0.8` |
| `session.input_audio_format` | Input audio format | `pcm16` |
| `session.output_audio_format` | Output audio format | `pcm16` |
| `session.tools` | Tool definitions for function calling | `[]` |

### Available Voices

`alloy`, `ash`, `coral`, `echo`, `fable`, `onyx`, `nova`, `shimmer`, `sage`, `ballad`, `verse`

---

## Detailed Usage

### Step-by-Step Workflow

The Realtime API conversation follows five steps:

**1. Connection Establishment**

Create a `RealtimeClient` and connect via WebSocket:

```python
from src.connection import RealtimeClient

client = RealtimeClient(
    api_key="sk-...",           # or set OPENAI_API_KEY env var
    model="gpt-4o-realtime-preview",
)
client.connect(blocking=False)  # or blocking=True
```

**2. Session Configuration**

Configure modalities, voice, and behavior:

```python
from src.session import SessionConfig, configure_session

config = SessionConfig(
    modalities=["text"],
    instructions="You are a helpful assistant.",
    voice="alloy",
)
configure_session(client, config)
```

**3. Conversation Interaction**

Send text messages or audio:

```python
from src.conversation import send_text_message, trigger_response

send_text_message(client, "Hello, how are you?")
trigger_response(client)
```

For audio input:

```python
from src.conversation import send_audio_buffer, commit_audio_buffer

send_audio_buffer(client, audio_bytes)
commit_audio_buffer(client)
trigger_response(client)
```

**4. Response Streaming**

Handle streaming deltas with `ResponseHandler`:

```python
from src.streaming import ResponseHandler

handler = ResponseHandler(
    client,
    on_text_delta=lambda delta, full: print(delta, end=""),
    on_audio_delta=lambda audio: save_chunk(audio),
    on_response_done=lambda resp: print("\nDone!"),
)
```

**5. Connection Cleanup**

```python
client.close()
```

### Audio Conversation

Send a PCM16 audio file and receive an audio response:

```bash
python scripts/run_audio_conversation.py \
    --input path/to/input.pcm \
    --output path/to/output.pcm \
    --voice shimmer
```

### Function Calling

See `examples/function_calling.py` for a complete example of defining tools and handling function calls within a realtime session.

### Advanced Options

```bash
# Verbose logging (debug level)
python scripts/run_text_conversation.py --verbose

# Custom model
python scripts/run_text_conversation.py --model gpt-4o-realtime-preview-2024-12-17

# Custom voice
python scripts/run_text_conversation.py --voice echo
```

---

## Development

### Running Syntax Checks

```bash
python -m py_compile src/connection/realtime_client.py
python -m py_compile src/session/session_config.py
python -m py_compile src/conversation/interaction.py
python -m py_compile src/streaming/response_handler.py
```

### Code Style

This project follows standard Python conventions:
- Type hints on all function signatures
- Docstrings with Args/Returns/Example sections
- Logging via the `logging` module (info for progress, debug for details)

---

## References

- [OpenAI Realtime API Guide](https://platform.openai.com/docs/guides/realtime)
- [OpenAI Realtime API Reference](https://platform.openai.com/docs/api-reference/realtime)
- [OpenAI Node SDK - Realtime Examples](https://github.com/openai/openai-node/tree/main/examples/realtime)
- [WebSocket Protocol (RFC 6455)](https://datatracker.ietf.org/doc/html/rfc6455)

---

## License

MIT
