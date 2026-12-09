# Changelog

All major changes to ESP RainMaker CLI will be documented in this file.

## [1.17.0] - 09-Dec-2026
### Bugfixes
- `rmaker_tools.common.security` and the Wi-Fi provisioning helpers in `rmaker_tools.common.prov` were failing when another top-level module named `proto` was installed.

### Changed
- The generated protobuf modules are imported as part of the `rmaker_tools` package. They are no longer loaded by file path under top-level names such as `proto`, `constants_pb2` or `session_pb2`, and each one is loaded once. `tools/gen_protos.sh` regenerates them and rewrites those imports.
- Local control uses the protocomm modules in `rmaker_tools/rmaker_prov/protocomm/python/`. Its own copies (`constants_pb2`, `sec0_pb2`, `sec1_pb2`, `sec2_pb2` and `session_pb2` in `rmaker_tools/rmaker_local_ctrl/`) and the unused `rmaker_tools/rmaker_local_ctrl/esp_local_ctrl.py` script are removed.
- Removed unused runtime dependencies (`setuptools`, `cmd2`, `click`, `packaging`, `pyparsing`, `pyelftools`, `pyserial`), replaced legacy `oauth2client`/`six` and `future` usage with Python 3 standard library equivalents, and declared `cryptography` explicitly. The dead `pkg_resources` fallback in `rmaker_cmd/browserlogin.py` is removed with `setuptools`.
- Moved the optional video streaming dependencies (`aiortc`, `boto3`, `websockets`, `opencv-python`, `numpy`) from base `requirements.txt` to the `[stream]` extra. Users of the `stream` command now need to install with `pip install "esp-rainmaker-cli[stream]"`.

## [1.16.0] - 02-Dec-2026
### Added
- Local WebRTC signaling for the `stream` command. The CLI signals directly with the device over the LAN through ESP Local Control, with no cloud dependency:
  - `--local`: use local signaling. The node must expose the `webrtc_signal` endpoint.
  - `--auto`: try local signaling first and fall back to KVS cloud signaling. The fallback also covers a WebRTC connection that fails or times out, and a stream with no video.
  - `--pop`: the Proof of Possession. It is fetched from the cloud when omitted.
  - Protobuf-based signaling protocol (`rmaker_webrtc_signal.proto`) exchanged over a Security 1 or Security 2 local control session.
  - `--host`: device IP or hostname, for a device that mDNS cannot resolve (default: `<node_id>.local`).
  - `--port`: local control port (default: the cached port, else 8080). The RainMaker split camera uses 62080.
  - Security 2 (SRP6a) and RainMaker Neo cameras. The CLI reads the version endpoint (`rmaker_local_ctrl/version` for Neo, `esp_local_ctrl/version` for classic). It then picks the session endpoint and the security version.
  - `--sec_ver`: security version override (0, 1 or 2). Default: the device's `sec_ver`, else the node's `local_control_type`, else 1.
  - `--sec2_username`: SRP6a username. Default: the node's `local_control_username`, else `wifiprov`. `--pop` is the password.
  - `--ep_prefix`: `rmaker_local_ctrl` (Neo) or `esp_local_ctrl` (classic), to skip endpoint detection.
  - The local control options need `--local` or `--auto`. The command stops with an error otherwise.

### Fixed
- HTTP local control transport (`Transport_HTTP`): the CLI reads the response body on error responses too, and closes the connection on any failure. A stale body could break the next request on a reused connection. This affects provisioning and `getparams`/`setparams` over HTTP, not only `stream`.
- `stream --output`: the saved video length matches the capture time. WebRTC delivers a variable frame rate, and the writer used a fixed 30 fps. This also fixes the cloud (KVS) save path. `--duration` and the stats `Elapsed` counter start at the first frame.
- `stream`: the video window opens on macOS. The display check required an X11 `DISPLAY` on macOS too.

