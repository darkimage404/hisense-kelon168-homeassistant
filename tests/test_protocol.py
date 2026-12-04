"""Regression tests for the KELON168 wire format."""

import unittest
from functools import reduce
from operator import xor

from custom_components.kelon_ir.protocol import (
    encode_frame,
    encode_state_after_power_cool,
    raw_timings,
)


class TestKelon168(unittest.TestCase):
    def test_wire_sections_match_upstream_capture(self):
        # Frame published in IRremoteESP8266 test/ir_Kelon_test.cpp.
        frame = bytes.fromhex("83 06 03 70 00 00 8D 17 00 00 00 80 18 71 20 00 00 00 38 00 18")
        timings = raw_timings(frame)
        self.assertEqual(len(timings), 343)
        self.assertEqual(timings[:2], [9000, -4600])
        self.assertEqual(timings[98:100], [560, -8000])
        self.assertEqual(timings[228:230], [560, -8000])
        self.assertEqual(timings[-1], 560)
        self.assertTrue(all(mark == 560 for mark in timings[2::2]))
        spaces = timings[3::2]
        data_spaces = [space for space in spaces if space != -8000]
        self.assertTrue(all(space in (-600, -1680) for space in data_spaces))
        value = sum((space == -1680) << bit for bit, space in enumerate(data_spaces))
        self.assertEqual(value.to_bytes(21, "little"), frame)

    def test_power_and_checksums(self):
        for powered, model_byte in ((True, 0x38), (False, 0x28)):
            with self.subTest(powered=powered):
                frame = encode_frame("cool", 24, "low", powered=powered, command="power")
                self.assertEqual((frame[2], frame[3], frame[15], frame[18]),
                                 (0x07, 0x82, 0x01, model_byte))
                self.assertEqual(frame[13], reduce(xor, frame[2:12]))
                self.assertEqual(frame[20], reduce(xor, frame[14:20]))

    def test_mode_temperature_and_fan_frames_do_not_toggle_power(self):
        for command, command_byte in (("mode", 6), ("temperature", 2), ("fan", 17)):
            with self.subTest(command=command):
                frame = encode_frame("heat", 30, "high", powered=True, command=command)
                self.assertEqual((frame[2], frame[3], frame[15]), (1, 0xE0, command_byte))

    def test_follow_up_frames_after_turbo(self):
        for mode, expected in {
            "cool": "83 06 00 82 00 00 8C 05 00 00 00 00 00 0B 00 02 00 00 18 00 1A",
            "heat": "83 06 00 80 00 00 8C 25 00 00 00 00 00 29 00 02 00 00 18 00 1A",
            "dry": "83 06 00 73 00 00 8C 28 00 00 00 00 00 D7 00 06 00 00 18 00 1E",
            "fan_only": "83 06 01 74 00 00 8C 2A 00 00 00 00 00 D3 00 06 00 00 18 00 1E",
        }.items():
            with self.subTest(mode=mode):
                self.assertEqual(
                    encode_state_after_power_cool(mode, 24, "auto"), bytes.fromhex(expected)
                )
