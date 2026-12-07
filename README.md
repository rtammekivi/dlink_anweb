<p align="center">
  <img src="custom_components/dlink_anweb/brand/icon.png" width="128" alt="D-Link Anweb Wi-Fi Tracker"/>
</p>

# D-Link Anweb Wi-Fi Tracker

Home Assistant integration that tracks Wi-Fi clients on D-Link routers running
the **Anweb (DCC) web interface**, such as the **DIR-842** on recent firmware.
These routers do not speak HNAP, so the older D-Link trackers don't work with them.

- Fully local: polls the router's JSON-RPC API (`/login`, `/cpe`).
- Each associated Wi-Fi station becomes a `device_tracker` entity (`home` / `not_home`)
  with `band`, `signal_strength` and `standard` attributes.
- IP address comes from the router's neighbour table. The router does not expose
  DHCP hostnames, so devices are named after the MAC vendor, e.g. `Xiaomi 89:36:03`,
  or `Private 3e:f9:2d` for randomized phone addresses. Names set by you or by another
  integration that owns the same device are left alone.
- Previously seen devices are restored as `not_home` after a restart.

## Install

### HACS

1. HACS → ⋮ → **Custom repositories** → add `https://github.com/rtammekivi/dlink_anweb`, type **Integration**.
2. Install **D-Link Anweb Wi-Fi Tracker** and restart Home Assistant.

### Manual

Copy `custom_components/dlink_anweb` into your `config/custom_components/` and restart.

## Setup

Settings → Devices & services → **Add integration** → *D-Link Anweb Wi-Fi Tracker*,
then enter the router address and admin credentials.

### Options

| Option | Default | |
| --- | --- | --- |
| Polling interval | 30 s | How often the station list is fetched (10–600 s). |
| Consider home | 180 s | How long a device may be missing before it is marked away. |

## Tests

```sh
pip install -r requirements-test.txt
python -m unittest discover -s tests -t . -v
```
