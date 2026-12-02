#!/usr/bin/env python3
#
# SPDX-FileCopyrightText: 2020-2026 Espressif Systems (Shanghai) CO LTD
#
# SPDX-License-Identifier: Apache-2.0

import sys
import argparse
from rmaker_cmd.node import *
from rmaker_cmd.node import node_add_tags, node_remove_tags, node_set_metadata, node_delete_metadata
from rmaker_cmd.user import signup, login, forgot_password,\
                            get_user_details, logout, set_region_configuration, \
                            profile_list, profile_current, profile_switch, profile_add, profile_remove, delete_user
from rmaker_cmd.cmd_response import get_cmd_requests, create_cmd_request
from rmaker_cmd.provision import provision
from rmaker_cmd.test import test
from rmaker_lib.logger import log
from rmaker_cmd.group import (group_add, group_remove, group_edit, group_list,
                              group_show, group_add_nodes, group_remove_nodes,
                              group_list_nodes, group_sharing_add,
                              group_sharing_remove, group_sharing_list,
                              group_sharing_list_requests, group_sharing_accept,
                              group_sharing_decline, group_sharing_cancel)
from rmaker_cmd.automation import automation_add, automation_edit, automation_remove, automation_get
from rmaker_cmd.cache import cache_manage
from rmaker_cmd.stream import stream_video

# Import the version
from rainmaker.version import VERSION

def display_version(vars=None):
    """
    Display the current version of ESP RainMaker CLI.

    :param vars: No parameters passed, defaults to `None`
    :type vars: dict | None

    :return: None
    :rtype: None
    """
    print(f"ESP RainMaker CLI v{VERSION}")

def add_profile_argument(parser):
    """
    Add --profile argument to a parser.

    :param parser: The argument parser to add the profile argument to
    :type parser: argparse.ArgumentParser
    """
    parser.add_argument('--profile',
                       type=str,
                       metavar='<profile_name>',
                       help='Use specified profile instead of current active profile')

