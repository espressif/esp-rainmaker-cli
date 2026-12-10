# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
#
# SPDX-License-Identifier: Apache-2.0

import asyncio
import json
import os
import uuid
import time
from typing import Optional

from rmaker_lib import proto_webrtc_signal
from rmaker_tools.rmaker_local_ctrl import rmaker_webrtc_signal_pb2 as pb
from rmaker_tools.common.utils.convenience import str_to_bytes

from rmaker_lib.logger import log

try:
    from aiortc import RTCPeerConnection, RTCSessionDescription, RTCConfiguration
    from aiortc.sdp import candidate_from_sdp
    AIORTC_AVAILABLE = True
except ImportError:
    AIORTC_AVAILABLE = False

# Reuse video handling from kvs_streaming
from rmaker_lib.kvs_streaming import VideoStatistics, is_video_display_available
from rmaker_lib.video_recording import BucketedVideoRecorder

try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False


def _fetch_local_control_info_from_cloud(node_id, session):
    """Fetch the local control info (pop, sec_ver, username) from cloud node params."""
    try:
        from rmaker_lib import node as node_mod
        from rmaker_lib.node_cache import extract_local_control_info
        n = node_mod.Node(node_id, session)
        params = n.get_node_params()
        if params:
            lc_info = extract_local_control_info(params)
            if lc_info and 'pop' in lc_info:
                log.info("Fetched local control PoP from cloud")
                return lc_info
        log.warning("No local control PoP found in node params")
    except Exception as e:
        log.warning(f"Failed to fetch PoP from cloud: {e}")
    return None


# Local control endpoint prefixes. Each has a "<prefix>/session" and a
# "<prefix>/version" endpoint.
EP_PREFIX_NEO = 'rmaker_local_ctrl'      # RainMaker Neo
EP_PREFIX_CLASSIC = 'esp_local_ctrl'     # RainMaker classic (esp_local_ctrl)
EP_PREFIXES = (EP_PREFIX_NEO, EP_PREFIX_CLASSIC)
DEFAULT_SEC2_USERNAME = 'wifiprov'


def parse_version_response(prefix, response):
    """Parse a local control version endpoint response.

    Neo returns {"rmaker_local_ctrl": {"sec_ver": 2, "sec_patch_ver": 1, ...}}.
    Classic returns {"local_ctrl": {...}} or a plain version string.

    :return: dict with the keys found among 'sec_ver' and 'sec_patch_ver'
    """
    if isinstance(response, bytes):
        response = response.decode('utf-8', errors='replace')
    try:
        info = json.loads(response)
    except (TypeError, ValueError):
        return {}
    if not isinstance(info, dict):
        return {}
    body = None
    for key in (prefix, 'local_ctrl', EP_PREFIX_NEO, EP_PREFIX_CLASSIC):
        if isinstance(info.get(key), dict):
            body = info[key]
            break
    if body is None:
        return {}
    result = {}
    for key in ('sec_ver', 'sec_patch_ver'):
        try:
            if key in body:
                result[key] = int(body[key])
        except (TypeError, ValueError):
            pass
    return result


def resolve_security(explicit_sec_ver, device_info, hint_sec_ver):
    """Pick the security version.

    Order: explicit --sec_ver, then the device version endpoint, then the
    cloud local_control_type, then Security 1.
    """
    if explicit_sec_ver is not None:
        return explicit_sec_ver
    if device_info.get('sec_ver') is not None:
        return device_info['sec_ver']
    if hint_sec_ver is not None:
        return hint_sec_ver
    return 1


