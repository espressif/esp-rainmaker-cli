# Video Streaming

## Overview

The `stream` command lets you view a live video feed from an ESP RainMaker camera device using WebRTC. Two signaling modes are supported:

- **Cloud (default)** — Signaling through AWS Kinesis Video Streams (KVS), the same mechanism used by the ESP RainMaker phone app.
- **Local** — Signaling over the local network via the device's local control HTTP endpoint. No cloud roundtrip; lower latency on LAN.

The CLI acts as a WebRTC **viewer** — it negotiates a peer connection via the chosen signaling path and renders the incoming video track.

## Prerequisites

Install the optional video streaming dependencies:

```bash
pip install aiortc opencv-python numpy
```

- `aiortc` — WebRTC peer connection and media handling
- `opencv-python` — Video display window (optional if using `--stats-only`)
- `numpy` — Required by opencv

The base dependencies `boto3` and `websockets` are installed automatically with the CLI.

## Command Syntax

```bash
esp-rainmaker-cli stream <nodeid> [options]
```

### Required Arguments

- `<nodeid>` — Node ID of the camera device.

### Optional Arguments

| Flag | Description |
|------|-------------|
| `--output`, `-o` `<path>` | Save video to an MP4 file |
| `--region` `<region>` | Override the AWS region for KVS (cloud mode only) |
| `--duration` `<seconds>` | Stop the stream after N seconds |
| `--stats-only` | Print RTP statistics (FPS, bitrate, packet loss) without opening a video window |
| `--local` | Use local signaling over LAN instead of KVS cloud |
| `--auto` | Try local signaling first, fall back to cloud on failure |
| `--pop` `<string>` | Proof of Possession for local control (auto-fetched from cloud if omitted) |
| `--profile` `<name>` | Use a specific CLI profile |

The local control option `--pop` needs `--local` or `--auto`. The command stops with an error otherwise.

## Examples

### Basic video stream

```bash
esp-rainmaker-cli stream ABC123node
```

Opens a video window showing the live feed. Press **q** or **Esc** to close.

### Save to file

```bash
esp-rainmaker-cli stream ABC123node --output recording.mp4
```

### Monitor statistics without video

```bash
esp-rainmaker-cli stream ABC123node --stats-only
```

Prints periodic stats (FPS, bitrate, resolution, packet loss) to the terminal. Useful for headless environments or bandwidth testing.

### Timed recording

```bash
esp-rainmaker-cli stream ABC123node --output clip.mp4 --duration 30
```

Records 30 seconds of video and exits automatically.

### Using a different profile

```bash
esp-rainmaker-cli stream ABC123node --profile staging
```

### Local signaling (LAN)

```bash
esp-rainmaker-cli stream ABC123node --local
```

Connects directly to the device over the local network. The PoP is fetched automatically from the cloud; pass `--pop` to skip that lookup.

### Local with cloud fallback

```bash
esp-rainmaker-cli stream ABC123node --auto
```

Tries local signaling first. It falls back to KVS cloud signaling if local signaling fails. This covers an unreachable device, an mDNS timeout, a failed session, a WebRTC connection that fails or times out, and a stream with no video.

### Local with explicit PoP

```bash
esp-rainmaker-cli stream ABC123node --local --pop abcd1234
```

## How It Works

### Cloud mode (default)

1. The CLI fetches the device's node parameters to find the KVS channel name.
2. Temporary AWS credentials are obtained via the RainMaker `assume_role` API.
3. A SigV4-signed WebSocket connection is opened to the KVS signaling channel.
4. The CLI creates a WebRTC offer, sends it through the signaling channel, and receives the device's answer.
5. ICE candidates are exchanged (trickle ICE) to establish a direct media path.
6. The incoming video track is rendered via OpenCV and/or saved to file.

### Local mode (`--local`)

1. The CLI discovers the device via mDNS (`<nodeid>.local`) and establishes a Security1 session using the PoP.
2. A WebRTC offer is sent to the device's `webrtc_signal` local control endpoint using protobuf encoding.
3. The CLI polls the device for the SDP answer and ICE candidates.
4. Once the peer connection is established, the video track is rendered the same way as cloud mode.

Session credentials are cached locally so subsequent connections skip the mDNS discovery and Security1 handshake.

## Troubleshooting

### "Channel parameter not found"

The device does not advertise a KVS channel in its parameters. Ensure the firmware has video streaming enabled and the device is online.

### No video window appears

- Verify `opencv-python` is installed: `python -c "import cv2; print(cv2.__version__)"`
- On headless systems, use `--stats-only` or `--output` instead.

### Connection timeout / ICE failure

- Ensure the device is online and streaming.
- Check that your network allows outbound UDP traffic (STUN/TURN ports).
- Try `--region` if the default region does not match the device's KVS channel region.

### Local mode: "Could not connect" or mDNS timeout

- Ensure the device and CLI are on the same LAN/subnet.
- Verify mDNS is working: `ping <nodeid>.local`
- If PoP auto-fetch fails, pass it explicitly with `--pop`.

### Debug logging

Use the `--debug` flag for detailed connection logs:

```bash
esp-rainmaker-cli stream ABC123node --debug
```
