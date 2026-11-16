#!/usr/bin/env python3
"""Apply the opt-in charger-touch patch to the existing WSL kernel tree."""
from pathlib import Path
import subprocess

workspace = Path(__file__).resolve().parent.parent
kernel = Path('/opt/etherpocket/kernel')
patch = workspace / 'kernel/patches/0008-opt-in-touch-in-charger-mode.patch'
command = ['patch', '-p1', '--batch', '--forward', '-i', str(patch)]
probe = subprocess.run(command + ['--dry-run'], cwd=kernel, capture_output=True)
if probe.returncode == 0:
    subprocess.run(command, cwd=kernel, check=True)
else:
    subprocess.run(['patch', '-p1', '--batch', '--reverse', '--dry-run', '-i', str(patch)],
                   cwd=kernel, check=True)
    print('Charger-touch patch already applied.')
