"""Two-stage conversation and tool handling with Billy through OpenRouter."""

import json
import os
import time
from pathlib import Path
from typing import cast

import httpx
from dotenv import load_dotenv
from openrouter import OpenRouter
from openrouter.components import (
    ChatAssistantMessage,
    ChatFunctionToolTypedDict,
    ChatMessagesTypedDict,
    ChatToolCall,
)
from openrouter.errors import OpenRouterError, ResponseValidationError

from handle_tools import execute_tool

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
with (ROOT / "config" / "ai_tools.json").open() as file:
    tools: list[ChatFunctionToolTypedDict] = json.load(file)

MODEL = "deepseek/deepseek-v4.1-flash-20261214"
HISTORY_MAX = 20
HISTORY_TTL = 30 * 60  # seconds
SYSTEM_PROMPT = (
    "You are Billy, a voice assistant. Keep answers concise and conversational. "
    "Use the provided tools for explicit requests and answer ordinary questions directly. "
    "Request all necessary tools in one turn. After receiving results, summarize them. "
    "Report serial writes as commands sent. Never claim the lamp changed state without confirmation."
)

history: list[ChatMessagesTypedDict] = []
last_reply = 0.0


def send_request(
    client: OpenRouter, messages: list[ChatMessagesTypedDict], *, allow_tools: bool
) -> ChatAssistantMessage | None:
    response = client.chat.send(
        model=MODEL,
        messages=messages,
        tools=tools,
        tool_choice="auto" if allow_tools else "none",
        stream=False,
    )
    return response.choices[0].message if response.choices else None


def handle(text: str) -> tuple[str, list[ChatToolCall]]:
    """Return the final reply and the first request’s tool calls for display."""
    global last_reply

    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        return "Set OPENROUTER_API_KEY in .env and restart Billy.", []

    if time.monotonic() - last_reply >= HISTORY_TTL:
        history.clear()

    system: ChatMessagesTypedDict = {"role": "system", "content": SYSTEM_PROMPT}
    user: ChatMessagesTypedDict = {"role": "user", "content": text}

    # Tool calls and their results only belong to this turn.
    messages: list[ChatMessagesTypedDict] = [system, *history, user]
    calls: list[ChatToolCall] = []
    try:
        with OpenRouter(api_key=api_key, timeout_ms=30_000, retry_config=None) as client:
            message = send_request(client, messages, allow_tools=True)
            if message is None:
                return "OpenRouter returned no choices.", []

            calls = message.tool_calls or []
            if calls:
                # Replay the original assistant message, then one result per call ID.
                messages.append(cast(ChatMessagesTypedDict, message.model_dump(mode="json")))
                for call in calls:
                    result = execute_tool(call)
                    messages.append({
                        "role": "tool",
                        "tool_call_id": call.id,
                        "content": json.dumps(result),
                    })

                # Send all results in one go and ask for the final reply.
                message = send_request(client, messages, allow_tools=False)
                if message is None or message.tool_calls:
                    return "OpenRouter did not provide a final answer.", calls
    except ResponseValidationError:
        return "Could not read the OpenRouter response.", calls
    except OpenRouterError as error:
        return f"OpenRouter request failed (HTTP {error.status_code}).", calls
    except httpx.RequestError:
        return "Could not reach OpenRouter. Please try again.", calls

    reply = message.content.strip() if isinstance(message.content, str) else ""
    if not reply:
        return "OpenRouter returned no text.", calls

    # Only keep complete conversational turns in the rolling chat history.
    history.append(user)
    history.append({"role": "assistant", "content": reply})
    del history[:-HISTORY_MAX]
    last_reply = time.monotonic()
    return reply, calls
