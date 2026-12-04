# Hisense KELON168 IR for Home Assistant

<img src="custom_components/kelon_ir/brand/icon.png" alt="Hisense KELON168 IR icon" width="112" height="112">

An experimental custom integration for Hisense air conditioners that use the **KELON168** protocol. It creates a Home Assistant climate entity and sends infrared commands at 38 kHz through an existing `infrared.*` emitter.

The initial profile is based on the **DG11R2-01** remote. IRremoteESP8266 lists the **Hisense AST-09UW4RVETG00A** under KELON168. Compatibility depends on the indoor unit and remote. Reliable power control on physical hardware is still being validated. [IRremoteESP8266 supported protocols](https://github.com/crankyoldgit/IRremoteESP8266/blob/master/SupportedProtocols.md)

## Tested IR emitter

**Tuya Local (make-all/tuya-local)** is the only IR emitter integration tested on physical hardware during development of this project. It exposes supported Tuya IR blasters as Home Assistant `infrared.*` emitters. Set up your blaster in Tuya Local first, then select its `infrared.*` entity in **Hisense KELON168 IR**. [Tuya Local repository](https://github.com/make-all/tuya-local) · [Tuya Local IR/RF blaster documentation](https://github.com/make-all/tuya-local#irrf-blasters)

## Install from Home Assistant

Use the Marketplace button to open this repository in your Home Assistant instance. After installing and restarting if prompted, use the configuration button to add the integration. Both shortcuts use My Home Assistant.

[![Open the Hisense KELON168 IR repository in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=darkimage404&repository=hisense-kelon168-homeassistant&category=integration)

[![Add Hisense KELON168 IR to Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=kelon_ir)

In Home Assistant **2026.11.3 or later**, open **Settings → Marketplace → Add from link**. Connect GitHub if prompted and paste the repository URL:

```text
https://github.com/darkimage404/hisense-kelon168-homeassistant
```

Open **Hisense KELON168 IR**, install it and restart Home Assistant if prompted. Then add the integration under **Settings → Devices & services** and choose your `infrared.*` emitter. On a system that still uses HACS, add the same URL under **HACS → Custom repositories** with the **Integration** category. [Home Assistant Marketplace documentation](https://www.home-assistant.io/integrations/marketplace/#custom-repositories)

## Manual installation

1. Use Home Assistant **2026.11.3 or later** and set up an infrared emitter that appears as an `infrared.*` entity.
2. Copy `custom_components/kelon_ir` into the `custom_components` directory in your Home Assistant configuration. The resulting path should be `custom_components/kelon_ir/manifest.json`.
3. Restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration**, search for **Hisense KELON168 IR**, give the air conditioner a name and select its infrared emitter.

## Room temperature and humidity

When setting up the integration, you can optionally select an existing room temperature sensor and an existing relative humidity sensor. For a unit you already set up, go to **Settings → Devices & services → Hisense KELON168 IR → ⋮ → Reconfigure**. You can also clear a previously selected sensor there.

Each configured air conditioner has its own Hisense device page under **Settings → Devices & services**. The page groups the climate controls and the optional read-only temperature and humidity entities. The original sensor entities stay on their original devices. Both readings also appear in the climate entity's details and update as their sensors change. To show them directly on a dashboard with climate controls, use a native Tile card. Replace `climate.hisense` with your entity ID. [Home Assistant Tile card documentation](https://www.home-assistant.io/dashboards/tile/)

```yaml
type: tile
entity: climate.hisense
state_content:
  - state
  - current_temperature
  - current_humidity
features:
  - type: target-temperature
  - type: climate-hvac-modes
```

## Controls

- Heating, cooling, dry and fan-only modes
- Target temperature from 16 to 30 °C
- Automatic, low, medium and high fan speeds
- Power on and off

Home Assistant reports the last requested state. The original remote or a missed IR transmission can put that state out of sync with the unit.

## Power control

KELON168 uses a power toggle. To turn the unit on, the integration sends Turbo Cool (PowerCool), followed by the requested mode. To turn it off, it sends Turbo Cool, Fan Only and then the power toggle. There is a 350 ms pause between frames. The unit may start briefly during the shutdown sequence. [Power sequence reference](https://github.com/Aikidyst/kelon168-ir-homeassistant)

For the first test, start with the air conditioner physically off and its original remote working normally. Select Cool, then check whether the unit stays on. Try changing the target temperature and fan speed, then switch it off. If a command fails, record the indoor unit model, remote model, IR emitter and the unit's response.

## Development

Run the protocol and power sequence tests with Python 3.14 and Home Assistant 2026.11.3 installed.

```sh
python -m unittest discover -s tests -v
```

## Credits and development process

This integration was developed with assistance from **ChatGPT (Codex)** for implementation, tests, documentation and debugging. The maintainer tested the integration on a real Hisense unit. The power sequence remains experimental.

- **IRremoteESP8266** documents the KELON168 frame layout, nominal timings, checksums and command fields. Its test suite includes a captured frame used as a reference for these tests. [Protocol source](https://github.com/crankyoldgit/IRremoteESP8266/blob/master/src/ir_Kelon.cpp) · [Upstream tests](https://github.com/crankyoldgit/IRremoteESP8266/blob/master/test/ir_Kelon_test.cpp)
- **Aikidyst/kelon168-ir-homeassistant** documents the Turbo Cool frame and its timings, the follow-up mode frames, and the Turbo-based workaround for power control. [Reference repository](https://github.com/Aikidyst/kelon168-ir-homeassistant) · [Frame generator](https://github.com/Aikidyst/kelon168-ir-homeassistant/blob/main/kelon168.py)

## License

Licensed under LGPL-2.1-only. See [LICENSE](LICENSE).
