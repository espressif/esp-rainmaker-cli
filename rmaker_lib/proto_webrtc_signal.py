# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
#
# SPDX-License-Identifier: Apache-2.0

"""
Protobuf helper for WebRTC local signaling messages.
Wraps the generated rmaker_webrtc_signal_pb2 module.
"""

from rmaker_tools.rmaker_local_ctrl import rmaker_webrtc_signal_pb2 as pb

PROTOCOL_VERSION = 1


def build_offer_request(peer_id: str, sdp: str, sdp_type: str = "offer") -> bytes:
    """Build a CmdOffer protobuf message."""
    msg = pb.WebrtcSignalPayload()
    msg.msg = pb.TypeCmdOffer
    msg.version = PROTOCOL_VERSION
    msg.cmd_offer.peer_id = peer_id
    msg.cmd_offer.offer.sdp = sdp
    msg.cmd_offer.offer.type = sdp_type
    return msg.SerializeToString()


def build_poll_request(peer_id: str) -> bytes:
    """Build a CmdPoll protobuf message."""
    msg = pb.WebrtcSignalPayload()
    msg.msg = pb.TypeCmdPoll
    msg.version = PROTOCOL_VERSION
    msg.cmd_poll.peer_id = peer_id
    return msg.SerializeToString()


def build_ice_request(peer_id: str, ice_candidate_json: str) -> bytes:
    """Build a CmdIceCandidate protobuf message.

    ice_candidate_json is the standard WebRTC ICE candidate JSON string:
    {"candidate":"...","sdpMid":"0","sdpMLineIndex":0}
    """
    msg = pb.WebrtcSignalPayload()
    msg.msg = pb.TypeCmdIceCandidate
    msg.version = PROTOCOL_VERSION
    msg.cmd_ice_candidate.peer_id = peer_id
    msg.cmd_ice_candidate.payload = ice_candidate_json
    return msg.SerializeToString()


def parse_response(data: bytes) -> 'pb.WebrtcSignalPayload':
    """Parse a WebrtcSignalPayload protobuf response."""
    msg = pb.WebrtcSignalPayload()
    msg.ParseFromString(data)
    return msg
