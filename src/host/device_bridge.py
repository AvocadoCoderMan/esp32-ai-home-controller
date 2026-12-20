"""Forward MAC|CODE commands to the ESP32 antenna over USB serial."""

import argparse
import atexit
import re
import time

import serial

PORT = "/dev/ttyACM0"
BAUD_RATE = 115200
_bridge: serial.Serial | None = None


def connect() -> serial.Serial:
    global _bridge
    if _bridge is None or not _bridge.is_open:
        _bridge = serial.Serial(PORT, BAUD_RATE, timeout=1, write_timeout=1)
        time.sleep(2)  # Opening the port can reboot the ESP32.
    return _bridge


@atexit.register
def disconnect():
    global _bridge
    if _bridge is not None:
        _bridge.close()
        _bridge = None


def send_command(target_mac: str, command_code: str) -> dict:
    """Write one command. The receiver doesn't acknowledge it yet."""
    if not isinstance(target_mac, str) or not re.fullmatch(r"(?:[\da-fA-F]{2}:){5}[\da-fA-F]{2}", target_mac, re.ASCII):
        return {"error": "Invalid device MAC address"}
    if not re.fullmatch(r"[0-9]{1,3}", str(command_code)) or int(command_code) > 255:
        return {"error": "Expected a command code from 0 to 255"}

    packet = f"{target_mac}|{command_code}\n".encode("ascii")
    try:
        bridge = connect()
        if bridge.write(packet) != len(packet):
            raise OSError("Incomplete serial write")
    except OSError:
        # Reconnect on the next command. Retrying now could send it twice.
        disconnect()
        return {"error": "Could not write to the ESP32 antenna. Check the USB connection."}

    return {"status": "written_to_serial", "device_confirmed": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target_mac")
    parser.add_argument("command_code")
    args = parser.parse_args()
    result = send_command(args.target_mac, args.command_code)
    if "error" in result:
        parser.error(result["error"])
    print("Command written to USB serial. Device state unconfirmed.")
