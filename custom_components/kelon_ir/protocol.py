"""Encode Kelon IR frames using the layouts documented by IRremoteESP8266.

Protocol reference: ir_Kelon.h and ir_Kelon.cpp from IRremoteESP8266.
Copyright 2021 Davide Depau
Copyright 2022 David Conran
SPDX-License-Identifier: LGPL-2.1-only
"""

from functools import reduce
from operator import xor

MIN_TEMPERATURE = 16
MAX_TEMPERATURE = 30
CARRIER_HZ = 38_000

MODE_BITS = {"heat": 0, "cool": 2, "dry": 3, "fan_only": 4}
FAN_BITS = {"auto": 0, "low": 3, "medium": 2, "high": 1}
COMMAND_BITS = {"power": 0x01, "temperature": 0x02, "mode": 0x06, "fan": 0x11}

# Captured KELON168 Turbo Cool frame documented by Aikidyst/kelon168-ir-homeassistant.
POWER_COOL_FRAME = bytes.fromhex(
    "83 06 01 02 00 90 8C 38 00 00 00 00 00 27 00 04 00 00 08 00 0C"
)


def encode_frame(
    mode: str,
    temperature: int,
    fan: str,
    *,
    powered: bool,
    command: str,
) -> bytes:
    """Encode the current settings and a single button press."""
    mode_bits = MODE_BITS[mode]
    fan_bits = FAN_BITS[fan]
    power_bit = 0x04 if command == "power" else 0
    temperature = min(MAX_TEMPERATURE, max(MIN_TEMPERATURE, temperature))

    frame = bytearray(21)
    frame[:2] = b"\x83\x06"
    frame[2] = fan_bits | power_bit
    frame[3] = ((temperature - MIN_TEMPERATURE) << 4) | mode_bits
    frame[6] = 0x80
    frame[15] = COMMAND_BITS[command]
    frame[18] = 0x38 if powered else 0x28
    frame[13] = reduce(xor, frame[2:12], 0)
    frame[20] = reduce(xor, frame[14:20], 0)
    return bytes(frame)


def encode_state_after_power_cool(mode: str, temperature: int, fan: str) -> bytes:
    """Encode the follow-up state from the profile that uses Turbo Cool."""
    if mode in ("dry", "fan_only"):
        temperature = 23

    command = "mode"
    if mode in ("heat", "cool"):
        command = "temperature" if fan == "auto" else "fan"
    frame = bytearray(encode_frame(mode, temperature, fan, powered=True, command=command))
    frame[6] = 0x8C
    if mode == "dry":
        frame[2] = 0
        frame[7] = 0x28
    elif fan == "auto":
        frame[7] = {"heat": 0x25, "cool": 0x05, "fan_only": 0x2A}[mode]
        if mode == "fan_only":
            frame[2] = 1
    else:
        frame[7] = 0x32 if fan == "low" else 0x2E
    # Keep the captured remote model bits and assert the KELON168 On bit.
    frame[18] = 0x08 | 0x10
    frame[13] = reduce(xor, frame[2:13], 0)
    frame[20] = reduce(xor, frame[14:20], 0)
    return bytes(frame)


def power_cool_timings() -> list[int]:
    """Use the measured pulse lengths from the reference Turbo Cool capture."""
    durations = {9000: 8308, -4600: -4527, 560: 554, -1680: -1712, -600: -554, -8000: -8308}
    return [durations[pulse] for pulse in raw_timings(POWER_COOL_FRAME)]


def raw_timings(frame: bytes) -> list[int]:
    """Convert a frame into signed mark/space durations, in microseconds."""
    timings = [9000, -4600]
    for index, value in enumerate(frame):
        if index in (6, 14):
            timings.extend((560, -8000))
        for bit in range(8):
            timings.extend((560, -1680 if value & (1 << bit) else -600))
    timings.append(560)
    return timings
