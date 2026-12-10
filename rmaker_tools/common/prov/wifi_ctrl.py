# SPDX-FileCopyrightText: 2018-2024 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Protobuf helpers for Wi-Fi control (prov-ctrl) endpoint."""

# The messages, imported as part of this package. A top-level module named
# "proto" is not looked for, and sys.path is left alone.
from ...rmaker_prov import proto
from ..utils.convenience import str_to_bytes


def print_verbose(security_ctx, data: str) -> None:
    if getattr(security_ctx, 'verbose', False):
        print(f'++++ {data} ++++')


def _make_ctrl_payload(msg_type):
    payload = proto.wifi_ctrl_pb2.WiFiCtrlPayload()
    payload.msg = msg_type
    # Set the appropriate oneof field based on message type
    # This makes the message structure explicit and unambiguous
    if msg_type == proto.wifi_ctrl_pb2.TypeCmdCtrlReset:
        payload.cmd_ctrl_reset.CopyFrom(proto.wifi_ctrl_pb2.CmdCtrlReset())
    elif msg_type == proto.wifi_ctrl_pb2.TypeRespCtrlReset:
        payload.resp_ctrl_reset.CopyFrom(proto.wifi_ctrl_pb2.RespCtrlReset())
    elif msg_type == proto.wifi_ctrl_pb2.TypeCmdCtrlReprov:
        payload.cmd_ctrl_reprov.CopyFrom(proto.wifi_ctrl_pb2.CmdCtrlReprov())
    elif msg_type == proto.wifi_ctrl_pb2.TypeRespCtrlReprov:
        payload.resp_ctrl_reprov.CopyFrom(proto.wifi_ctrl_pb2.RespCtrlReprov())
    return payload


def ctrl_reset_request(security_ctx):
    """Build encrypted CmdCtrlReset payload."""
    cmd = _make_ctrl_payload(proto.wifi_ctrl_pb2.TypeCmdCtrlReset)
    enc_cmd = security_ctx.encrypt_data(cmd.SerializeToString())
    print_verbose(security_ctx, f'Client -> Device (CmdCtrlReset): 0x{enc_cmd.hex()}')
    return enc_cmd.decode('latin-1')


def ctrl_reset_response(security_ctx, response_data):
    """Parse response for CmdCtrlReset and raise on failure."""
    dec_resp = security_ctx.decrypt_data(str_to_bytes(response_data))
    resp = proto.wifi_ctrl_pb2.WiFiCtrlPayload()
    resp.ParseFromString(dec_resp)
    print_verbose(security_ctx, f'CtrlReset status: 0x{resp.status}')
    if resp.msg != proto.wifi_ctrl_pb2.TypeRespCtrlReset or resp.status != 0:
        raise RuntimeError('CtrlReset failed')


def ctrl_reprov_request(security_ctx):
    """Build encrypted CmdCtrlReprov payload."""
    cmd = _make_ctrl_payload(proto.wifi_ctrl_pb2.TypeCmdCtrlReprov)
    enc_cmd = security_ctx.encrypt_data(cmd.SerializeToString())
    print_verbose(security_ctx, f'Client -> Device (CmdCtrlReprov): 0x{enc_cmd.hex()}')
    return enc_cmd.decode('latin-1')


def ctrl_reprov_response(security_ctx, response_data):
    """Parse response for CmdCtrlReprov and raise on failure."""
    dec_resp = security_ctx.decrypt_data(str_to_bytes(response_data))
    resp = proto.wifi_ctrl_pb2.WiFiCtrlPayload()
    resp.ParseFromString(dec_resp)
    print_verbose(security_ctx, f'CtrlReprov status: 0x{resp.status}')
    if resp.msg != proto.wifi_ctrl_pb2.TypeRespCtrlReprov or resp.status != 0:
        raise RuntimeError('CtrlReprov failed')
