"""Verify what the Home Assistant climate actions send to the IR emitter."""

from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from homeassistant.components.climate.const import HVACMode

from custom_components.kelon_ir.climate import HisenseClimate
from custom_components.kelon_ir.protocol import POWER_COOL_FRAME


class TestPowerSequence(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        entry = SimpleNamespace(
            entry_id="test", title="Hisense", data={"emitter": "infrared.test"}
        )
        self.climate = HisenseClimate(entry)
        self.climate._send_command = AsyncMock()
        self.climate.async_write_ha_state = Mock()
        delay = patch("custom_components.kelon_ir.climate.sleep", new_callable=AsyncMock)
        self.delay = delay.start()
        self.addCleanup(delay.stop)

    def frames(self):
        return [call.args[0]._frame for call in self.climate._send_command.await_args_list]

    def test_auto_is_only_a_fan_speed(self):
        self.assertNotIn(HVACMode.AUTO, self.climate.hvac_modes)
        self.assertIn("auto", self.climate.fan_modes)

    async def test_turn_on_in_requested_mode(self):
        await self.climate.async_set_hvac_mode(HVACMode.HEAT)
        turbo, heat = self.frames()
        self.assertEqual(turbo, POWER_COOL_FRAME)
        timings = self.climate._send_command.await_args_list[0].args[0].get_raw_timings()
        self.assertEqual(len(timings), 343)
        self.assertEqual(timings[:4], [8308, -4527, 554, -1712])
        self.assertEqual(timings[98:100], [554, -8308])
        self.assertEqual(
            heat,
            bytes.fromhex("83 06 00 80 00 00 8C 25 00 00 00 00 00 29 00 02 00 00 18 00 1A"),
        )
        self.assertEqual(self.climate.hvac_mode, HVACMode.HEAT)
        self.delay.assert_awaited_once()

    async def test_turn_off_from_assumed_off(self):
        await self.climate.async_turn_off()
        turbo, fan, toggle = self.frames()
        self.assertEqual(turbo, POWER_COOL_FRAME)
        self.assertEqual((fan[3] & 7, fan[15], fan[2] & 4), (4, 6, 0))
        self.assertEqual((toggle[3] & 7, toggle[15], toggle[2] & 4), (4, 1, 4))
        self.assertEqual(self.climate.hvac_mode, HVACMode.OFF)
        self.assertEqual(self.delay.await_count, 2)

    async def test_change_mode_while_on(self):
        await self.climate.async_turn_on()
        self.climate._send_command.reset_mock()
        await self.climate.async_set_hvac_mode(HVACMode.DRY)
        frame, = self.frames()
        self.assertEqual((frame[3] & 7, frame[15]), (3, 6))

    async def test_failed_sequence_does_not_commit_new_state(self):
        self.climate._send_command.side_effect = [None, RuntimeError("emitter failed")]
        with self.assertRaises(RuntimeError):
            await self.climate.async_turn_on()
        self.assertEqual(self.climate.hvac_mode, HVACMode.OFF)
        self.climate.async_write_ha_state.assert_not_called()