## [1.15.0] - 19-Nov-2026
### Added
- BLE provisioning local control options `--filter` and `--frag-size` require firmware built with `esp_rainmaker` 2.2.0 or later.
- Local control aligned with esp-rainmaker 2.2.0 provisioning endpoints:
  - `getparams --filter '{"params":{"Light":["Power"],"Schedule":true}}'` sends `CmdGetData.ParamsFilter` over BLE provisioning (`--local-raw --transport ble`). The CLI prints a note to stderr when the device returns extra parameters.
  - `setparams --local-raw --transport ble --frag-size` sends `CmdSetData` fragments on `set_params` when `rmaker_extra.cap` contains `set_frag`. The device sets the maximum JSON size and reports it in `RespSetData.MaxLen`.
- `--ble_adapter` option for the `provision` command to select the HCI adapter used for BLE transport (default: `hci0`). Useful with `vhci_bridge` for emulated devices, e.g. `--ble_adapter hci1`. Linux/BlueZ only.

## [1.14.1] - 05-Jun-2026
### Bugfixes
- Security 2 fixes across provisioning and local control:
  - Provisioning auto-detect now reads `prov.sec_ver` from device capabilities
    (was forcing sec1 on sec2 devices, causing firmware "Security version mismatch")
  - `sec_patch_ver` discovered from device capabilities / `esp_local_ctrl/version`,
    enabling the counter-in-IV scheme on ESP-IDF v5.4+ firmware
  - `--sec2_username` option added to `--local` commands (`getnodeconfig`,
    `getparams`, `setparams`); defaults to `wifiprov`, picks up cached
    `local_control_username` from cloud params; `--pop` used as the SRP6a password
  - QR code `username` / `password` fields now honoured by `provision`
  - `Security2.serialize`/`deserialize` for local-control session resume parity with Security 1

## [1.14.0] - 24-Apr-2026
### Added
- New `group sharing` subcommand for sharing device groups / Matter fabrics between users:
  - `add`, `remove`, `list`, `list-requests`, `accept`, `decline`, `cancel` operations
  - Supports primary/secondary roles, sub-roles (1-4), metadata, and ownership transfer (`--transfer`, `--new-role`)
  - Parsed, human-readable output by default; pass `--raw` on any operation to get the underlying JSON response

## [1.13.1] - 23-Apr-2026
### Added
- Node sharing enhancements:
  - Support for sharing as "primary"
  - Transferring nodes
  - Adding sub-roles

## [1.13.0] - 08-Apr-2026
### Added
- New `stream` command for WebRTC video streaming from ESP RainMaker camera devices via Amazon Kinesis Video Streams (KVS) signaling:
  - Live video display with optional recording to file (`--output` / `-o`)
  - Duration-limited streaming (`--duration`)
  - Parallel ICE server fetch and WebSocket connection for faster stream setup
  - Graceful handling of device disconnects, reboots, and frame timeouts
  - Suppression of macOS FFmpeg duplicate library warnings during import

## [1.12.0] - 19-Feb-2026
### Added
- Local node cache layer for faster `--local` control operations:
  - Caches node details, config, POP, and local control capability per profile/user
  - Disk-based session reuse to skip X25519 handshake on repeated commands
  - Auto-POP resolution from cache, eliminating need for prior cloud `getparams` call
  - Empirical capability discovery (probes sec0 first, then sec1, caches result)
  - Cache disabled by default; enable via `cache enable` or `profile add --cache`
- New `cache` CLI command group: `enable`, `disable`, `show`, `clear`
- `--no-cache` flag on `getparams`, `setparams`, `getnodeconfig` for one-shot cache bypass
- `RM_NODE_CACHE` and `RM_NODE_CACHE_DIR` environment variables for automation control

## [1.11.1] - 10-Feb-2026
- Add support for ecdsa in claiming and make it as default, with an option to fall back to the earlier rsa scheme.

## [1.11.0] - 09-Feb-2026
- Add support for Tags and Metadata during provisioning and also after mapping a user. Check `provision`
  and `node` commands

