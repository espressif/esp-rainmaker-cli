# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
#
# SPDX-License-Identifier: Apache-2.0

"""Filtered reads and fragmented writes over BLE provisioning local control."""

import json
import sys

try:
    from . import esp_rmaker_prov_local_ctrl_pb2 as local_ctrl_pb2
    from ..common.security.security0 import Security0
except ImportError:
    import esp_rmaker_prov_local_ctrl_pb2 as local_ctrl_pb2
    from security.security0 import Security0

SET_FRAG_CAP = 'set_frag'
DATA_FRAGMENT_SIZE = 200
PARAM_FILTER_MAX_JSON_LEN = 384
PARAM_FILTER_MAX_DEVICES = 8
PARAM_FILTER_MAX_PARAMS = 16
PARAM_FILTER_MAX_NAME_LEN = 32


def prepare_params_filter(value):
    """Validate the filter and return its compact JSON representation."""
    if isinstance(value, (str, bytes, bytearray)):
        value = json.loads(value)
    if not isinstance(value, dict) or not isinstance(value.get('params'), dict):
        raise ValueError('filter JSON must be {"params":{"Light":["Power"],"Schedule":true}}')
    devices = value['params']
    if not 1 <= len(devices) <= PARAM_FILTER_MAX_DEVICES:
        raise ValueError(f'params must select 1..{PARAM_FILTER_MAX_DEVICES} devices or services')
    for name, selection in devices.items():
        _validate_name(name)
        if selection is True:
            continue
        if not isinstance(selection, list) or not 1 <= len(selection) <= PARAM_FILTER_MAX_PARAMS:
            raise ValueError(f'each device selection must be true or a list of '
                             f'1..{PARAM_FILTER_MAX_PARAMS} parameter names')
        for name in selection:
            _validate_name(name)
    compact = json.dumps({'params': devices}, ensure_ascii=False, separators=(',', ':'))
    if len(compact.encode('utf-8')) > PARAM_FILTER_MAX_JSON_LEN:
        raise ValueError(f'ParamsFilter must be at most {PARAM_FILTER_MAX_JSON_LEN} bytes for one BLE write')
    return compact


def _validate_name(name):
    if (not isinstance(name, str) or '\0' in name or
            not 1 <= len(name.encode('utf-8')) <= PARAM_FILTER_MAX_NAME_LEN):
        raise ValueError(f'names must be 1..{PARAM_FILTER_MAX_NAME_LEN} UTF-8 bytes without NUL')


def warn_if_unfiltered(response, params_filter, signed=False):
    """Check the response shape without modifying the device's output."""
    if not isinstance(response, dict):
        return
    if signed and 'node_payload' in response and 'signature' in response:
        payload = response['node_payload']
        try:
            if isinstance(payload, str):
                payload = json.loads(payload)
        except ValueError:
            return
        response = payload.get('data') if isinstance(payload, dict) else None
        if not isinstance(response, dict):
            return
    devices = json.loads(params_filter)['params']
    for name, params in response.items():
        selection = devices.get(name)
        if selection is None or (selection is not True and isinstance(params, dict) and
                                 any(param not in selection for param in params)):
            print('Note: device returned params outside --filter '
                  '(firmware may ignore ParamsFilter).', file=sys.stderr)
            return


def caps_from_version(version_response):
    """Return rmaker_extra.cap from a proto-ver body."""
    info = json.loads(version_response)
    caps = info.get('rmaker_extra', {}).get('cap', [])
    if isinstance(caps, str):
        return [caps]
    return caps if isinstance(caps, list) else []


def endpoint_available(transport, name):
    return name in (getattr(transport, 'name_uuid_lookup', None) or {})


def _error_result(message, received=0, device_status=None):
    result = {'status': 'error', 'message': message, 'received': received}
    if device_status is not None:
        result['device_status'] = device_status
    return result


async def set_params_fragmented(transport, security_ctx, new_params, frag_size):
    """Send CmdSetData fragments and use the device's MaxLen for the size limit."""
    received = 0
    try:
        if not isinstance(new_params, (str, bytes, bytearray)):
            new_params = json.dumps(new_params, separators=(',', ':'))
        body = new_params.encode('utf-8') if isinstance(new_params, str) else bytes(new_params)
        total = len(body)
        if not total:
            return _error_result('set_params JSON must not be empty')
        chunk_size = int(frag_size)
        if chunk_size < 1:
            return _error_result('frag size must be at least 1')
        if chunk_size > DATA_FRAGMENT_SIZE:
            print(f'set_params fragment chunk size {chunk_size} exceeds {DATA_FRAGMENT_SIZE}; '
                  f'using {DATA_FRAGMENT_SIZE}')
            chunk_size = DATA_FRAGMENT_SIZE
        print(f'Using set_params fragments: {total} bytes, {chunk_size}-byte chunks')

        secure = security_ctx is not None and not isinstance(security_ctx, Security0)
        while received < total:
            chunk = body[received:received + chunk_size]
            request = local_ctrl_pb2.RMakerLocalCtrlPayload(msg=local_ctrl_pb2.TypeCmdSetData)
            request.cmdSetData.Buf.CopyFrom(local_ctrl_pb2.PayloadBuf(
                Offset=received, Payload=chunk, TotalLen=total))
            wire = request.SerializeToString()
            if secure:
                wire = security_ctx.encrypt_data(wire)
            if isinstance(wire, bytes):
                wire = wire.decode('latin-1')
            response = await transport.send_data('set_params', wire)
            if not response:
                return _error_result('No response from set_params (fragmented)')
            if isinstance(response, str):
                response = response.encode('latin-1')
            if secure:
                response = security_ctx.decrypt_data(response)
            reply = local_ctrl_pb2.RMakerLocalCtrlPayload.FromString(response)
            if reply.msg != local_ctrl_pb2.TypeRespSetData or not reply.HasField('respSetData'):
                return _error_result('Expected RespSetData from device')
            resp = reply.respSetData
            if resp.MaxLen and total > resp.MaxLen:
                return _error_result(f'JSON length {total} exceeds device MaxLen {resp.MaxLen}')
            if resp.Status != local_ctrl_pb2.Success:
                try:
                    status = local_ctrl_pb2.RMakerLocalCtrlStatus.Name(resp.Status)
                except ValueError:
                    status = str(resp.Status)
                return _error_result(f'Device rejected set_params fragment ({status})',
                                     resp.Received, status)
            expected = received + len(chunk)
            if resp.Received != expected:
                return _error_result(f'set_params received {resp.Received}, expected {expected}',
                                     resp.Received)
            received = resp.Received
        return {'status': 'success', 'received': received, 'total': total}
    except Exception as exc:
        return _error_result(f'Error in set_params fragmentation: {exc}', received)