class LocalSignalingTransport:
    """Handles WebRTC signaling via local control HTTP endpoint."""

    def __init__(self, node_id: str, pop: str = None, port: int = 8080, sec_ver: Optional[int] = None,
                 host: Optional[str] = None, username: Optional[str] = None,
                 ep_prefix: Optional[str] = None, hint_sec_ver: Optional[int] = None):
        """
        :param sec_ver: Security version (0/1/2). None picks it from the device
                        version endpoint, else hint_sec_ver, else 1.
        :param username: SRP6a username for Security 2 (default 'wifiprov').
        :param ep_prefix: 'rmaker_local_ctrl' (Neo) or 'esp_local_ctrl' (classic).
                          None detects it from the version endpoint.
        :param hint_sec_ver: Security version from the node's cloud
                             local_control_type, used when the device does not report one.
        """
        self.node_id = node_id
        self.host = host
        self.pop = pop
        self.port = port
        self.sec_ver = sec_ver
        self.hint_sec_ver = hint_sec_ver
        self.username = username or DEFAULT_SEC2_USERNAME
        self.ep_prefix = ep_prefix
        self._tp = None
        self._sec_ctx = None
        self._session_store = None
        self._session_store_resolved = False

    def _probe_version(self, tp):
        """Find the endpoint prefix and the device's security info.

        Tries the version endpoint of each candidate prefix. Returns
        (prefix, info). prefix is None if no version endpoint answered.
        """
        candidates = (self.ep_prefix,) if self.ep_prefix else EP_PREFIXES
        for prefix in candidates:
            try:
                # protocomm_httpd rejects empty POST bodies. The handler ignores the body.
                response = tp.send_data(f'{prefix}/version', '---')
            except Exception as e:
                log.debug(f"Version probe on {prefix}/version failed: {e}")
                continue
            info = parse_version_response(prefix, response)
            log.info(f"Local control version endpoint {prefix}/version: {info or response!r}")
            return prefix, info
        return None, {}

    async def establish_session(self):
        """Establish a local control security session with the device.

        Tries to resume a cached session first (classic devices only).
        Otherwise it connects, reads the version endpoint and runs the
        Security 0/1/2 handshake.
        """
        from rmaker_tools.rmaker_local_ctrl.esp_rainmaker_ctrl import (
            get_security, get_transport, establish_session
        )
        from rmaker_tools.rmaker_local_ctrl.integration import (
            _try_resume_session, _save_session_state
        )

        # Session resume probes esp_local_ctrl/control, which Neo does not have.
        session_store = self._get_session_store()
        if session_store and self.ep_prefix != EP_PREFIX_NEO:
            tp, sec = await _try_resume_session(
                self.node_id, self.pop or '', 'http', session_store, self.username
            )
            if tp and sec:
                self._tp = tp
                self._sec_ctx = sec
                self.ep_prefix = self.ep_prefix or EP_PREFIX_CLASSIC
                log.info("Resumed cached local control session")
                return

        # Fresh session establishment
        hostname = f"{self.host or self.node_id + '.local'}:{self.port}"
        log.info(f"Discovering device {hostname}...")
        self._tp = await get_transport('http', hostname, timeout=10)
        if not self._tp:
            raise ConnectionError(f"Could not connect to {hostname}")

        prefix, device_info = self._probe_version(self._tp)
        if prefix is None:
            prefix = self.ep_prefix or EP_PREFIX_CLASSIC
            log.info(f"No version endpoint answered, using {prefix}")
        self.ep_prefix = prefix

        sec_ver = resolve_security(self.sec_ver, device_info, self.hint_sec_ver)
        if (self.sec_ver is not None and device_info.get('sec_ver') is not None
                and self.sec_ver != device_info['sec_ver']):
            log.warning(f"--sec_ver {self.sec_ver} differs from the device's sec_ver "
                        f"{device_info['sec_ver']}")
        self.sec_ver = sec_ver
        sec_patch_ver = device_info.get('sec_patch_ver', 0)

        pop = self.pop or ''
        if sec_ver == 2 and not pop:
            raise ValueError("Security 2 needs the PoP as the SRP6a password. Pass --pop.")
        self._sec_ctx = get_security(sec_ver, sec_patch_ver, self.username, pop, pop=pop)
        if self._sec_ctx is None:
            raise ValueError(f"Unsupported security version {sec_ver}")
        if sec_ver == 2:
            log.info(f"Establishing Security2 session on {prefix}/session "
                     f"(username={self.username}, sec_patch_ver={sec_patch_ver})...")
        else:
            log.info(f"Establishing Security{sec_ver} session on {prefix}/session "
                     f"(pop={'***' if pop else 'empty'})...")
        result = await establish_session(self._tp, self._sec_ctx, f'{prefix}/session')
        if not result:
            raise ConnectionError(f"Failed to establish a Security{sec_ver} local control session "
                                  f"with {self.node_id}. Check the PoP and --sec_ver.")
        log.info("Local control session established")

        # Save the session for a future resume. Resume works for classic only.
        if session_store and prefix == EP_PREFIX_CLASSIC:
            _save_session_state(self.node_id, self._tp, self._sec_ctx,
                                'http', sec_ver, pop, session_store)

    def _get_session_store(self):
        """Get SessionStore instance if caching is enabled (cached after first call)."""
        if self._session_store_resolved:
            return self._session_store
        self._session_store_resolved = True
        try:
            from rmaker_lib.node_cache import is_cache_enabled, _get_cache_base_dir
            from rmaker_lib.session_store import SessionStore
            from rmaker_lib import configmanager
            config = configmanager.Config()
            profile_config = config.get_profile_config_for_current()
            if not is_cache_enabled(profile_config):
                return None
            profile_name = config.get_current_profile_name()
            try:
                user_id = config.get_user_id()
            except Exception:
                user_id = 'unknown'
            base_dir = _get_cache_base_dir(profile_config)
            cache_dir = os.path.join(base_dir, profile_name, user_id or 'unknown')
            self._session_store = SessionStore(cache_dir, enabled=True)
        except Exception as e:
            log.debug(f"Could not initialize session store: {e}")
        return self._session_store

    def close(self):
        """Update session offset for future resume and release transport."""
        if self._sec_ctx and self._tp:
            session_store = self._get_session_store()
            if session_store:
                from rmaker_tools.rmaker_local_ctrl.integration import _update_session_offset
                _update_session_offset(self.node_id, self._sec_ctx, session_store)
                log.debug("Updated session offset for future resume")
        self._tp = None
        self._sec_ctx = None

    @staticmethod
    def _extract_messages(pb_messages):
        """Extract SignalingMessage list from a protobuf repeated field into dicts."""
        messages = []
        for m in pb_messages:
            if m.type == pb.TypeAnswer:
                sdp = m.session_desc.sdp if m.HasField('session_desc') else ""
                log.info(f"RX answer SDP ({len(sdp)} bytes):\n{sdp[:200]}")
                messages.append({"type": "answer", "sdp": sdp})
            elif m.type == pb.TypeIceCandidateMsg:
                ice_json = m.ice_candidate_json if m.HasField('ice_candidate_json') else ""
                messages.append({"type": "ice_candidate", "candidate": ice_json})
        if messages:
            log.debug(f"Piggybacked {len(messages)} messages: {[m['type'] for m in messages]}")
        return messages

    def send_offer(self, sdp: str, peer_id: str):
        """Send SDP offer to the device via protobuf."""
        req = proto_webrtc_signal.build_offer_request(peer_id, sdp, "offer")
        resp = self._send_recv_proto(req)
        status = "accepted" if resp.resp_offer.status == pb.Success else "error"
        messages = self._extract_messages(resp.resp_offer.messages)
        log.debug(f"RX offer [{status}]")
        return {"status": status, "peer_id": resp.resp_offer.peer_id, "messages": messages}

    def poll(self, peer_id: str):
        """Poll for messages from the device via protobuf."""
        req = proto_webrtc_signal.build_poll_request(peer_id)
        resp = self._send_recv_proto(req)
        poll_resp = resp.resp_poll

        if poll_resp.status == pb.Pending or len(poll_resp.messages) == 0:
            log.debug("RX [pending]")
            return {"status": "pending"}

        messages = self._extract_messages(poll_resp.messages)
        log.debug(f"RX [ready]: {len(messages)} messages: {[m['type'] for m in messages]}")
        return {"status": "ready", "messages": messages}

    def send_ice_candidate(self, candidate: dict, peer_id: str):
        """Send an ICE candidate to the device via protobuf."""
        ice_json = json.dumps(candidate)
        req = proto_webrtc_signal.build_ice_request(peer_id, ice_json)
        resp = self._send_recv_proto(req)
        status = "ok" if resp.resp_ice_candidate.status == pb.Success else "error"
        messages = self._extract_messages(resp.resp_ice_candidate.messages)
        log.debug(f"RX ice [{status}]")
        return {"status": status, "messages": messages}

    FRAGMENT_SIZE = 2048

    def _send_recv_raw(self, data: bytes) -> bytes:
        """Encrypt, send, receive, decrypt raw bytes via local control."""
        enc_data = self._sec_ctx.encrypt_data(data)
        enc_str = enc_data.decode('latin-1')
        enc_response = self._tp.send_data('webrtc_signal', enc_str)
        if not enc_response:
            raise RuntimeError("Empty response from device")
        return self._sec_ctx.decrypt_data(str_to_bytes(enc_response))

    def _send_recv_proto(self, request_bytes: bytes):
        """Send a protobuf message with automatic fragmentation and reassembly."""
        if len(request_bytes) <= self.FRAGMENT_SIZE:
            # Fits in one message — send directly
            log.debug(f"TX proto: {len(request_bytes)} bytes")
            response_data = self._send_recv_raw(request_bytes)
        else:
            # Fragment the request
            log.debug(f"TX proto: {len(request_bytes)} bytes (fragmenting)")
            offset = 0
            while offset < len(request_bytes):
                chunk_len = min(self.FRAGMENT_SIZE, len(request_bytes) - offset)
                frag_msg = pb.WebrtcSignalPayload()
                frag_msg.version = 1
                frag_msg.fragment.offset = offset
                frag_msg.fragment.total_len = len(request_bytes)
                frag_msg.fragment.data = request_bytes[offset:offset + chunk_len]
                frag_bytes = frag_msg.SerializeToString()
                log.debug(f"TX fragment: offset={offset}, chunk={chunk_len}, total={len(request_bytes)}")
                response_data = self._send_recv_raw(frag_bytes)
                # Parse ack to check progress
                ack = proto_webrtc_signal.parse_response(response_data)
                offset += chunk_len
            # After last fragment, the response_data contains the actual response
            # (device processes the reassembled message and returns the result)

        # Parse response and handle outbound fragmentation (device sending large response)
        resp = proto_webrtc_signal.parse_response(response_data)
        if resp.HasField('fragment') and resp.fragment.total_len > 0 and resp.fragment.data:
            # Response is fragmented — reassemble
            total_len = resp.fragment.total_len
            reassembly_buf = bytearray(total_len)
            offset = resp.fragment.offset
            chunk = resp.fragment.data
            reassembly_buf[offset:offset + len(chunk)] = chunk
            received = offset + len(chunk)
            log.debug(f"RX fragment: offset={offset}, chunk={len(chunk)}, total={total_len}")

            while received < total_len:
                # Request next fragment
                frag_req = pb.WebrtcSignalPayload()
                frag_req.version = 1
                frag_req.fragment.offset = received
                frag_req.fragment.total_len = total_len
                frag_bytes = frag_req.SerializeToString()
                response_data = self._send_recv_raw(frag_bytes)
                resp = proto_webrtc_signal.parse_response(response_data)
                if resp.HasField('fragment') and resp.fragment.data:
                    chunk = resp.fragment.data
                    offset = resp.fragment.offset
                    reassembly_buf[offset:offset + len(chunk)] = chunk
                    received = offset + len(chunk)
                    log.debug(f"RX fragment: offset={offset}, chunk={len(chunk)}, total={total_len}")
                else:
                    raise RuntimeError(f"Expected fragment at offset {received}, got unexpected response")

            log.debug(f"Reassembly complete: {total_len} bytes")
            resp = proto_webrtc_signal.parse_response(bytes(reassembly_buf))

        return resp