## [1.10.0] - 22-Jan-2026
### Added
- BLE local control support for `getparams`, `setparams`, and `getnodeconfig` commands during provisioning phase:
  - `--local-raw` option to use custom provisioning endpoints for direct parameter/config access over BLE
  - `--device-name` option to specify the device name for BLE discovery
  - Fragmented transfer support for `getnodeconfig` to handle BLE MTU limits
- `--proxy-report` option for proxy reporting to cloud backend (if the node is already mapped to the user):
  - Sends timestamp to node and receives signed response (parameters/config + timestamp + signature)
  - Reports to cloud on behalf of the node

## [1.9.1] - 21-Jan-2026
### Bugfixes
- The IPv6 address is not supported for on-network challenge-response.

## [1.9.0] - 14-Jan-2026
### Added
- Support for on-network user-node mapping via the "provision" command for scenarios wherein the RainMaker node is already
  connected to the network via some mechanism independent of RainMaker provisioning.

## [1.8.2] - 08-Jan-2026
### Added
- An option --no-wifi to 'provision' command to allow challenge-response based user-node mapping without Wi-Fi provisioning.
- A new command `raw-api` which will allow invoking any user API supported by ESP RainMaker.

### Bugfixes
- The reset provisioning command sent for retrying on failure did not have complete command data.

## [1.8.1] - 19-Dec-2025
### Added
- An option --no-retry for provisioning, to avoid user-interactive prompts asking to retry in case of failures

## [1.8.0] - 18-Dec-2025
### Added
- Retry support for WiFi provisioning - allows users to retry provisioning on failure,
  resets device state machine using prov-ctrl endpoint, and sends new credentials on the same secure session
- Support for passing QR code payload to provisioning command

## [1.7.0] - 11-Nov-2025
### Added
- BLE Transport support for provisioning
- Challenge-response based user-node mapping
- Local control over HTTP
- Security v2 for provisioning and local control

## [1.6.0] - 16-Sep-2025
### Added
- Support for camera device type in claiming

## [1.5.4] - 16-Sep-2025
### Added
- Support for changing logs path
- Support for passing access token externally

## [1.5.3] - 26-Jun-2025
### Added
 - New `deleteuser` command for permanent account deletion with two-step verification
### Fixed
 - login command was not displaying currently logged-in user when session exists
 - login, signup, forgotpassword commands were giving deprecation warning for pkg_resources

## [1.5.2] - 23-Jun-2025
### Fixed
- `requirement`: bump esp-idf-nvs-partition-gen to v0.1.9

## [1.5.1] - 20-Jun-2025
### Fixed
- `claim` command was failing

## [1.5.0] - 18-Jun-2025
### Added
- Group management support with the following subcommands:
  - `add`: Create a new group with optional description, type, and parent group
  - `remove`: Delete an existing group
  - `edit`: Modify group properties including name, description, and parent
  - `list`: Display all available groups
  - `show`: View detailed information about a specific group
  - `add-nodes`: Add one or more nodes to a group
  - `remove-nodes`: Remove nodes from a group
  - `list-nodes`: View nodes in a group with optional detailed info and sub-groups

## [1.4.0] - 16-Jun-2025
### Added
- Support for setting parameters and schedules for multiple nodes in a single command
- New module `rmaker_lib/schedule_utils.py` for schedule formatting and parsing

## [1.3.0] - 16-Jun-2025
### Added
- Multi-profile support for managing multiple ESP RainMaker deployments
- New `profile` command with subcommands:
  - `list`: Show all configured profiles
  - `current`: Display active profile
  - `switch`: Change to a different profile
  - `add`: Configure a new profile
  - `remove`: Delete an existing profile
- Global `--profile` option available with all commands to specify which profile to use

## [1.2.0] - 06-Jun-2025
### Added
- New `getnodedetails` command for formatted node information with raw data option
- Support for schedule management with `get/setschedule` commands
- Comprehensive documentation for all supported features
