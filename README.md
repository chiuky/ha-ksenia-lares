# Home Assistant Ksenia Lares integration
[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg?style=for-the-badge)](https://github.com/hacs/integration)

Ksenia Lares IP integration for home assistant.

For local development with VS Code and Home Assistant, see
[Development guide](DEVELOPMENT.md).

**This integration will set up the following platforms.**

Platform | Description
-- | --
`binary_sensor` | For each zone, defaults to movement sensor.
`sensor` | For each partition, showing the ARM status. Show temperature sensors
`alarm_control_panel` | ARM and disarm based on partitions and scenarios
`switch` | Bypass zones/partitions/output

## Requirements
This integration relies on the web interface to be activated, this is not always the case. Please contact your alarm intaller for more information on activation.

## Installation
### Installation via HACS

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=chiuky&repository=ha-ksenia-lares)

1. Open HACS
2. Goto the menu in to top right corner
3. Goto custom respositories
4. Add this repositry `https://github.com/chiuky/ha-ksenia-lares`
5. Click _explore & download respositories_
6. Search for and add "Ksenia Lares"
7. Restart Home Assistant
8. In the HA UI go to "Configuration" -> "Integrations" click "+" and search for "Ksenia Lares" or click the button below.

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=ksenia_lares)

### Installation directly

1. Using the tool of choice open the directory (folder) for your HA configuration (where you find `configuration.yaml`).
2. If you do not have a `custom_components` directory (folder) there, you need to create it.
3. In the `custom_components` directory (folder) create a new folder called `ksenia_lares`.
4. Download _all_ the files from the `custom_components/ksenia_lares/` directory (folder) in this repository.
5. Place the files you downloaded in the new directory (folder) you created.
6. Restart Home Assistant
7. In the HA UI go to "Configuration" -> "Integrations" click "+" and search for "Ksenia Lares" or click the button below.

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=ksenia_lares)

## Configuration
### Mapping Alarm
The KSENIA Lares alarm uses more complex scenarios then the default states of the home assistant alarm (away, night, home). A mapping is needed between the Home Assistant states and the KSENIA Lares scenarios (for activation) and zones/partitions (for state).

Go to [integration](https://my.home-assistant.io/redirect/integration/?domain=ksenia_lares) to setup the mapping.

### Bypass zones
To be able to bypass zones, you will need to configure a PIN to be used.

1. Go to [integration](https://my.home-assistant.io/redirect/integration/?domain=ksenia_lares)
2. Click 'Configure'
3. Enter the PIN code to use (it will need to be entered again each time the configuration screen is used).

## Automations

This integration supports entity-based automations and ready-to-use blueprints.

### Triggers 🎯
Automatically trigger automations when events occur:
- **Alarm events**: triggered, armed (away/home/night), disarmed, arming, pending
- **Zone events**: opened, closed, alarm state

### Actions ⚡
Control your Ksenia Lares devices:
- **Alarm control**: arm away, arm home, arm night, disarm, trigger
- **Zone control**: bypass/unbypass zones
- **Output control**: turn outputs on/off

### Conditions ✅
Check device states in your automations:
- **Alarm states**: is triggered, is armed, is disarmed, etc.
- **Zone states**: is opened, is closed, is bypassed
- **Output states**: is on, is off

### Blueprints 📘
Ready-to-use automation templates included:
- **Alarm Triggered Notification** - Get notified when alarm is triggered
- **Zone Opened Notification** - Get notified when doors/windows open
- **Auto Arm Away** - Automatically arm when everyone leaves
- **Auto Disarm** - Automatically disarm when someone arrives

The diagnostic connection entity can be used to prevent automations from running while the panel is offline. For detailed documentation and examples, see the [Automation Guide](custom_components/ksenia_lares/blueprints/README.md).

### Quick Example
Create an automation from the UI:
1. Go to **Settings** → **Automations & Scenes** → **Create Automation**
2. Choose a trigger/action/condition
3. Search for your Ksenia Lares device
4. Configure and save!