async def start_local_streaming(node_id: str,
                                 pop: str = None,
                                 show_video: Optional[bool] = None,
                                 save_path: Optional[str] = None,
                                 duration: Optional[int] = None,
                                 stats_only: bool = False,
                                 port: int = 8080,
                                 host: Optional[str] = None,
                                 sec_ver: Optional[int] = None,
                                 username: Optional[str] = None,
                                 ep_prefix: Optional[str] = None,
                                 hint_sec_ver: Optional[int] = None):
    """
    Stream video from a camera device using local signaling.

    Uses the local control HTTP endpoint for WebRTC signaling,
    then aiortc for the peer connection (same as KVS streaming).
    """
    if not AIORTC_AVAILABLE:
        raise ImportError('aiortc is required for local streaming. Install with: pip install "esp-rainmaker-cli[stream]"')

    # Determine video display mode
    if stats_only:
        show_video = False
    elif show_video is None:
        show_video = is_video_display_available()

    stats = VideoStatistics()

    # 1. Establish local control session
    transport = LocalSignalingTransport(node_id, pop=pop, port=port, host=host,
                                        sec_ver=sec_ver, username=username,
                                        ep_prefix=ep_prefix, hint_sec_ver=hint_sec_ver)
    await transport.establish_session()

    # Close the peer connection and the transport on every exit.
    # transport.close() saves the session offset that a later resume needs.
    pc = None
    try:
        # 2. Create RTCPeerConnection with NO ICE servers (LAN-only, host candidates)
        pc = RTCPeerConnection(configuration=RTCConfiguration(iceServers=[]))
        await _negotiate_and_stream(transport, pc, node_id, show_video, save_path, duration, stats)
    finally:
        try:
            if pc is not None:
                await pc.close()
        finally:
            transport.close()
            print("Connection closed")


