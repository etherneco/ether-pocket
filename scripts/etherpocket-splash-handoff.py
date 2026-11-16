#!/usr/bin/python3
"""Release early DRM ownership before LightDM starts Xorg."""
from pathlib import Path
import os
import signal
import time

pidfile=Path('/run/etherpocket-splash.pid')
try:
    pid=int(pidfile.read_text())
    argv=(Path('/proc')/str(pid)/'cmdline').read_bytes().split(b'\0')
    if argv[0].endswith(b'etherpocket-bootmenu'):
        os.kill(pid,signal.SIGUSR1)
        for _ in range(100):
            if not pidfile.exists():
                print('EtherPocket animation released DRM for Xorg')
                Path('/run/etherpocket-splash-handoff-ok').write_text(str(pid))
                break
            time.sleep(.02)
        else:raise SystemExit('DRM splash did not release display ownership')
except (FileNotFoundError,ProcessLookupError):
    pass