def main():
    parser = argparse.ArgumentParser(formatter_class=argparse.RawTextHelpFormatter)
    parser.set_defaults(func=None)
    subparsers = parser.add_subparsers(help='Functions')

    # Version command
    version_parser = subparsers.add_parser("version",
                                          help="Display ESP RainMaker CLI version")
    version_parser.set_defaults(func=display_version)

    # Configure ESP RainMaker settings
    configure_parser = subparsers.add_parser("configure",
                                             help="Configure ESP RainMaker")

    # Region configuration
    configure_parser.add_argument('--region',
                                  type=str,
                                  metavar='<region>',
                                  help='Region for ESP RainMaker, Valid Values: china, global. Default: global')

    configure_parser.set_defaults(func=set_region_configuration)

    # New dedicated profile command with subcommands
    profile_parser = subparsers.add_parser("profile",
                                          help="Manage ESP RainMaker profiles")
    profile_subparsers = profile_parser.add_subparsers(dest='profile_command', help='Profile operations')

    # profile list
    profile_list_parser = profile_subparsers.add_parser('list', help='List all available profiles')
    profile_list_parser.set_defaults(func=profile_list)

    # profile current
    profile_current_parser = profile_subparsers.add_parser('current', help='Show current profile information')
    profile_current_parser.set_defaults(func=profile_current)

    # profile switch
    profile_switch_parser = profile_subparsers.add_parser('switch', help='Switch to a different profile')
    profile_switch_parser.add_argument('profile_name',
                                       type=str,
                                       metavar='<profile_name>',
                                       help='Name of the profile to switch to')
    profile_switch_parser.set_defaults(func=profile_switch)

    # profile add
    profile_add_parser = profile_subparsers.add_parser('add', help='Add a new custom profile')
    profile_add_parser.add_argument('profile_name',
                                    type=str,
                                    metavar='<profile_name>',
                                    help='Name of the profile to create')
    profile_add_parser.add_argument('--base-url',
                                    type=str,
                                    metavar='<base_url>',
                                    required=True,
                                    help='Base URL for the custom profile')
    profile_add_parser.add_argument('--description',
                                    type=str,
                                    metavar='<description>',
                                    help='Description for the custom profile (optional)')
    profile_add_parser.add_argument('--cache',
                                    action='store_true',
                                    help='Enable node cache for this profile')
    profile_add_parser.set_defaults(func=profile_add)

    # profile remove
    profile_remove_parser = profile_subparsers.add_parser('remove', help='Remove a custom profile')
    profile_remove_parser.add_argument('profile_name',
                                       type=str,
                                       metavar='<profile_name>',
                                       help='Name of the profile to remove')
    profile_remove_parser.set_defaults(func=profile_remove)

    # Cache management commands
    cache_parser = subparsers.add_parser("cache",
                                         help="Manage local node cache")
    cache_subparsers = cache_parser.add_subparsers(dest='cache_command', help='Cache operations')

    cache_enable_parser = cache_subparsers.add_parser('enable', help='Enable node cache for current profile')
    cache_enable_parser.set_defaults(func=cache_manage)

    cache_disable_parser = cache_subparsers.add_parser('disable', help='Disable node cache for current profile')
    cache_disable_parser.set_defaults(func=cache_manage)

    cache_show_parser = cache_subparsers.add_parser('show', help='Show cached data')
    cache_show_parser.add_argument('--node',
                                   type=str,
                                   metavar='<nodeid>',
                                   help='Node ID to show cache for (omit for all)')
    add_profile_argument(cache_show_parser)
    cache_show_parser.set_defaults(func=cache_manage)

    cache_clear_parser = cache_subparsers.add_parser('clear', help='Clear cached data')
    cache_clear_parser.add_argument('--node',
                                    type=str,
                                    metavar='<nodeid>',
                                    help='Node ID to clear cache for (omit for all)')
    add_profile_argument(cache_clear_parser)
    cache_clear_parser.set_defaults(func=cache_manage)

    signup_parser = subparsers.add_parser("signup",
                                          help="Sign up for ESP RainMaker")
    signup_parser.add_argument('user_name',
                               type=str,
                               metavar='<user_name>',
                               help='Email address or phone number of the user')
    add_profile_argument(signup_parser)
    signup_parser.set_defaults(func=signup)

    login_parser = subparsers.add_parser("login",
                                         help="Login to ESP RainMaker")
    login_parser.add_argument('--user_name',
                              type=str,
                              metavar='<user_name>',
                              help='Email address/Phone number of the user')
    login_parser.add_argument('--email',
                              type=str,
                              metavar='<email>',
                              help='Email address of the user')
    login_parser.add_argument('--password',
                              type=str,
                              metavar='<password>',
                              help='Password of the user (for CI integration)')
    add_profile_argument(login_parser)
    login_parser.set_defaults(func=login)


    logout_parser = subparsers.add_parser("logout",
                                         help="Logout current (logged-in) user")
    add_profile_argument(logout_parser)
    logout_parser.set_defaults(func=logout)


    forgot_password_parser = subparsers.add_parser("forgotpassword",
                                                   help="Reset the password")
    forgot_password_parser.add_argument('user_name',
                                        type=str,
                                        metavar='<user_name>',
                                        help='Email address/Phone number of the user')
    add_profile_argument(forgot_password_parser)
    forgot_password_parser.set_defaults(func=forgot_password)

    getnodes_parser = subparsers.add_parser('getnodes',
                                            help='List all nodes associated'
                                                  ' with the user')
    add_profile_argument(getnodes_parser)
    getnodes_parser.set_defaults(func=get_nodes)

    getnodedetails_parser = subparsers.add_parser('getnodedetails',
                                               help='Get detailed information for all nodes'
                                                    ' including config, status, and params')
    getnodedetails_parser.add_argument('nodeid',
                                    type=str,
                                    metavar='<nodeid>',
                                    nargs='?',  # Make it optional
                                    help='Node ID for the node (if not provided, details for all nodes will be fetched)')
    getnodedetails_parser.add_argument('--raw',
                                    action='store_true',
                                    help='Print raw JSON output')
    add_profile_argument(getnodedetails_parser)
    getnodedetails_parser.set_defaults(func=get_node_details)

    getschedules_parser = subparsers.add_parser('getschedules',
                                               help='Get schedule information for a specific node')
    getschedules_parser.add_argument('nodeid',
                                      type=str,
                                      metavar='<nodeid>',
                                      help='Node ID for the node')
    add_profile_argument(getschedules_parser)
    getschedules_parser.set_defaults(func=get_schedules)

    setschedule_parser = subparsers.add_parser('setschedule',
                                             help='Manage schedules for a specific node',
                                             description='Manage schedules for a specific node.\nSee docs/schedule_examples.md for detailed examples of trigger and action configurations.',
                                             epilog='Example to add a schedule that turns on a light at 6:30 PM on weekdays:\n'
                                                   'esp-rainmaker-cli setschedule <nodeid> --operation add --name "Evening Light" \\\n'
                                                   '  --trigger \'{"m": 1110, "d": 31}\' --action \'{"Light": {"Power": true}}\'')
    setschedule_parser.add_argument('nodeid',
                                  type=str,
                                  metavar='<nodeid>',
                                  help='Node ID for the node (or comma-separated list of node IDs)')
    setschedule_parser.add_argument('--operation',
                                  type=str,
                                  required=True,
                                  choices=['add', 'edit', 'remove', 'enable', 'disable'],
                                  help='Operation to perform on the schedule')
    setschedule_parser.add_argument('--id',
                                  type=str,
                                  help='Schedule ID (required for edit, remove, enable, disable operations, not needed for add as IDs are auto-generated)')
    setschedule_parser.add_argument('--name',
                                  type=str,
                                  help='Schedule name (required for add operation, optional for edit)')
    setschedule_parser.add_argument('--trigger',
                                  type=str,
                                  help='JSON string defining the trigger configuration (required for add, optional for edit)')
    setschedule_parser.add_argument('--action',
                                  type=str,
                                  help='JSON string defining the action configuration (required for add, optional for edit)')
    setschedule_parser.add_argument('--info',
                                  type=str,
                                  help='Additional information for the schedule (optional)')
    setschedule_parser.add_argument('--flags',
                                  type=str,
                                  help='General purpose flags for the schedule (optional)')
    add_profile_argument(setschedule_parser)
    setschedule_parser.set_defaults(func=set_schedule)

    # Node Config
    getnodeconfig_parser = subparsers.add_parser('getnodeconfig',
                                                 help='Get node configuration')
    getnodeconfig_parser.add_argument('nodeid',
                                      type=str,
                                      metavar='<nodeid>',
                                      help='Node ID for the node')
    getnodeconfig_parser.add_argument('--local',
                                     action='store_true',
                                     help='Use local control instead of cloud')
    getnodeconfig_parser.add_argument('--pop',
                                     type=str,
                                     default='',
                                     help='Proof of possession for local control')
    getnodeconfig_parser.add_argument('--transport',
                                     type=str,
                                     choices=['http', 'https', 'ble'],
                                     default='http',
                                     help='Transport protocol for local control')
    getnodeconfig_parser.add_argument('--port',
                                     type=int,
                                     default=8080,
                                     help='Port for local control (default: 8080)')
    getnodeconfig_parser.add_argument('--sec_ver',
                                     type=int,
                                     choices=[0, 1, 2],
                                     default=None,
                                     help='Security version for local control (default: 1)')
    getnodeconfig_parser.add_argument('--sec2_username',
                                     type=str,
                                     default=None,
                                     help='SRP6a username for Security 2 local control. Defaults to the username cached from cloud params, else \'wifiprov\'. --pop is used as the password.')
    getnodeconfig_parser.add_argument('--local-raw',
                                     action='store_true',
                                     help='Use local control via raw endpoints (get_config with fragmentation) instead of esp_local_ctrl')
    getnodeconfig_parser.add_argument('--device_name',
                                     type=str,
                                     help='Device name for BLE transport (e.g., PROV_aaf824). Required when using --transport ble')
    getnodeconfig_parser.add_argument('--timestamp',
                                     type=int,
                                     help='Optional timestamp to include in get_config request (for signed response)')
    getnodeconfig_parser.add_argument('--proxy-report',
                                     action='store_true',
                                     help='Automatically use current timestamp and POST signed response to proxy API endpoint')
    getnodeconfig_parser.add_argument('--auto',
                                     action='store_true',
                                     help='Try local control first, fall back to cloud if local fails')
    getnodeconfig_parser.add_argument('--no-cache',
                                     action='store_true',
                                     dest='no_cache',
                                     help='Skip local cache for this invocation')
    add_profile_argument(getnodeconfig_parser)
    getnodeconfig_parser.set_defaults(func=get_node_config)

    getnodestatus_parser = subparsers.add_parser('getnodestatus',
                                                 help='Get online/offline'
                                                       ' status of the node')
    getnodestatus_parser.add_argument('nodeid',
                                      type=str,
                                      metavar='<nodeid>',
                                      help='Node ID for the node')
    add_profile_argument(getnodestatus_parser)
    getnodestatus_parser.set_defaults(func=get_node_status)

    setparams_parser = subparsers.add_parser('setparams',
                                             help='Set node parameters'
                                                   ' \nNote: Enter JSON data in'
                                                   ' single quotes')
    setparams_parser.add_argument('nodeid',
                                  metavar='<nodeid>',
                                  help='Node ID for the node (or comma-separated list of node IDs)')
    setparams_data_group = setparams_parser.add_mutually_exclusive_group(
        required=True)

    setparams_data_group.add_argument('--filepath',
                                      help='Path of the JSON file\
                                            containing parameters to be set')
    setparams_data_group.add_argument('--data',
                                      help='JSON data to be set')

    # Add local control options
    setparams_parser.add_argument('--local',
                                 action='store_true',
                                 help='Use local control instead of cloud')
    setparams_parser.add_argument('--pop',
                                 type=str,
                                 default='',
                                 help='Proof of possession for local control')
    setparams_parser.add_argument('--transport',
                                 type=str,
                                 choices=['http', 'https', 'ble'],
                                 default='http',
                                 help='Transport protocol for local control')
    setparams_parser.add_argument('--port',
                                 type=int,
                                 default=8080,
                                 help='Port for local control (default: 8080)')
    setparams_parser.add_argument('--sec_ver',
                                 type=int,
                                 choices=[0, 1, 2],
                                 default=None,
                                 help='Security version for local control (default: 1)')
    setparams_parser.add_argument('--sec2_username',
                                 type=str,
                                 default=None,
                                 help='SRP6a username for Security 2 local control. Defaults to the username cached from cloud params, else \'wifiprov\'. --pop is used as the password.')
    setparams_parser.add_argument('--local-raw',
                                 action='store_true',
                                 help='Use local control via raw endpoints (get_params/set_params) instead of esp_local_ctrl')
    setparams_parser.add_argument('--device_name',
                                 type=str,
                                 help='Device name for BLE transport (e.g., PROV_aaf824). Required when using --transport ble')

    setparams_parser.add_argument('--frag-size',
                                 type=int,
                                 default=None,
                                 dest='frag_size',
                                 help='Send the JSON through BLE set_params as protobuf fragments (1 to 200 bytes per chunk). '
                                      'Requires rmaker_extra.cap to include set_frag. '
                                      'Without this option the JSON is sent in one body to set_params.')
    setparams_parser.add_argument('--auto',
                                 action='store_true',
                                 help='Try local control first, fall back to cloud if local fails')
    setparams_parser.add_argument('--no-cache',
                                 action='store_true',
                                 dest='no_cache',
                                 help='Skip local cache for this invocation')
    add_profile_argument(setparams_parser)
    setparams_parser.set_defaults(func=set_params)

    getparams_parser = subparsers.add_parser('getparams',
                                             help='Get node parameters')
    getparams_parser.add_argument('nodeid',
                                  metavar='<nodeid>',
                                  help='Node ID for the node')
    getparams_parser.add_argument('--local',
                                 action='store_true',
                                 help='Use local control instead of cloud')
    getparams_parser.add_argument('--pop',
                                 type=str,
                                 default='',
                                 help='Proof of possession for local control')
    getparams_parser.add_argument('--transport',
                                 type=str,
                                 choices=['http', 'https', 'ble'],
                                 default='http',
                                 help='Transport protocol for local control')
    getparams_parser.add_argument('--port',
                                 type=int,
                                 default=8080,
                                 help='Port for local control (default: 8080)')
    getparams_parser.add_argument('--sec_ver',
                                 type=int,
                                 choices=[0, 1, 2],
                                 default=None,
                                 help='Security version for local control (default: 1)')
    getparams_parser.add_argument('--sec2_username',
                                 type=str,
                                 default=None,
                                 help='SRP6a username for Security 2 local control. Defaults to the username cached from cloud params, else \'wifiprov\'. --pop is used as the password.')
    getparams_parser.add_argument('--filter',
                                 help='Parameter filter for --local-raw --transport ble. '
                                      'JSON: {"params":{"Light":["Power"],"Schedule":true}}')
    getparams_parser.add_argument('--local-raw',
                                 action='store_true',
                                 help='Use local control via raw endpoints (get_params/set_params) instead of esp_local_ctrl')
    getparams_parser.add_argument('--device_name',
                                 type=str,
                                 help='Device name for BLE transport (e.g., PROV_aaf824). Required when using --transport ble')
    getparams_parser.add_argument('--timestamp',
                                 type=int,
                                 help='Optional timestamp to include in get_params request (for signed response)')
    getparams_parser.add_argument('--proxy-report',
                                 action='store_true',
                                 help='Automatically use current timestamp and POST signed response to proxy API endpoint')
    getparams_parser.add_argument('--init',
                                 action='store_true',
                                 help='Use initparams API endpoint instead of params (only with --proxy-report)')
    getparams_parser.add_argument('--auto',
                                 action='store_true',
                                 help='Try local control first, fall back to cloud if local fails')
    getparams_parser.add_argument('--no-cache',
                                 action='store_true',
                                 dest='no_cache',
                                 help='Skip local cache for this invocation')
    add_profile_argument(getparams_parser)
    getparams_parser.set_defaults(func=get_params)

    remove_node_parser = subparsers.add_parser('removenode',
                                               help='Remove user node mapping')
    remove_node_parser.add_argument('nodeid',
                                    type=str,
                                    metavar='<nodeid>',
                                    help='Node ID for the node')
    add_profile_argument(remove_node_parser)
    remove_node_parser.set_defaults(func=remove_node)

    provision_parser = subparsers.add_parser('provision',
                                             help='Provision the node to join Wi-Fi network',
                                             formatter_class=argparse.RawTextHelpFormatter)

    provision_parser.add_argument('pop',
                                  type=str,
                                  nargs='?',
                                  metavar='<pop>',
                                  help=argparse.SUPPRESS)  # Hide deprecated positional argument

    provision_parser.add_argument('--pop',
                                  type=str,
                                  dest='pop_flag',
                                  required=False,
                                  help='Proof of possession for the node')

    provision_parser.add_argument('--transport',
                                  type=str,
                                  choices=['softap', 'ble', 'console', 'on-network'],
                                  help='Transport mode for provisioning:\n'
                                       '  softap     - SoftAP + HTTP (default)\n'
                                       '  ble        - Bluetooth Low Energy\n'
                                       '  console    - Serial console\n'
                                       '  on-network - On-network challenge-response mapping via mDNS')

    provision_parser.add_argument('--sec_ver',
                                  type=int,
                                  choices=[0, 1, 2],
                                  help='Security scheme:\n'
                                       '  0 - No security\n'
                                       '  1 - Security 1 (X25519 + AES-CTR + PoP)\n'
                                       '  2 - Security 2 (SRP6a + AES-GCM)\n'
                                       'If not specified, auto-detected from device')

    provision_parser.add_argument('--sec2_username',
                                  type=str,
                                  help='Username for Security 2 (SRP6a)')

    provision_parser.add_argument('--sec2_password',
                                  type=str,
                                  help='Password for Security 2 (SRP6a)')

    provision_parser.add_argument('--device_name',
                                  type=str,
                                  help='Device name for BLE transport\n'
                                       '(e.g., PROV_d76c30)')

    provision_parser.add_argument('--ssid',
                                  type=str,
                                  help='WiFi SSID (if not provided, shows scan list)')

    provision_parser.add_argument('--passphrase',
                                  type=str,
                                  help='WiFi password')

    provision_parser.add_argument('--qrcode',
                                  type=str,
                                  help='QR code payload as JSON string\n'
                                       '(e.g., \'{"ver":"v1","name":"PROV_fc9ea3","pop":"7a9d365e","transport":"ble"}\')\n'
                                       'Values from QR code will be used as defaults, but can be overridden\n'
                                       'by explicit --transport, --device_name, and --pop options')

    provision_parser.add_argument('--no-retry',
                                  action='store_true',
                                  help='Exit immediately on provisioning failure without prompting for retry')


    provision_parser.add_argument('--no-wifi',
                                  action='store_true',
                                  help='Skip WiFi provisioning and only perform challenge-response user-node mapping.\n'
                                       'Device must support challenge-response capability, otherwise an error is raised.')

    # On-network transport specific arguments
    provision_parser.add_argument('--device-ip',
                                  dest='device_ip',
                                  type=str,
                                  help='Device IP address for on-network transport (bypasses mDNS discovery)')

    provision_parser.add_argument('--device-host',
                                  dest='device_host',
                                  type=str,
                                  help='Device hostname for on-network transport (e.g., <node_id>.local)\n'
                                       'Useful for local control where hostname is predictable.\n'
                                       'Takes precedence over mDNS discovery if specified.')

    provision_parser.add_argument('--device-port',
                                  dest='device_port',
                                  type=int,
                                  default=80,
                                  help='Device HTTP port for on-network transport (default: 80)')

    provision_parser.add_argument('--discovery-timeout',
                                  dest='discovery_timeout',
                                  type=float,
                                  default=5.0,
                                  help='mDNS discovery timeout in seconds for on-network transport (default: 5.0)')

    provision_parser.add_argument('--disable-chal-resp',
                                  dest='disable_chal_resp',
                                  action='store_true',
                                  help='Disable challenge-response on device after successful mapping.\n'
                                       'Default: True for on-network transport, False for BLE/SoftAP.\n'
                                       'Use --no-disable-chal-resp to override the default.')

    provision_parser.add_argument('--no-disable-chal-resp',
                                  dest='disable_chal_resp',
                                  action='store_false',
                                  help='Do NOT disable challenge-response on device after successful mapping.\n'
                                       'Overrides the transport-specific default behavior.')

    provision_parser.add_argument('--tags',
                                  type=str,
                                  help='Comma-separated list of tags to attach during node mapping\n'
                                       '(e.g., "location:pune,name:espressif"). Tags must be in key:value format.')

    provision_parser.add_argument('--metadata',
                                  type=str,
                                  help='Metadata as JSON string to attach during node mapping\n'
                                       '(e.g., \'{"serial_no": "abc123", "region": "us"}\')')

    provision_parser.add_argument('--ble_adapter',
                                  type=str,
                                  default='hci0',
                                  help='HCI adapter to use for BLE transport (default: hci0).\n'
                                       'Useful with vhci_bridge for emulated devices, e.g. --ble_adapter hci1')

    add_profile_argument(provision_parser)
    provision_parser.set_defaults(func=provision)

    getmqtthost_parser = subparsers.add_parser('getmqtthost',
                                               help='Get the MQTT Host URL'
                                                     ' to be used in the'
                                                     ' firmware')
    add_profile_argument(getmqtthost_parser)
    getmqtthost_parser.set_defaults(func=get_mqtt_host)

    claim_parser = subparsers.add_parser('claim',
                                         help='Claim the node connected to the given serial port'
                                              ' \n(Get cloud credentials)')

    claim_parser.add_argument("port", metavar='<port>',
                              default=None,
                              help='Serial Port connected to the device.'
                                   '\nUsage: ./rainmaker.py claim <port> [<optional arguments>]',
                              nargs='?')

    claim_parser.add_argument("--matter",
                              action='store_true',
                              help='Use Matter Claiming')

    claim_parser.add_argument("--platform",
                              type=str,
                              help='Node platform.')

    claim_parser.add_argument("--mac", metavar='<mac>',
                              type=str,
                              help='Node MAC address in the format AABBCC112233.')

    claim_parser.add_argument("--addr", metavar='<flash-address>',
                              help='Address in the flash memory where the claim data will be written.\nDefault: 0x340000')

    claim_parser.add_argument("--outdir", metavar='<outdir>',
                              type=str,
                              help='Directory to store the claim files.\nThe outdir can be specified using the environment variable RM_CLI_OUT_DIR as well.\nDefault: ~/.espressif/rainmaker/claim_data/')

    claim_parser.add_argument("--type", metavar='<type>',
                              type=str,
                              help='Special RainMaker Node type (e.g., "camera").')

    claim_parser.add_argument("--key_type", metavar='<key_type>',
                              default="ecdsa",
                              choices=['rsa', 'ecdsa'],
                              help='Cryptographic key type for node certificate (Not applicable for Matter claiming)\n'
                                   'ecdsa: ECDSA P-256 (smaller, faster)\n'
                                   'rsa: RSA 2048-bit (legacy)\n'
                                   'Default: ecdsa')

    add_profile_argument(claim_parser)
    claim_parser.set_defaults(func=claim_node, parser=claim_parser)

    test_parser = subparsers.add_parser('test',
                                        help='Test commands to check'
                                              ' user node mapping')
    test_parser.add_argument('--addnode',
                             metavar='<nodeid>',
                             help='Add user node mapping')
    add_profile_argument(test_parser)
    test_parser.set_defaults(func=test)

    upload_ota_image_parser = subparsers.add_parser('otaupgrade',
                                                    help='Upload OTA Firmware image and start OTA Upgrade')
    upload_ota_image_parser.add_argument('nodeid',
                                         type=str,
                                         metavar='<nodeid>',
                                         help='Node ID for the node')
    upload_ota_image_parser.add_argument('otaimagepath',
                                        type=str,
                                        metavar='<ota_image_path>',
                                        help='OTA Firmware image path')
    add_profile_argument(upload_ota_image_parser)
    upload_ota_image_parser.set_defaults(func=ota_upgrade)

    user_info_parser = subparsers.add_parser("getuserinfo",
                                         help="Get details of current (logged-in) user")
    add_profile_argument(user_info_parser)
    user_info_parser.set_defaults(func=get_user_details)

    delete_user_parser = subparsers.add_parser("deleteuser",
                                              help="Delete current user account permanently",
                                              description="Delete current user account from ESP RainMaker.\n"
                                                        "⚠️  WARNING: This action will permanently delete your account\n"
                                                        "and ALL associated data including devices, groups, and settings.\n"
                                                        "This action cannot be undone!")
    add_profile_argument(delete_user_parser)
    delete_user_parser.set_defaults(func=delete_user)

    # Node Sharing
    sharing_parser = subparsers.add_parser('sharing',
                                            help='Node Sharing Operations',
                                            formatter_class=argparse.RawTextHelpFormatter,
                                            epilog="\nUser Login: \n\tCurrent (logged-in) user must be "
                                                 "a primary or secondary user to the node(s)\n\t"
                                                 "while performing the sharing operations")

    sharing_parser.set_defaults(func=node_sharing_ops, parser=sharing_parser)

    sharing_subparser = sharing_parser.add_subparsers(dest="sharing_ops")

    # Share node with user
    add_op_parser = sharing_subparser.add_parser('add_user',
                                                 help='Request to add user for sharing the node(s)',
                                                 formatter_class=argparse.RawTextHelpFormatter,
                                                 description="Send request to add user for the node(s)")

    add_op_parser.add_argument('--user',
                               type=str,
                               metavar='<user_name>',
                               help='User Name (Email) of secondary user',
                               required=True)

    add_op_parser.add_argument('--nodes',
                               type=str,
                               metavar='<node_ids>',
                               help="Node Id's of node(s)\n"
                               "format: <nodeid1>,<nodeid2>,...",
                               required=True)

    add_op_parser.add_argument('--sub_role',
                               type=int,
                               metavar='<sub_role>',
                               choices=range(1, 5),
                               help='Sub-role for the secondary user (1-4)',
                               default=None)

    add_op_parser.add_argument('--primary',
                               action='store_true',
                               help='Set "primary":true in the sharing request')

    add_op_parser.add_argument('--transfer',
                               action='store_true',
                               help='Transfer node ownership to the specified user')

    add_op_parser.add_argument('--new_role',
                               type=str,
                               metavar='<new_role>',
                               choices=['primary', 'secondary'],
                               help='New role for the current user after transfer (primary/secondary).\n'
                               'Only used with --transfer',
                               default=None)

    add_profile_argument(add_op_parser)
    add_op_parser.set_defaults(func=node_sharing_ops, parser=add_op_parser)


    # Remove shared nodes with user
    remove_user_op_parser = sharing_subparser.add_parser('remove_user',
                                                            help='Remove user from shared node(s)',
                                                            formatter_class=argparse.RawTextHelpFormatter,
                                                            description='Remove user from shared node(s)')

    remove_user_op_parser.add_argument('--user',
                                       type=str,
                                       metavar='<user_name>',
                                       help='User Name (Email) of secondary user',
                                       required=True)

    remove_user_op_parser.add_argument('--nodes',
                                       type=str,
                                       metavar='<node_ids>',
                                       help="Node Id's of shared node(s)\n"
                                       "format: <nodeid1>,<nodeid2>,...",
                                       required=True)

    add_profile_argument(remove_user_op_parser)
    remove_user_op_parser.set_defaults(func=node_sharing_ops, parser=remove_user_op_parser)


    # Accept sharing request
    add_accept_op_parser = sharing_subparser.add_parser('accept',
                                                         help='Accept sharing request(s)',
                                                         formatter_class=argparse.RawTextHelpFormatter,
                                                         description="Accept request for sharing node(s) received by "
                                                         "current (logged-in) user")

    add_accept_op_parser.add_argument('--id',
                                       type=str,
                                       metavar='<request_id>',
                                       required=True,
                                       help='Id of the sharing request'
                                       '\nYou can use {list_requests} command to list pending request(s)')

    add_profile_argument(add_accept_op_parser)
    add_accept_op_parser.set_defaults(func=node_sharing_ops, parser=add_accept_op_parser)

    # Decline sharing request
    add_decline_op_parser = sharing_subparser.add_parser('decline',
                                                         help='Decline sharing request(s)',
                                                         formatter_class=argparse.RawTextHelpFormatter,
                                                         description="Decline request to share node(s) received by "
                                                         "current (logged-in) user")

    add_decline_op_parser.add_argument('--id',
                                       type=str,
                                       metavar='<request_id>',
                                       required=True,
                                       help='Id of the sharing request'
                                       '\nYou can use {list_requests} command to list pending request(s)')

    add_profile_argument(add_decline_op_parser)
    add_decline_op_parser.set_defaults(func=node_sharing_ops, parser=add_decline_op_parser)

    # Cancel pending requests
    cancel_request_op_parser = sharing_subparser.add_parser('cancel',
                                                            help='Cancel sharing request(s)',
                                                            formatter_class=argparse.RawTextHelpFormatter,
                                                            description='Cancel request to share node(s) '
                                                            'sent by current (logged-in) user')

    cancel_request_op_parser.add_argument('--id',
                                            type=str,
                                            metavar='<request_id>',
                                            help='Id of the sharing request\nYou can use {list_requests} command to list pending request(s)',
                                            required=True)

    add_profile_argument(cancel_request_op_parser)
    cancel_request_op_parser.set_defaults(func=node_sharing_ops, parser=cancel_request_op_parser)

    # List sharing details for node(s) associated with user
    list_nodes_op_parser = sharing_subparser.add_parser('list_nodes',
                                                        help='List node(s) sharing details',
                                                        formatter_class=argparse.RawTextHelpFormatter,
                                                        description='Get sharing details of node(s) associated with current (logged-in) user'
                                                        )

    list_nodes_op_parser.add_argument('--node',
                                     type=str,
                                     metavar='<node_id>',
                                     help='Node Id of the node.\nIf provided, will list sharing details of a particular node'
                                     '\nDefault: List details of all node(s)')

    add_profile_argument(list_nodes_op_parser)
    list_nodes_op_parser.set_defaults(func=node_sharing_ops, parser=list_nodes_op_parser)

    # List details of sharing request(s)
    list_request_op_parser = sharing_subparser.add_parser('list_requests',
                                                          help='List pending request(s)',
                                                          formatter_class=argparse.RawTextHelpFormatter,
                                                          description='Get details of pending request(s) ',
                                                          epilog="primary user:\n\tGet details of pending request(s) "
                                                          "sent by current (logged-in) user"
                                                          "\nsecondary user:\n\tGet details of pending request(s) "
                                                          "received by current (logged-in) user"
                                                          )

    list_request_op_parser.add_argument('--primary_user',
                                       action='store_true',
                                       help='If provided, current (logged-in) user is set as primary user\n'
                                            'Default: User is set as secondary user')

    list_request_op_parser.add_argument('--id',
                                       type=str,
                                       metavar='<request_id>',
                                       help='Id of the sharing request\nIf provided, will list details of a particular request'
                                       '\nDefault: List details of all request(s)')

    add_profile_argument(list_request_op_parser)
    list_request_op_parser.set_defaults(func=node_sharing_ops, parser=list_request_op_parser)

    # POST command response
    create_cmd_resp_parser = subparsers.add_parser("create_cmd_request",
                                                    help="Create a Command Response Request (Beta)",
                                                    description='Create command response requests for the node(s) associated with the current (logged-in) user. The format of this command might change in future.')
    create_cmd_resp_parser.usage = create_cmd_resp_parser.format_usage().strip() + ' (Beta)'
    create_cmd_resp_parser.add_argument("nodes",
                                       type=str,
                                       help="Node Ids of the node(s)\n"
                                       "format: <nodeid1>,<nodeid2>,...,<nodeid25>")
    create_cmd_resp_parser.add_argument("cmd",
                                        type=int,
                                        help="ID of the command response request")
    create_cmd_resp_parser.add_argument("data",
                                        help="JSON data containing parameters to be sent to the node(s). Note: Enter JSON data in single quotes")
    create_cmd_resp_parser.add_argument("--timeout",
                                        type=int,
                                        help="Time in seconds till which the command response request will be valid",
                                        default=30)
    add_profile_argument(create_cmd_resp_parser)
    create_cmd_resp_parser.set_defaults(func=create_cmd_request)


    # GET command response
    get_cmd_resp_parser = subparsers.add_parser("get_cmd_requests",
                                                help="Get Command Response Requests (Beta)",
                                                description='Get command response requests created by current (logged-in) user. The format of this command might change in future.')
    get_cmd_resp_parser.usage = get_cmd_resp_parser.format_usage().strip() + ' (Beta)'
    get_cmd_resp_parser.add_argument("request_id",
                                    type=str,
                                    help="ID of the command response request")
    get_cmd_resp_parser.add_argument("--node_id",
                                    type=str,
                                    help="Node Id of the node")
    get_cmd_resp_parser.add_argument("--start_id",
                                    type=str,
                                    help="Start Id used for pagination. This should be the Next Id received in the previous batch")
    get_cmd_resp_parser.add_argument("--num_records",
                                    type=int,
                                    help="Number of requests to get")
    add_profile_argument(get_cmd_resp_parser)
    get_cmd_resp_parser.set_defaults(func=get_cmd_requests)

    # Set parsers to print help for associated commands
    PARSER_HELP_PRINT = {
        'sharing_ops': sharing_parser,
        'add_user': add_op_parser,
        'accept': add_accept_op_parser,
        'decline': add_decline_op_parser,
        'cancel': cancel_request_op_parser,
        'remove_user': remove_user_op_parser,
        'list_nodes': list_nodes_op_parser,
        'list_requests': list_request_op_parser
        }

    # Group Management
    group_parser = subparsers.add_parser('group',
                                         help='Manage device groups')
    group_subparsers = group_parser.add_subparsers(dest='group_command', help='Group operations')

    # group add
    group_add_parser = group_subparsers.add_parser('add', help='Create a new group')
    group_add_parser.add_argument('--name', type=str, required=True, help='Name of the group')
    group_add_parser.add_argument('--description', type=str, help='Description of the group')
    group_add_parser.add_argument('--mutually-exclusive', action='store_true', help='Set mutually exclusive flag')
    group_add_parser.add_argument('--custom-data', type=str, help='Custom data as JSON string')
    group_add_parser.add_argument('--nodes', type=str, help='Comma separated list of node IDs')
    group_add_parser.add_argument('--type', type=str, help='Type of the group')
    group_add_parser.add_argument('--parent-group-id', type=str, help='Parent group ID')
    add_profile_argument(group_add_parser)
    group_add_parser.set_defaults(func=group_add)

    # group remove
    group_remove_parser = group_subparsers.add_parser('remove', help='Delete a group')
    group_remove_parser.add_argument('--group-id', type=str, required=True, help='ID of the group to delete')
    add_profile_argument(group_remove_parser)
    group_remove_parser.set_defaults(func=group_remove)

    # group edit
    group_edit_parser = group_subparsers.add_parser('edit', help='Edit a group')
    group_edit_parser.add_argument('--group-id', type=str, required=True, help='ID of the group to edit')
    group_edit_parser.add_argument('--name', type=str, help='New name for the group')
    group_edit_parser.add_argument('--description', type=str, help='New description for the group')
    group_edit_parser.add_argument('--mutually-exclusive', type=str, choices=['true', 'false', '1', '0'], help='Set mutually exclusive flag (true/false or 1/0)')
    group_edit_parser.add_argument('--custom-data', type=str, help='Custom data as JSON string')
    group_edit_parser.add_argument('--type', type=str, help='Type of the group')
    group_edit_parser.add_argument('--parent-group-id', type=str, help='Parent group ID')
    add_profile_argument(group_edit_parser)
    group_edit_parser.set_defaults(func=group_edit)

    # group list
    group_list_parser = group_subparsers.add_parser('list', help='List all groups')
    group_list_parser.add_argument('--sub-groups', action='store_true', help='Include sub-groups in the output to view hierarchy')
    add_profile_argument(group_list_parser)
    group_list_parser.set_defaults(func=group_list)

    # group show
    group_show_parser = group_subparsers.add_parser('show', help='Show group details')
    group_show_parser.add_argument('--group-id', type=str, required=True, help='ID of the group to show')
    group_show_parser.add_argument('--sub-groups', action='store_true', help='Include sub-groups in the output')
    add_profile_argument(group_show_parser)
    group_show_parser.set_defaults(func=group_show)

    # group add-nodes
    group_add_nodes_parser = group_subparsers.add_parser('add-nodes', help='Add nodes to a group')
    group_add_nodes_parser.add_argument('--group-id', type=str, required=True, help='ID of the group')
    group_add_nodes_parser.add_argument('--nodes', type=str, required=True, help='Comma separated list of node IDs to add')
    add_profile_argument(group_add_nodes_parser)
    group_add_nodes_parser.set_defaults(func=group_add_nodes)

    # group remove-nodes
    group_remove_nodes_parser = group_subparsers.add_parser('remove-nodes', help='Remove nodes from a group')
    group_remove_nodes_parser.add_argument('--group-id', type=str, required=True, help='ID of the group')
    group_remove_nodes_parser.add_argument('--nodes', type=str, required=True, help='Comma separated list of node IDs to remove')
    add_profile_argument(group_remove_nodes_parser)
    group_remove_nodes_parser.set_defaults(func=group_remove_nodes)

    # group list-nodes
    group_list_nodes_parser = group_subparsers.add_parser('list-nodes', help='List nodes in a group')
    group_list_nodes_parser.add_argument('--group-id', type=str, required=True, help='ID of the group')
    group_list_nodes_parser.add_argument('--node-details', action='store_true', help='Show detailed node info')
    group_list_nodes_parser.add_argument('--sub-groups', action='store_true', help='Include sub-groups in the output')
    group_list_nodes_parser.add_argument('--raw', action='store_true', help='Print raw JSON output (only with --node-details)')
    add_profile_argument(group_list_nodes_parser)
    group_list_nodes_parser.set_defaults(func=group_list_nodes)

    # group sharing
    group_sharing_parser = group_subparsers.add_parser(
        'sharing',
        help='Share groups / matter fabrics between users',
        formatter_class=argparse.RawTextHelpFormatter,
        description='Share groups or matter fabrics with other users.\n'
                    'Primary users can share groups; secondary users can view '
                    'their sharing or leave groups they have access to.')
    group_sharing_parser.set_defaults(
        func=lambda vars=None: group_sharing_parser.print_help())
    group_sharing_subparsers = group_sharing_parser.add_subparsers(
        dest='sharing_command', help='Group sharing operations')

    # group sharing add
    gs_add_parser = group_sharing_subparsers.add_parser(
        'add', help='Share group(s) with a user (or add self-sharing without --user)',
        formatter_class=argparse.RawTextHelpFormatter)
    gs_add_parser.add_argument('--groups', type=str, required=True,
                               metavar='<group_ids>',
                               help='Comma separated group ids (max 10)')
    gs_add_parser.add_argument('--user', type=str, metavar='<user_name>',
                               help='User name (email) to share with. Optional.')
    gs_add_parser.add_argument('--primary', action='store_true',
                               help='Share with primary access (default: secondary)')
    gs_add_parser.add_argument('--sub-role', type=int, choices=range(1, 5),
                               metavar='<1-4>',
                               help='Custom sub role (1-4)')
    gs_add_parser.add_argument('--metadata', type=str, metavar='<json>',
                               help='Custom metadata as a JSON string')
    gs_add_parser.add_argument('--transfer', action='store_true',
                               help='Transfer ownership of the group(s) to the user')
    gs_add_parser.add_argument('--new-role', type=str, choices=['secondary'],
                               help='Role to assign to self after transfer '
                                    '(only valid with --transfer)')
    gs_add_parser.add_argument('--raw', action='store_true',
                               help='Print the raw JSON response instead of parsed output')
    add_profile_argument(gs_add_parser)
    gs_add_parser.set_defaults(func=group_sharing_add)

    # group sharing remove
    gs_remove_parser = group_sharing_subparsers.add_parser(
        'remove', help='Remove group sharing with a user',
        formatter_class=argparse.RawTextHelpFormatter)
    gs_remove_parser.add_argument('--groups', type=str, required=True,
                                  metavar='<group_ids>',
                                  help='Comma separated group ids')
    gs_remove_parser.add_argument('--user', type=str, required=True,
                                  metavar='<user_name>',
                                  help='User name (email) to unshare with')
    gs_remove_parser.add_argument('--raw', action='store_true',
                                  help='Print the raw JSON response instead of parsed output')
    add_profile_argument(gs_remove_parser)
    gs_remove_parser.set_defaults(func=group_sharing_remove)

    # group sharing list
    gs_list_parser = group_sharing_subparsers.add_parser(
        'list', help='Show sharing details for groups / matter fabrics',
        formatter_class=argparse.RawTextHelpFormatter)
    gs_list_parser.add_argument('--group-id', type=str, metavar='<group_id>',
                                help='Fetch sharing details for a single group')
    gs_list_parser.add_argument('--sub-groups', action='store_true',
                                help='Include sharing details of sub-groups')
    gs_list_parser.add_argument('--parent-groups', action='store_true',
                                help='Include sharing details of parent groups')
    gs_list_parser.add_argument('--metadata', action='store_true',
                                help='Include metadata set during sharing')
    gs_list_parser.add_argument('--raw', action='store_true',
                                help='Print the raw JSON response instead of parsed output')
    add_profile_argument(gs_list_parser)
    gs_list_parser.set_defaults(func=group_sharing_list)

    # group sharing list-requests
    gs_list_req_parser = group_sharing_subparsers.add_parser(
        'list-requests', help='List pending group sharing requests',
        formatter_class=argparse.RawTextHelpFormatter,
        description='List pending group sharing requests.\n'
                    'Use --primary-user to list requests raised by you.\n'
                    'Without the flag, lists requests you have received.')
    gs_list_req_parser.add_argument('--id', type=str, metavar='<request_id>',
                                    help='Fetch a specific request by id')
    gs_list_req_parser.add_argument('--primary-user', action='store_true',
                                    help='List requests raised by current user '
                                         '(default: requests received)')
    gs_list_req_parser.add_argument('--raw', action='store_true',
                                    help='Print the raw JSON response instead of parsed output')
    add_profile_argument(gs_list_req_parser)
    gs_list_req_parser.set_defaults(func=group_sharing_list_requests)

    # group sharing accept
    gs_accept_parser = group_sharing_subparsers.add_parser(
        'accept', help='Accept a pending group sharing request')
    gs_accept_parser.add_argument('--id', type=str, required=True,
                                  metavar='<request_id>',
                                  help='Id of the sharing request')
    gs_accept_parser.add_argument('--raw', action='store_true',
                                  help='Print the raw JSON response instead of parsed output')
    add_profile_argument(gs_accept_parser)
    gs_accept_parser.set_defaults(func=group_sharing_accept)

    # group sharing decline
    gs_decline_parser = group_sharing_subparsers.add_parser(
        'decline', help='Decline a pending group sharing request')
    gs_decline_parser.add_argument('--id', type=str, required=True,
                                   metavar='<request_id>',
                                   help='Id of the sharing request')
    gs_decline_parser.add_argument('--raw', action='store_true',
                                   help='Print the raw JSON response instead of parsed output')
    add_profile_argument(gs_decline_parser)
    gs_decline_parser.set_defaults(func=group_sharing_decline)

    # group sharing cancel
    gs_cancel_parser = group_sharing_subparsers.add_parser(
        'cancel', help='Cancel a pending group sharing request (primary side)')
    gs_cancel_parser.add_argument('--id', type=str, required=True,
                                  metavar='<request_id>',
                                  help='Id of the sharing request')
    gs_cancel_parser.add_argument('--raw', action='store_true',
                                  help='Print the raw JSON response instead of parsed output')
    add_profile_argument(gs_cancel_parser)
    gs_cancel_parser.set_defaults(func=group_sharing_cancel)

    # Automation Management
    automation_parser = subparsers.add_parser('automations',
                                              help='Manage automation triggers')
    automation_parser.set_defaults(func=lambda vars=None: automation_parser.print_help())
    automation_subparsers = automation_parser.add_subparsers(dest='automation_command',
                                                             help='Automation operations')

    # automations add
    auto_add_parser = automation_subparsers.add_parser('add', help='Create a new automation trigger')
    auto_add_parser.add_argument('--name', type=str, required=True, help='Name of the automation')
    auto_add_parser.add_argument('--event-type', type=str, required=True,
                                 choices=['params', 'weather', 'daylight'],
                                 help='Event type (params, weather, daylight)')
    auto_add_parser.add_argument('--event', type=str, required=True, action='append',
                                 help='Event JSON object (repeatable). '
                                      'E.g., \'{"params": {"Light": {"Brightness": 100}}, "check": "=="}\'')
    auto_add_parser.add_argument('--action', type=str, required=True,
                                 help='Action JSON (object or array of objects). '
                                      'E.g., \'{"node_id": "xxx", "params": {"Light": {"Output": true}}}\'')
    auto_add_parser.add_argument('--node-id', type=str,
                                 help='Node ID (required for event-type params)')
    auto_add_parser.add_argument('--location', type=str,
                                 help='Location as lat,long (required for event-type weather/daylight). '
                                      'E.g., 18.521428,73.8544541')
    auto_add_parser.add_argument('--event-operator', type=str, choices=['AND', 'OR'],
                                 help='Logical operator for multiple events (AND/OR)')
    auto_add_parser.add_argument('--retrigger', action='store_true', default=False,
                                 help='Allow retriggering for the same event')
    auto_add_parser.add_argument('--metadata', type=str, help='Metadata as JSON string')
    add_profile_argument(auto_add_parser)
    auto_add_parser.set_defaults(func=automation_add)

    # automations edit
    auto_edit_parser = automation_subparsers.add_parser('edit', help='Edit an existing automation trigger')
    auto_edit_parser.add_argument('--id', type=str, required=True, help='Automation ID')
    auto_edit_parser.add_argument('--name', type=str, help='New name for the automation')
    auto_edit_parser.add_argument('--event', type=str, action='append',
                                  help='Event JSON object (repeatable)')
    auto_edit_parser.add_argument('--action', type=str,
                                  help='Action JSON (object or array of objects)')
    auto_edit_parser.add_argument('--node-id', type=str, help='Node ID')
    auto_edit_parser.add_argument('--location', type=str,
                                  help='Location as lat,long')
    auto_edit_parser.add_argument('--event-operator', type=str, choices=['AND', 'OR'],
                                  help='Logical operator for multiple events (AND/OR)')
    auto_edit_parser.add_argument('--retrigger', action='store_true', default=False,
                                  help='Enable retriggering')
    auto_edit_parser.add_argument('--no-retrigger', action='store_true', default=False,
                                  help='Disable retriggering')
    auto_edit_parser.add_argument('--enabled', action='store_true', default=False,
                                  help='Enable the automation')
    auto_edit_parser.add_argument('--disabled', action='store_true', default=False,
                                  help='Disable the automation')
    auto_edit_parser.add_argument('--metadata', type=str, help='Metadata as JSON string')
    add_profile_argument(auto_edit_parser)
    auto_edit_parser.set_defaults(func=automation_edit)

    # automations remove
    auto_remove_parser = automation_subparsers.add_parser('remove', help='Remove an automation trigger')
    auto_remove_parser.add_argument('--id', type=str, required=True, help='Automation ID to remove')
    add_profile_argument(auto_remove_parser)
    auto_remove_parser.set_defaults(func=automation_remove)

    # automations get
    auto_get_parser = automation_subparsers.add_parser('get', help='Get automation triggers')
    auto_get_parser.add_argument('--id', type=str, help='Automation ID (omit to list all)')
    auto_get_parser.add_argument('--node-id', type=str, help='Filter by node ID')
    add_profile_argument(auto_get_parser)
    auto_get_parser.set_defaults(func=automation_get)

    # Node Management (tags, metadata)
    node_parser = subparsers.add_parser('node',
                                        help='Manage node properties (tags, metadata)')
    node_parser.set_defaults(func=lambda vars=None: node_parser.print_help())
    node_subparsers = node_parser.add_subparsers(dest='node_command', help='Node operations')

    # node add-tags
    node_add_tags_parser = node_subparsers.add_parser('add-tags',
                                                       help='Add tags to a node',
                                                       description='Add tags to a node. Tags must be in key:value format.')
    node_add_tags_parser.add_argument('nodeid',
                                      type=str,
                                      metavar='<nodeid>',
                                      help='Node ID for the node')
    node_add_tags_parser.add_argument('--tags',
                                      type=str,
                                      required=True,
                                      metavar='<tags>',
                                      help='Comma-separated list of tags in key:value format\n'
                                           '(e.g., "location:pune,name:espressif")')
    add_profile_argument(node_add_tags_parser)
    node_add_tags_parser.set_defaults(func=node_add_tags)

    # node remove-tags
    node_remove_tags_parser = node_subparsers.add_parser('remove-tags',
                                                          help='Remove tags from a node',
                                                          description='Remove specific tags from a node.')
    node_remove_tags_parser.add_argument('nodeid',
                                         type=str,
                                         metavar='<nodeid>',
                                         help='Node ID for the node')
    node_remove_tags_parser.add_argument('--tags',
                                         type=str,
                                         required=True,
                                         metavar='<tags>',
                                         help='Comma-separated list of tags to remove\n'
                                              '(e.g., "location:pune,name:espressif")')
    add_profile_argument(node_remove_tags_parser)
    node_remove_tags_parser.set_defaults(func=node_remove_tags)

    # node set-metadata
    node_set_metadata_parser = node_subparsers.add_parser('set-metadata',
                                                           help='Set or update metadata for a node',
                                                           description='Set or update metadata for a node.\n'
                                                                       'Follows shadow-style merge rules:\n'
                                                                       '  - New keys are added, existing keys are updated\n'
                                                                       '  - Set a key to null to delete it\n'
                                                                       '  - Arrays are overwritten (not merged)')
    node_set_metadata_parser.add_argument('nodeid',
                                          type=str,
                                          metavar='<nodeid>',
                                          help='Node ID for the node')
    node_set_metadata_data_group = node_set_metadata_parser.add_mutually_exclusive_group(required=True)
    node_set_metadata_data_group.add_argument('--data',
                                              type=str,
                                              metavar='<json>',
                                              help='Metadata as JSON string\n'
                                                   '(e.g., \'{"key": "value", "region": "us"}\')')
    node_set_metadata_data_group.add_argument('--filepath',
                                              type=str,
                                              metavar='<path>',
                                              help='Path to JSON file containing metadata')
    add_profile_argument(node_set_metadata_parser)
    node_set_metadata_parser.set_defaults(func=node_set_metadata)

    # node delete-metadata
    node_delete_metadata_parser = node_subparsers.add_parser('delete-metadata',
                                                              help='Delete metadata from a node',
                                                              description='Delete metadata from a node.\n'
                                                                          'Without --key, deletes all metadata.\n'
                                                                          'With --key, deletes only the specified key(s).')
    node_delete_metadata_parser.add_argument('nodeid',
                                             type=str,
                                             metavar='<nodeid>',
                                             help='Node ID for the node')
    node_delete_metadata_parser.add_argument('--key',
                                             type=str,
                                             metavar='<keys>',
                                             help='Comma-separated list of metadata keys to delete\n'
                                                  '(e.g., "region,name"). If omitted, all metadata is deleted.')
    add_profile_argument(node_delete_metadata_parser)
    node_delete_metadata_parser.set_defaults(func=node_delete_metadata)

    # Raw API command
    raw_api_parser = subparsers.add_parser('raw-api',
                                          help='Make raw API calls to RainMaker backend',
                                          description='Make arbitrary API calls to RainMaker backend. '
                                                    'Useful for testing and debugging.')
    raw_api_parser.add_argument('--method',
                               type=str,
                               choices=['GET', 'POST', 'PUT', 'DELETE', 'PATCH'],
                               required=True,
                               help='HTTP method (GET, POST, PUT, DELETE, PATCH)')
    raw_api_parser.add_argument('--api',
                               type=str,
                               required=True,
                               help='API endpoint path (e.g., /v1/user/nodes or user/nodes)')
    raw_api_parser.add_argument('--query-params',
                               type=str,
                               help='Query parameters (e.g., node_details=true&node_id=xyz)')
    raw_api_parser.add_argument('--body',
                               type=str,
                               help='Request body (JSON string)')
    raw_api_parser.add_argument('--body-file',
                               type=str,
                               help='Path to file containing request body (JSON)')
    add_profile_argument(raw_api_parser)
    raw_api_parser.set_defaults(func=raw_api_call)

    # Video Streaming
    stream_parser = subparsers.add_parser('stream',
                                          help='Stream video from a camera device')
    stream_parser.add_argument('nodeid',
                               type=str,
                               metavar='<nodeid>',
                               help='Node ID for the camera device')
    stream_parser.add_argument('--output', '-o',
                               type=str,
                               metavar='<path>',
                               help='Save video to file (MP4)')
    stream_parser.add_argument('--region',
                               type=str,
                               metavar='<region>',
                               help='AWS region override')
    stream_parser.add_argument('--duration',
                               type=int,
                               metavar='<seconds>',
                               help='Stream duration in seconds')
    stream_parser.add_argument('--stats-only',
                               action='store_true',
                               help='Show statistics only, no video display')
    stream_parser.add_argument('--local',
                               action='store_true',
                               help='Use local signaling over LAN (instead of KVS cloud)')
    stream_parser.add_argument('--auto',
                               action='store_true',
                               help='Try local signaling first, fall back to cloud')
    stream_parser.add_argument('--pop',
                               help='Proof of Possession for local control (auto-fetched if omitted)')
    stream_parser.add_argument('--port',
                               type=int,
                               help='Local control port (default: the cached port, else 8080)')
    stream_parser.add_argument('--host',
                               help='Device IP or hostname for local signaling (default: <node_id>.local)')
    stream_parser.add_argument('--sec_ver',
                               dest='sec_ver',
                               type=int,
                               choices=[0, 1, 2],
                               help='Local control security version (default: from the device version endpoint, '
                                    'else the node\'s local_control_type, else 1)')
    stream_parser.add_argument('--sec2_username',
                               dest='sec2_username',
                               metavar='<username>',
                               help='SRP6a username for Security 2 (default: the node\'s local_control_username, '
                                    'else \'wifiprov\'). --pop is the password.')
    stream_parser.add_argument('--ep_prefix',
                               dest='ep_prefix',
                               choices=['rmaker_local_ctrl', 'esp_local_ctrl'],
                               help='Local control session/version endpoint prefix: rmaker_local_ctrl '
                                    '(RainMaker Neo) or esp_local_ctrl (RainMaker classic). '
                                    'Default: detected from the version endpoint')
    add_profile_argument(stream_parser)
    stream_parser.set_defaults(func=stream_video)

    args = parser.parse_args()

    if args.func is not None:
        try:
            args.func(vars=vars(args))
        except KeyboardInterrupt:
            log.debug('KeyboardInterrupt occurred. Login session is aborted.')
            print("\nExiting...")
        except Exception as err:
            log.error(err)
    else:
        parser.print_help()


if __name__ == '__main__':
    main()
