#!/usr/bin/env python3
"""Exercise refresh backpressure in the real shell with isolated fake helpers.

Linux only; requires Xvfb, dbus-run-session and a native EtherShell binary.
No phone, live network service or desktop session is used.
"""
import argparse
import json
import os
from pathlib import Path
import pwd
import signal
import socket
import subprocess
import tempfile
import time


HELPER = '''#!/usr/bin/python3
import json, os, sys, time
from pathlib import Path
root = Path(os.environ['REFRESH_TEST_ROOT'])
name = Path(sys.argv[0]).name
if name == 'nmcli' and 'rescan' in sys.argv:
    sys.exit(0)
if name == 'nmcli' and 'wifi' not in sys.argv:
    sys.exit(0)
def record(event):
    with (root / 'events').open('a') as stream:
        stream.write(json.dumps([name, event, os.getpid()]) + '\\n')
record('start')
if name != 'wmctrl':
    while not (root / 'release').exists():
        time.sleep(.01)
code = 7 if (root / 'fail').exists() else 0
record('failed' if code else 'finished')
sys.exit(code)
'''


def wait_for(predicate, label, timeout=10):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(.02)
    raise AssertionError(f'Timed out: {label}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary', type=Path, required=True)
    args = parser.parse_args()
    binary = args.binary.resolve()
    with tempfile.TemporaryDirectory(prefix='ethershell-refresh-') as directory:
        root = Path(directory)
        account = pwd.getpwnam('nobody') if os.geteuid() == 0 else None
        for name in ('bin', 'runtime', 'config', 'data', 'cache'):
            (root / name).mkdir(mode=0o700)
        (root / 'events').touch()
        for name in ('wmctrl', 'nmcli', 'xrandr'):
            path = root / 'bin' / name
            path.write_text(HELPER)
            path.chmod(0o755)
        if account:
            for path in [root, *root.rglob('*')]:
                os.chown(path, account.pw_uid, account.pw_gid)
        env = {**os.environ, 'HOME': str(root),
               'XDG_RUNTIME_DIR': str(root / 'runtime'),
               'XDG_CONFIG_HOME': str(root / 'config'),
               'XDG_DATA_HOME': str(root / 'data'),
               'XDG_CACHE_HOME': str(root / 'cache'),
               'DBUS_SYSTEM_BUS_ADDRESS': 'unix:path=/nonexistent-refresh-test',
               'ETHERSHELL_DEVELOPMENT': '1', 'REFRESH_TEST_ROOT': str(root),
               'LC_ALL': 'C.UTF-8',
               'PATH': str(root / 'bin') + ':/usr/bin:/bin',
               'GIO_USE_VFS': 'local', 'GVFS_DISABLE_FUSE': '1'}
        env.pop('DBUS_SESSION_BUS_ADDRESS', None)
        env.pop('SESSION_MANAGER', None)
        command = ['dbus-run-session', '--', 'xvfb-run', '-a',
                   str(binary), '--safe-mode']
        if account:
            command = ['/usr/sbin/runuser', '-u', account.pw_name, '--',
                       '/usr/bin/env', f'PATH={env["PATH"]}', f'HOME={root}', *command]

        def events():
            return [json.loads(line) for line in (root / 'events').read_text().splitlines()]

        def count(name, event):
            return sum(row[:2] == [name, event] for row in events())

        def refresh():
            with socket.socket(socket.AF_UNIX) as client:
                client.settimeout(3)
                client.connect(str(root / 'runtime/ethershell-control'))
                client.sendall(b'{"command":"control","action":"scan"}\n')
                assert client.recv(1024) == b'ok\n'

        with (root / 'session.log').open('w') as log:
            child = subprocess.Popen(command, env=env, stdout=log,
                                     stderr=subprocess.STDOUT, start_new_session=True)
            try:
                wait_for(lambda: (root / 'runtime/ethershell-control').exists(), 'control socket')
                wait_for(lambda: all(count(n, 'start') == 1 for n in ('wmctrl', 'nmcli', 'xrandr')), 'first queries')
                for iteration in range(5):
                    wait_for(lambda: count('wmctrl', 'finished') == iteration + 1, 'window query completion')
                    refresh()
                    wait_for(lambda: count('wmctrl', 'finished') == iteration + 2, 'independent window refresh')
                assert count('nmcli', 'start') == 1, events()
                assert count('xrandr', 'start') == 1, events()
                (root / 'release').touch()
                wait_for(lambda: all(count(n, 'finished') == 1 for n in ('nmcli', 'xrandr')), 'slow queries completion')
                (root / 'fail').touch()
                refresh()
                wait_for(lambda: all(count(n, 'failed') == 1 for n in ('wmctrl', 'nmcli', 'xrandr')), 'helper failures')
                (root / 'fail').unlink()
                # A subsequent request must still run after unsuccessful exits.
                refresh()
                wait_for(lambda: all(count(n, 'finished') >= 2 for n in ('nmcli', 'xrandr')), 'retry after failure')
                active = {}
                for name, event, pid in events():
                    if event == 'start':
                        assert name not in active, events()
                        active[name] = pid
                    else:
                        assert active.pop(name) == pid, events()
                assert not active, events()
                print('PASS: independent refresh, no overlapping helpers, retry after failure')
            except BaseException:
                print(events())
                print((root / 'session.log').read_text()[-4000:])
                raise
            finally:
                try:
                    os.killpg(child.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.wait(timeout=5)


if __name__ == '__main__':
    main()
