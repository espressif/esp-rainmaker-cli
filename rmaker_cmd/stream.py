# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
#
# SPDX-License-Identifier: Apache-2.0

import asyncio
from rmaker_lib import node
from rmaker_lib.logger import log
from rmaker_lib.profile_utils import get_session_with_profile


def extract_channel_parameter(node_details):
    """
    Extract channel parameter from node details.

    :param node_details: Node details dictionary
    :type node_details: dict

    :return: Channel name/ARN or None
    :rtype: str | None
    """
    try:
        # Try to get from params
        params = node_details.get('params', {})

        # Look for channel parameter in device params
        # Channel parameter is typically in camera device params
        for device_name, device_params in params.items():
            if isinstance(device_params, dict):
                # Check common channel parameter names
                channel_names = ['Channel', 'channel', 'channel_name', 'ChannelName',
                               'kvs_channel', 'KVSChannel', 'channel_arn', 'ChannelARN']

                for channel_key in channel_names:
                    if channel_key in device_params:
                        channel_value = device_params[channel_key]
                        if channel_value:
                            log.info(f"Found channel parameter '{channel_key}': {channel_value}")
                            return channel_value

        # Try to get from config
        config = node_details.get('config', {})
        devices = config.get('devices', [])

        for device in devices:
            device_name = device.get('name', '')
            device_params = device.get('params', [])

            # Look for channel parameter in device config
            for param_config in device_params:
                param_name = param_config.get('name', '')

                # Check if this is a channel parameter
                if 'channel' in param_name.lower():
                    # Get the actual value from params
                    if device_name in params:
                        device_param_values = params[device_name]
                        if isinstance(device_param_values, dict) and param_name in device_param_values:
                            channel_value = device_param_values[param_name]
                            if channel_value:
                                log.info(f"Found channel parameter from config: {channel_value}")
                                return channel_value

        log.warning("Channel parameter not found in node details")
        return None

    except Exception as e:
        log.error(f"Error extracting channel parameter: {e}")
        return None


def _stream_via_kvs(vars, node_id, save_path, duration, stats_only, region_override):
    """Stream video using KVS cloud signaling."""
    from rmaker_lib.aws_credentials import get_video_streaming_credentials
    from rmaker_lib.kvs_streaming import start_kvs_streaming

    s = get_session_with_profile(vars or {})

    # Get node details to extract channel parameter
    log.info(f"Fetching node details for {node_id}...")
    node_obj = node.Node(node_id, s)
    node_params = node_obj.get_node_params()
    node_config = node_obj.get_node_config()

    node_details = {
        'params': node_params,
        'config': node_config
    }

    channel_name = extract_channel_parameter(node_details)
    if not channel_name:
        print("Error: Channel parameter not found in device configuration.")
        print("Please ensure the device is a camera device with video streaming enabled.")
        return

    log.info(f"Channel parameter: {channel_name}")

    # Get AWS credentials
    log.info("Requesting AWS credentials for video streaming...")
    aws_creds = get_video_streaming_credentials(s, node_id, channel_name)

    if region_override:
        aws_creds.region = region_override

    channel_arn = channel_name

    print(f"\nStarting video stream from node {node_id} (KVS cloud signaling)...")
    print(f"Channel: {channel_arn}")
    if save_path:
        print(f"Saving video to: {save_path}")
    if stats_only:
        print("Statistics mode enabled")
    print()

    show_video_param = False if stats_only else None

    asyncio.run(start_kvs_streaming(
        credentials=aws_creds,
        channel_arn=channel_arn,
        show_video=show_video_param,
        save_path=save_path,
        duration=duration,
        stats_only=stats_only
    ))

    # Post-stream summary for saved video
    if save_path:
        import os
        if os.path.isfile(save_path) and os.path.getsize(save_path) > 0:
            size_mb = os.path.getsize(save_path) / (1024 * 1024)
            print(f"Video saved: {save_path} ({size_mb:.1f} MB)")
        else:
            print(f"Warning: Video file was not saved. No frames were received or recording failed.")


def _cached_local_control_info(vars, node_id):
    """Return the cached local control info (pop, sec_ver, username) for node_id, if any."""
    try:
        from rmaker_cmd.node import _get_cache_objects
        node_cache, _ = _get_cache_objects(vars or {})
        if node_cache:
            return node_cache.get_local_control_info(node_id) or {}
    except Exception as e:
        log.debug(f"Local control info cache lookup failed: {e}")
    return {}


