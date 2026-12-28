# SPDX-FileCopyrightText: 2024 Michel Oosterhof <michel@oosterhof.net>
#
# SPDX-License-Identifier: BSD-3-Clause
#
# Local change: output replaced with a KVM cloud VM's real lspci so it matches
# lscpu (Xeon E5-2680 v4) and the cloud host. Original kept at ~cowrie/lspci.py.orig
# Install path: src/cowrie/commands/lspci.py (overwritten by Cowrie upgrades)

from __future__ import annotations

from cowrie.shell.command import HoneyPotCommand


def lspci_out():
    return """00:00.0 Host bridge: Intel Corporation 440FX - 82441FX PMC [Natoma] (rev 02)
00:01.0 ISA bridge: Intel Corporation 82371SB PIIX3 ISA [Natoma/Triton II]
00:01.1 IDE interface: Intel Corporation 82371SB PIIX3 IDE [Natoma/Triton II]
00:01.2 USB controller: Intel Corporation 82371SB PIIX3 USB [Natoma/Triton II] (rev 01)
00:01.3 Bridge: Intel Corporation 82371AB/EB/MB PIIX4 ACPI (rev 03)
00:02.0 VGA compatible controller: Red Hat, Inc. Virtio 1.0 GPU (rev 01)
00:03.0 Ethernet controller: Red Hat, Inc. Virtio network device
00:04.0 Ethernet controller: Red Hat, Inc. Virtio network device
00:05.0 SCSI storage controller: Red Hat, Inc. Virtio SCSI
00:06.0 SCSI storage controller: Red Hat, Inc. Virtio block device
00:07.0 SCSI storage controller: Red Hat, Inc. Virtio block device
00:08.0 Unclassified device [00ff]: Red Hat, Inc. Virtio memory balloon
"""


commands = {}


class Command_lspci(HoneyPotCommand):
    def call(self):
        self.write(lspci_out())


commands["/usr/bin/lspci"] = Command_lspci
commands["lspci"] = Command_lspci