async def _negotiate_and_stream(transport, pc, node_id, show_video, save_path, duration, stats):
    """Signal over the local control transport, then stream video from pc.

    Raises ConnectionError when the WebRTC connection fails, has no video
    track, or delivers no frames. The caller can then fall back to cloud.
    """
    # 3. Add transceivers - full codec list, same as KVS signaling path.
    pc.addTransceiver("video", direction="recvonly")
    pc.addTransceiver("audio", direction="recvonly")

    @pc.on("track")
    def on_track(track):
        if track.kind == "video":
            log.info("Received video track from device")

    @pc.on("connectionstatechange")
    def on_connection_state_change():
        log.info(f"Connection state: {pc.connectionState}")
        if pc.connectionState in ("failed", "closed"):
            log.warning(f"Connection ended: {pc.connectionState} (ICE: {pc.iceConnectionState})")

    @pc.on("iceconnectionstatechange")
    def on_ice_connection_state_change():
        log.info(f"ICE connection state: {pc.iceConnectionState}")
        if pc.iceConnectionState in ("failed", "closed", "disconnected"):
            # Log selected ICE candidate pair info
            for recv in pc.getReceivers():
                if recv.track:
                    log.warning(f"  receiver track: kind={recv.track.kind}, state={recv.track.readyState}")

    @pc.on("signalingstatechange")
    def on_signaling_state_change():
        log.info(f"Signaling state: {pc.signalingState}")

    # 4. Create offer with trickle ICE
    offer = await pc.createOffer()

    # Prepare wire SDP with two interop fixes (same as KVS streaming path):
    # 1. Add a=ice-options:trickle (aiortc supports it but doesn't advertise)
    # 2. Unify ice-ufrag/pwd for BUNDLE (aiortc uses per-m-line, KVS uses single)
    # These are applied to the wire SDP only, not to setLocalDescription.
    await pc.setLocalDescription(offer)

    # Use the ORIGINAL offer SDP (before ICE gathering adds candidates/ports).
    # This matches KVS signaling which sends the offer immediately with port=9,
    # IP=0.0.0.0, and no candidates embedded. Candidates are sent separately.
    wire_sdp = offer.sdp
    lines = wire_sdp.split('\r\n') if '\r\n' in wire_sdp else wire_sdp.split('\n')
    sep = '\r\n' if '\r\n' in wire_sdp else '\n'

    # Collect first ice-ufrag/pwd for unification
    first_ufrag = first_pwd = None
    for line in lines:
        if line.startswith('a=ice-ufrag:') and first_ufrag is None:
            first_ufrag = line
        elif line.startswith('a=ice-pwd:') and first_pwd is None:
            first_pwd = line
            break

    has_trickle = any('ice-options:trickle' in l for l in lines)
    fixed = []
    for line in lines:
        if first_ufrag and line.startswith('a=ice-ufrag:'):
            fixed.append(first_ufrag)
            continue
        if first_pwd and line.startswith('a=ice-pwd:'):
            fixed.append(first_pwd)
            continue
        # Strip non-sha-256 fingerprints (KVS SDK only verifies sha-256)
        if line.startswith('a=fingerprint:sha-384') or line.startswith('a=fingerprint:sha-512'):
            continue
        fixed.append(line)
        if not has_trickle and line.startswith('t='):
            fixed.append('a=ice-options:trickle')
            has_trickle = True

    wire_sdp = sep.join(fixed)
    log.info(f"LOCAL OFFER SDP ({len(wire_sdp)} bytes):\n{wire_sdp}")
    # Also log the JSON that the device will construct for KVS SDK comparison
    # Device does: json_object_set_string("sdp", offer_sdp) → serialize
    # KVS does: json.dumps({"sdp": sdp, "type": "offer"})
    kvs_format_json = json.dumps({"sdp": wire_sdp, "type": "offer"})
    log.info(f"LOCAL OFFER as KVS-format JSON ({len(kvs_format_json)} bytes):\n{kvs_format_json[:500]}")

    peer_id = f"local-cli-{uuid.uuid4().hex[:8]}"

    # Unified handler for signaling messages (answer + ICE) from any response
    answer_set = False
    # Buffer for piggybacked messages from sync callbacks that can't await
    _pending_messages = []

    async def process_signaling_messages(messages):
        """Process piggybacked signaling messages from any response."""
        nonlocal answer_set
        if not messages:
            return
        for msg in messages:
            msg_type = msg.get("type", "")
            if msg_type == "answer" and not answer_set:
                sdp_payload = msg.get("sdp", "")
                log.info(f"LOCAL ANSWER SDP ({len(sdp_payload)} bytes):\n{sdp_payload}")
                answer = RTCSessionDescription(sdp=sdp_payload, type="answer")
                await pc.setRemoteDescription(answer)
                answer_set = True
            elif msg_type == "ice_candidate":
                candidate_data = msg.get("candidate", {})
                if isinstance(candidate_data, str):
                    try:
                        candidate_data = json.loads(candidate_data)
                    except json.JSONDecodeError:
                        pass
                if isinstance(candidate_data, dict):
                    cand_str = candidate_data.get("candidate", "")
                    if cand_str:
                        try:
                            candidate = candidate_from_sdp(cand_str)
                            candidate.sdpMid = candidate_data.get("sdpMid", "0")
                            candidate.sdpMLineIndex = candidate_data.get("sdpMLineIndex", 0)
                            await pc.addIceCandidate(candidate)
                            log.debug(f"Added remote ICE candidate: {cand_str[:60]}...")
                        except Exception as e:
                            log.warning(f"Failed to add ICE candidate: {e}")

    # 5. Send offer to device — process any piggybacked messages in response
    resp = transport.send_offer(wire_sdp, peer_id)
    if resp.get("status") != "accepted":
        raise RuntimeError(f"Offer not accepted: {resp}")
    log.info("Offer accepted by device")
    await process_signaling_messages(resp.get("messages", []))

    # 6. Send local ICE candidates as they're gathered — process piggybacked messages
    @pc.on("icecandidate")
    def on_ice_candidate(candidate):
        if candidate:
            resp = transport.send_ice_candidate({
                "candidate": candidate.candidate,
                "sdpMid": candidate.sdpMid,
                "sdpMLineIndex": candidate.sdpMLineIndex,
            }, peer_id)
            log.debug(f"Sent ICE candidate: {candidate.candidate[:60]}...")
            # Can't await in sync callback — buffer for poll loop to process
            msgs = resp.get("messages", [])
            if msgs:
                _pending_messages.extend(msgs)

    # Also send any candidates already in the local description
    if pc.localDescription:
        for line in pc.localDescription.sdp.split('\n'):
            line = line.strip()
            if line.startswith('a=candidate:'):
                resp = transport.send_ice_candidate({
                    "candidate": line[2:],  # strip "a="
                    "sdpMid": "0",
                    "sdpMLineIndex": 0,
                }, peer_id)
                await process_signaling_messages(resp.get("messages", []))

    # 7. Poll for remaining messages (answer/ICE if not already received via piggyback)
    poll_start = time.time()
    while (time.time() - poll_start) < 30:
        await asyncio.sleep(0.3)  # Must be async to let aiortc process STUN/ICE

        # Process any piggybacked messages buffered by sync callbacks
        if _pending_messages:
            pending = list(_pending_messages)
            _pending_messages.clear()
            await process_signaling_messages(pending)

        # Stop polling once connected
        if pc.connectionState == "connected":
            log.info("Poll loop: connection established, stopping polls")
            break

        resp = transport.poll(peer_id)
        messages = resp.get("messages", [])
        status = resp.get("status", "")

        if status == "pending" or not messages:
            continue

        await process_signaling_messages(messages)

    if not answer_set:
        raise RuntimeError("No answer received within timeout")

    # 8. Wait for connection
    log.info("Waiting for WebRTC connection...")
    start_time = time.time()
    while pc.connectionState not in ("connected", "failed", "closed"):
        if time.time() - start_time > 30:
            raise ConnectionError(f"WebRTC connection timed out after 30s (state: {pc.connectionState})")
        await asyncio.sleep(0.1)

    if pc.connectionState != "connected":
        raise ConnectionError(f"WebRTC connection failed (state: {pc.connectionState})")

    print(f"Connected to {node_id} via local signaling!")

    # 9. Get the actual remote video track from receivers
    remote_video = None
    for receiver in pc.getReceivers():
        if receiver.track and receiver.track.kind == "video":
            remote_video = receiver.track
            break

    if not remote_video:
        raise ConnectionError("No remote video track from the device")

    log.info(f"Reading frames from remote track (kind={remote_video.kind}, state={remote_video.readyState})")

    # 10. Stream video
    recorder = None
    last_stats_time = time.time()
    first_frame_received = False
    consecutive_timeouts = 0
    max_consecutive_timeouts = 6  # 6 * 5s = 30s with no frames
    try:
        # Duration is measured from the first frame (not connection) so --duration N
        # yields N seconds of actual video.
        stream_start = None
        while pc.connectionState == "connected":
            # Check duration limit
            if duration and stream_start and (time.time() - stream_start) >= duration:
                print(f"\nDuration limit ({duration}s) reached")
                break

            try:
                frame = await asyncio.wait_for(remote_video.recv(), timeout=5.0)
            except asyncio.TimeoutError:
                consecutive_timeouts += 1
                if not first_frame_received and consecutive_timeouts >= max_consecutive_timeouts:
                    raise ConnectionError(f"No video frames received within {max_consecutive_timeouts * 5}s. "
                                          "The device may not be streaming.")
                elif first_frame_received and consecutive_timeouts >= max_consecutive_timeouts:
                    print(f"\nWarning: No video frames for {max_consecutive_timeouts * 5}s. "
                          "The device may have disconnected.")
                    break
                log.debug("No frame received in 5s")
                continue
            except (ConnectionError, OSError) as e:
                print(f"\nConnection lost: {e}")
                break
            except Exception as e:
                error_name = type(e).__name__
                if 'MediaStreamError' in error_name:
                    print(f"\nMedia stream ended unexpectedly. The device may be rebooting.")
                    break
                if pc.connectionState != "connected":
                    break
                log.error(f"Frame recv error: {e}")
                continue

            consecutive_timeouts = 0
            now = time.time()
            if not first_frame_received:
                first_frame_received = True
                stream_start = now  # anchor duration + recording at the first frame

            # Update stats
            resolution = None
            if hasattr(frame, 'width') and hasattr(frame, 'height'):
                resolution = (frame.width, frame.height)
            stats.update_frame(resolution=resolution, codec="H264")

            # Decode once, reuse for both saving and display
            img = None
            if (save_path or show_video) and CV2_AVAILABLE:
                try:
                    img = frame.to_ndarray(format="bgr24")
                except Exception as e:
                    log.warning(f"Frame decode error: {e}")

            # Save frame if recording (bucketed resampler -> correct wall-clock duration)
            if save_path and img is not None:
                try:
                    if recorder is None:
                        recorder = BucketedVideoRecorder(save_path)
                    recorder.add_frame(img, now)
                except Exception as e:
                    log.warning(f"Error saving frame: {e}")

            # Display video if enabled
            if show_video and img is not None:
                try:
                    h, w = img.shape[:2]
                    img_small = cv2.resize(img, (w // 2, h // 2))
                    cv2.imshow('ESP RainMaker Camera (Local)', img_small)
                    key = cv2.waitKey(10) & 0xFF
                    if key == ord('q') or key == 27:
                        break
                except Exception:
                    show_video = False

            # Print stats and update RTP counters every 2s
            now = time.time()
            if now - last_stats_time >= 2.0:
                for recv in pc.getReceivers():
                    if recv.track and recv.track.kind == "video":
                        try:
                            rtp_stats = await recv.getStats()
                            for s in rtp_stats.values():
                                if hasattr(s, 'packetsReceived'):
                                    stats.update_rtp_stats(s.packetsReceived, getattr(s, 'packetsLost', 0))
                        except Exception:
                            pass
                        break
                print(stats.get_stats_string(), flush=True)
                last_stats_time = now

    except KeyboardInterrupt:
        print("\nStream interrupted by user")
    finally:
        if recorder:
            recorder.close()
        if stats.frames_received > 0:
            print(f"\nFinal: {stats.get_stats_string()}")
        if show_video and CV2_AVAILABLE:
            cv2.destroyAllWindows()
