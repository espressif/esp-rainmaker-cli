# SPDX-FileCopyrightText: 2018-2022 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
#

# The messages local control uses, under one name. They are the modules of
# rmaker_prov: local control keeps no copy of its own.

# protocomm component
from ...rmaker_prov.protocomm.python import (  # noqa: F401
    constants_pb2, sec0_pb2, sec1_pb2, sec2_pb2, session_pb2,
)

# wifi_provisioning component
from ...rmaker_prov.wifi_provisioning.python import (  # noqa: F401
    wifi_constants_pb2, wifi_config_pb2, wifi_scan_pb2, wifi_ctrl_pb2,
)
