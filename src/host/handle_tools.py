"""Handle Billy's local tool calls."""

import json
from pathlib import Path

from openrouter.components import ChatToolCall

import device_bridge

PROTOCOL_FILE = Path(__file__).resolve().parents[2] / "lib/device_protocol/Protocol.json"


def execute_tool(call: ChatToolCall) -> dict:
    """Validate tool arguments before sending any device command."""
    try:
        args = json.loads(call.function.arguments)
    except json.JSONDecodeError:
        return {"error": "Invalid JSON arguments"}



    # tools from here

    if call.function.name == "testaction" and args == {}: # test
        return {"status": "ok", "message": "testaction received and executed."}

    if call.function.name != "trigger_smart_home" or not isinstance(args, dict): # not implemented tool
        return {"error": "Unknown tool or invalid arguments"}

    # Only local protocol entries can supply a MAC address and command code.
    if set(args) != {"action_id"}:
        return {"error": "Expected exactly one action_id"}

    # smarthome beginning here
    match args["action_id"]:
        case "corner_light_on":
            device, command = "MAC_CORNER_LAMP", "CODE_TURN_ON"
        case "corner_light_off":
            device, command = "MAC_CORNER_LAMP", "CODE_TURN_OFF"
        case _:
            return {"error": "Unknown device action"}

    try:
        protocol = json.loads(PROTOCOL_FILE.read_text())
        target_mac = protocol[device]
        code = protocol[command]
    except (OSError, ValueError, TypeError, KeyError):
        return {"error": "Missing or invalid device configuration in Protocol.json"}

    return device_bridge.send_command(target_mac, code)
