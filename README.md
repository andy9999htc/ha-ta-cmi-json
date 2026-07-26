# ha-ta-cmi-json

Unofficial Home Assistant integration for Technische Alternative CMI (UVR16x2 and compatible JSON node devices).

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz/)

This project mirrors the structure and behavior of the Remocon integration, but targets the local CMI JSON API and follows the existing FHEM module behavior from `72_TA_CMI_JSON.pm`.

## Changelog

### Unreleased

- No unreleased changes yet.

### v0.1.1

- Fixed Home Assistant config flow crash caused by non-serializable voluptuous schema for `output_states_interval`.
- Added robust parsing/validation for optional output states interval in config and options flow (empty or integer >= 5).
- Added regression tests for optional interval parsing and schema compatibility.

### v0.1.0

- Initial release of the TA CMI UVR integration.
- Added local polling for CMI JSON values and output states.
- Added mapped sensor entities, fixwert write services, and standalone test tools.

## Features

- Config flow in Home Assistant UI
- Local polling via `/INCLUDE/api.cgi`
- Optional output-state polling via `/INCLUDE/agx2.cgi`
- Reading mappings similar to FHEM attributes:
  - `readingNamesInputs`
  - `readingNamesOutputs`
  - `readingNamesDL-Bus`
  - `readingNamesLoggingAnalog`
  - `readingNamesLoggingDigital`
- Optional unit and pretty sensors (value + unit)
- Output state raw + pretty sensors
- Fixwert write services:
  - `ta_cmi_uvr.fixwert_analog`
  - `ta_cmi_uvr.fixwert_digital`
  - `ta_cmi_uvr.fixwert_impulse`
- Optional set command aliases (`set_commands`) with service `ta_cmi_uvr.execute_set_command`

## Installation

### Via HACS (recommended)

1. Open HACS in Home Assistant
2. Select **Custom repositories** from the menu
3. Add this repository URL and choose **Integration** as the category
4. Search for **TA CMI UVR** in HACS and install it
5. Restart Home Assistant

### Manual

Copy `custom_components/ta_cmi_uvr` into your Home Assistant config directory:

```text
/config/custom_components/ta_cmi_uvr
```

Then restart Home Assistant.

## Configuration

1. Go to Settings -> Devices & Services -> Add Integration
2. Search for `TA CMI UVR`
3. Fill in:
   - CMI host/IP
   - CAN node id
   - Query params (example: `I,O,D,La,Ld`)
   - Username/password
   - Polling intervals
   - Reading mappings

### Mapping format

Use space-separated `index:name` pairs, e.g.:

```text
1:T_kollektor 2:T_solar_rl 5:flow_solar
```

## Services

- `ta_cmi_uvr.update`: trigger immediate JSON poll
- `ta_cmi_uvr.read_output_states`: trigger immediate output-state poll
- `ta_cmi_uvr.fixwert_analog`: set analog fixwert
- `ta_cmi_uvr.fixwert_digital`: set digital fixwert
- `ta_cmi_uvr.fixwert_impulse`: trigger impulse fixwert
- `ta_cmi_uvr.execute_set_command`: execute alias defined in `set_commands`

## Test Suite

Run unit tests with pytest:

```bash
pip install -r requirements.txt
pytest -q
```

Current tests cover:

- Mapping/query parsing helpers
- JSON snapshot parsing and mapped reading extraction
- Output-state parsing
- Fixwert write URL generation
- Basic error handling (auth, connection, invalid JSON)

## Standalone Tools

### Mocked smoke test

```bash
python standalone_api_test.py
```

### Live CMI test

PowerShell example:

```powershell
$env:TA_CMI_HOST="192.168.121.21"
$env:TA_CMI_NODE_ID="1"
$env:TA_CMI_USERNAME="admin"
$env:TA_CMI_PASSWORD="admin"
$env:TA_CMI_QUERY_PARAMS="I,O,D"
$env:TA_CMI_READING_MAP_INPUTS="5:t_heizkreis_vl 6:t_aussen 7:stromzaehler_wp0 8:t_warmwasser 9:stoerung_pelletskessel 10:stoerung_wp 15:pv_ueberschuss 16:stromzaehler_wp"
$env:TA_CMI_READING_MAP_OUTPUTS="1:heizkreispumpe 5:waermepumpe5 6:waermepumpe6 7:kessel" 
python standalone_api_live_test.py
```

Optional output-state read:

```powershell
$env:TA_CMI_READ_OUTPUTS="1"
python standalone_api_live_test.py
```

Optional write test (caution):

```powershell
$env:TA_CMI_RUN_WRITE="1"
$env:TA_CMI_WRITE_KIND="fixwertAnalog"
$env:TA_CMI_WRITE_INDEX="1"
$env:TA_CMI_WRITE_VALUE="3"
python standalone_api_live_test.py
```

Optional SSH tunnel mode (for remote CMI access via localhost):

```powershell
$env:TA_CMI_USE_SSH_TUNNEL="1"
$env:TA_CMI_SSH_HOST="my.jump.host"
$env:TA_CMI_SSH_USER="myuser"
$env:TA_CMI_SSH_KEY_FILE="C:/Users/me/.ssh/id_ed25519"   # optional
$env:TA_CMI_SSH_LOCAL_PORT="18080"                        # optional
$env:TA_CMI_SSH_REMOTE_HOST="192.168.4.250"               # optional, defaults to TA_CMI_HOST
$env:TA_CMI_SSH_REMOTE_PORT="80"                          # optional
python standalone_api_live_test.py
```

Notes for tunnel mode:

- The script uses your local `ssh` client binary.
- By default strict host key checking is enabled.
- Set `TA_CMI_SSH_STRICT_HOST_KEY=0` only for temporary testing.

### Manual SSH tunnel example

If you prefer to create and manage the tunnel yourself, forward a local port to the CMI web port first, then run the live script against localhost.

PowerShell (Windows):

```powershell
ssh -N -L 18080:192.168.4.250:80 myuser@my.jump.host
```

Linux/macOS:

```bash
ssh -N -L 18080:192.168.4.250:80 myuser@my.jump.host
```

With private key and custom SSH port:

```powershell
ssh -N -L 18080:192.168.4.250:80 -p 2222 -i C:/Users/me/.ssh/id_ed25519 myuser@my.jump.host
```

Then run the live test script against the forwarded local endpoint:

```powershell
$env:TA_CMI_HOST="127.0.0.1:18080"
$env:TA_CMI_NODE_ID="1"
$env:TA_CMI_USERNAME="admin"
$env:TA_CMI_PASSWORD="admin"
python standalone_api_live_test.py
```

To also read output states:

```powershell
$env:TA_CMI_READ_OUTPUTS="1"
python standalone_api_live_test.py
```

## Notes

- Main polling interval minimum is 60 seconds.
- Output-state polling interval can be configured separately and can be lower.
- The integration is local polling (`iot_class: local_polling`) and does not require cloud access.
