# SPDX-FileCopyrightText: 2009-2010 Upi Tamminen <desaster@gmail.com>
# SPDX-FileCopyrightText: 2015-2024 Michel Oosterhof <michel@oosterhof.net>
#
# SPDX-License-Identifier: BSD-3-Clause
#
# Local change: adds a fixed admin login history and a reboot line, so last
# looks like a server in use since the (pinned) boot date. The history is
# computed from the boot time, not random, so every visitor sees the same rows.
# Original kept at ~cowrie/last.py.orig
# Install path: src/cowrie/commands/last.py (overwritten by Cowrie upgrades)

from __future__ import annotations

import time

from cowrie.core.config import CowrieConfig
from cowrie.shell.command import HoneyPotCommand

commands = {}

ADMIN_FROM = ("10.116.0.2", "10.116.0.2", "10.116.0.3")


def last_date(stamp: float, *, seconds: bool) -> str:
    """A date as util-linux last prints it: the day padded with a space, and
    with seconds and year for the wtmp start."""
    t = time.localtime(stamp)
    text = time.strftime("%a %b ", t) + f"{t.tm_mday:2d}" + time.strftime(" %H:%M", t)
    if seconds:
        text += time.strftime(":%S %Y", t)
    return text


def history(boot: float, until: float) -> list[tuple[int, int, str]]:
    """Past root logins, oldest first: (start, duration, source)."""
    rows = [(int(boot) + 420, 720, ADMIN_FROM[0])]
    day0 = int(boot) - int(boot) % 86400
    for k in range(1, 400):
        day = int(k * 5.3) + (k * 7) % 3
        start = day0 + day * 86400 + (14 + (k * 5) % 8) * 3600 + ((k * 17) % 60) * 60
        dur = ((k * 37) % 95 + 8) * 60
        if start <= boot + 3600:
            continue
        if start + dur > until - 300:
            break
        rows.append((start, dur, ADMIN_FROM[k % 3]))
    return rows


class Command_last(HoneyPotCommand):
    def call(self) -> None:
        limit = None
        line = list(self.args)
        while len(line):
            arg = line.pop(0)
            if not arg.startswith("-"):
                continue
            elif arg == "-n" and len(line) and line[0].isdigit():
                limit = int(line.pop(0))
            elif arg[1:].isdigit():
                limit = int(arg[1:])

        boot = self.protocol.boot_time()
        rows = [
            "{:8s} {:12s} {:16s} {}   still logged in".format(
                self.user["username"],
                "pts/0",
                self.protocol.clientIP,
                last_date(self.protocol.logintime, seconds=False),
            )
        ]
        for start, dur, src in reversed(history(boot, self.protocol.logintime)):
            rows.append(
                "{:8s} {:12s} {:16s} {} - {}  ({:02d}:{:02d})".format(
                    "root",
                    "pts/0",
                    src,
                    last_date(start, seconds=False),
                    time.strftime("%H:%M", time.localtime(start + dur)),
                    dur // 3600,
                    dur % 3600 // 60,
                )
            )
        kernel = CowrieConfig.get("shell", "kernel_version", fallback="6.1.0-21-amd64")
        rows.append(
            "{:8s} {:12s} {:16.16s} {}   still running".format(
                "reboot", "system boot", kernel, last_date(boot, seconds=False)
            )
        )
        if limit is not None:
            rows = rows[:limit]
        for row in rows:
            self.write(row + "\n")
        self.write("\n")
        self.write(f"wtmp begins {last_date(boot, seconds=True)}\n")


commands["/usr/bin/last"] = Command_last