def _stream_via_local(vars, node_id, save_path, duration, stats_only, pop=None, port=None, host=None,
                      sec_ver=None, username=None, ep_prefix=None):
    """Stream video using local signaling over local control."""
    from rmaker_lib.local_streaming import start_local_streaming

    # Security hints from the node's cloud params (local_control_type and
    # local_control_username). The device version endpoint takes precedence
    # over hint_sec_ver. Explicit sec_ver and username take precedence over both.
    lc_info = _cached_local_control_info(vars, node_id)
    hint_sec_ver = lc_info.get('sec_ver')
    hint_username = lc_info.get('username')

    # Resolve PoP using cache hierarchy: capability cache → local_control_info cache → cloud API
    if not pop:
        try:
            from rmaker_cmd.node import _get_cache_objects, _build_local_options_with_cache
            node_cache, session_store = _get_cache_objects(vars or {})
            local_opts = _build_local_options_with_cache(
                {**(vars or {}), 'nodeid': node_id},
                node_cache=node_cache, session_store=session_store
            )
            if local_opts:
                pop = local_opts.get('pop', '')
                if port is None:
                    port = local_opts.get('port')
                if pop:
                    log.info(f"Resolved PoP for {node_id} (cache or cloud)")
            # The lookup above may have filled the cache from cloud params.
            lc_info = _cached_local_control_info(vars, node_id)
            hint_sec_ver = lc_info.get('sec_ver', hint_sec_ver)
            hint_username = lc_info.get('username', hint_username)
        except Exception as e:
            log.debug(f"Cache-based PoP resolution failed: {e}")

    # Fallback: fetch PoP directly from cloud if still missing
    if not pop:
        try:
            from rmaker_lib.local_streaming import _fetch_local_control_info_from_cloud
            s = get_session_with_profile(vars or {})
            cloud_info = _fetch_local_control_info_from_cloud(node_id, s) or {}
            pop = cloud_info.get('pop')
            hint_sec_ver = cloud_info.get('sec_ver', hint_sec_ver)
            hint_username = cloud_info.get('username', hint_username)
        except Exception as e:
            log.warning(f"Could not auto-fetch PoP: {e}")

    print(f"\nStarting video stream from node {node_id} (local signaling)...")
    if save_path:
        print(f"Saving video to: {save_path}")
    if stats_only:
        print("Statistics mode enabled")
    print()

    show_video_param = False if stats_only else None

    asyncio.run(start_local_streaming(
        node_id=node_id,
        pop=pop,
        show_video=show_video_param,
        save_path=save_path,
        duration=duration,
        stats_only=stats_only,
        port=port or 8080,
        host=host,
        sec_ver=sec_ver,
        username=username or hint_username,
        ep_prefix=ep_prefix,
        hint_sec_ver=hint_sec_ver,
    ))

    # Post-stream summary for saved video
    if save_path:
        import os
        if os.path.isfile(save_path) and os.path.getsize(save_path) > 0:
            size_mb = os.path.getsize(save_path) / (1024 * 1024)
            print(f"Video saved: {save_path} ({size_mb:.1f} MB)")
        else:
            print(f"Warning: Video file was not saved. No frames were received or recording failed.")


def stream_video(vars=None):
    """
    Stream video from a camera device using WebRTC.

    Supports two signaling modes:
    - Cloud (default): Uses KVS signaling via AWS
    - Local (--local): Uses local control HTTP for signaling on LAN
    - Auto (--auto): Tries local first, falls back to cloud

    :param vars: Parameters dict from argparse
    :type vars: dict | None
    """
    if not vars or 'nodeid' not in vars:
        print("Error: Node ID is required.")
        print("Usage: esp-rainmaker-cli stream <nodeid> [options]")
        return

    node_id = vars['nodeid']
    save_path = vars.get('output') or vars.get('save')
    region_override = vars.get('region')
    duration = vars.get('duration')
    stats_only = vars.get('stats_only', False)
    use_local = vars.get('local', False)
    use_auto = vars.get('auto', False)
    pop = vars.get('pop')

    # Local control options only apply to local signaling
    if not (use_local or use_auto):
        local_only = [opt for opt, key in (('--pop', 'pop'), ('--port', 'port'), ('--host', 'host'),
                                           ('--sec_ver', 'sec_ver'), ('--sec2_username', 'sec2_username'),
                                           ('--ep_prefix', 'ep_prefix'))
                      if vars.get(key) is not None]
        if local_only:
            print(f"Error: {', '.join(local_only)} requires --local or --auto.")
            return

    # Validate duration
    if duration is not None:
        if duration <= 0:
            print(f"Error: Duration must be a positive number of seconds, got: {duration}")
            return

    # Validate output path
    if save_path:
        import os
        valid_extensions = ('.mp4', '.avi', '.mkv', '.mov', '.webm')
        _, ext = os.path.splitext(save_path)
        if not ext:
            print(f"Error: Output path must be a file with a video extension {valid_extensions}, got: {save_path}")
            return
        if ext.lower() not in valid_extensions:
            print(f"Error: Unsupported video format '{ext}'. Supported formats: {', '.join(valid_extensions)}")
            return
        # Check that the parent directory exists
        parent_dir = os.path.dirname(save_path)
        if parent_dir and not os.path.isdir(parent_dir):
            print(f"Error: Output directory does not exist: {parent_dir}")
            return

    try:
        if use_local or use_auto:
            try:
                _stream_via_local(vars, node_id, save_path, duration, stats_only, pop=pop,
                                  port=vars.get('port'), host=vars.get('host'),
                                  sec_ver=vars.get('sec_ver'),
                                  username=vars.get('sec2_username'),
                                  ep_prefix=vars.get('ep_prefix'))
                return
            except Exception as e:
                if use_auto:
                    print(f"Local streaming failed ({e}), falling back to cloud signaling...")
                else:
                    raise

        _stream_via_kvs(vars, node_id, save_path, duration, stats_only, region_override)

    except KeyboardInterrupt:
        print("\nStream interrupted by user")
    except ImportError as e:
        print(f"\nMissing dependency: {e}")
    except Exception as e:
        error_str = str(e)
        error_name = type(e).__name__

        # User-friendly AWS error messages
        if 'AccessDeniedException' in error_str or 'AccessDenied' in error_str:
            print("\nError: Access denied to AWS KVS service.")
            print("This usually means the streaming credentials have expired or are insufficient.")
            print("Please ensure the device has valid streaming permissions configured.")
        elif 'ResourceNotFoundException' in error_str:
            print("\nError: KVS channel not found.")
            print("Please verify the device has a valid streaming channel configured.")
        elif 'ClientError' in error_name and 'credentials' in error_str.lower():
            print("\nError: Invalid AWS credentials for streaming.")
            print("Please try logging in again or check your device configuration.")
        elif 'socket' in error_str.lower() or 'Connection' in error_name:
            print(f"\nConnection error: {e}")
            print("Please check your network connection and try again.")
        else:
            log.error(f"Streaming error: {e}")
            print(f"\nError: {e}")
        return
