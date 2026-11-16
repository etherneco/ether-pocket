"""Opt-in device acceptance: synthetic X11 keys, never physical-switch certification.

Requires the existing unlocked EtherShell session and idle audio. Restores the
volume, display state and settings route. Never suspends or restarts the phone.
"""
import argparse
import json
from pathlib import Path
import runpy
import shlex
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SSH = runpy.run_path(str(ROOT / 'scripts/deploy-ethermobile.py'))['SSH']

SOURCE = r'''
import ctypes as C
import hashlib,json,os,re,socket,subprocess,time
from pathlib import Path
assert Path('/etc/etherpocket/disk-identity').read_text().strip()=='GM1920-548cb338-mobian-sda21'
pids=subprocess.check_output(['pgrep','-u','1000','-x','ethershell'],text=True).split()
assert len(pids)==1,pids
proc=Path('/proc')/pids[0]
env=dict(row.split('=',1) for row in (proc/'environ').read_bytes().decode().split('\0') if '=' in row)
endpoint='/run/user/1000/ethershell-control-experience-'+env['DISPLAY'].replace(':','').replace('.','-')
os.environ.update({k:env[k] for k in ('DISPLAY','XAUTHORITY') if k in env})
user=['runuser','-u','mobian','--','env','DISPLAY='+env['DISPLAY'],
      'XAUTHORITY='+env.get('XAUTHORITY','/home/mobian/.Xauthority'),
      'DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus','XDG_RUNTIME_DIR=/run/user/1000']
def command(data):
 with socket.socket(socket.AF_UNIX) as sock:
  sock.settimeout(5);sock.connect(endpoint);sock.sendall(json.dumps(data).encode()+b'\n')
  chunks=b''
  while not chunks.endswith(b'\n'):
   chunk=sock.recv(32768)
   if not chunk:break
   chunks+=chunk
  reply=chunks.decode().strip()
  assert reply!='locked','Unlock the session before acceptance; no bypass attempted'
  return reply
def display(action='state'):return json.loads(command(dict(command='power-display',action=action)))
def pactl(*args):return subprocess.check_output(user+['pactl',*args],text=True,timeout=10)
assert not json.loads(pactl('--format=json','list','sink-inputs')),'Active audio playback: test postponed'
assert not json.loads(pactl('--format=json','list','source-outputs')),'Active recording: test postponed'
default=pactl('get-default-sink').strip()
sink=next(s for s in json.loads(pactl('--format=json','list','sinks')) if s['name']==default)
original_values=[str(v['value']) for v in sink['volume'].values()]
def volume():return max(map(int,re.findall(r'(\d+)%',pactl('get-sink-volume',default))))
original_volume=volume()
reference_volume=original_volume if 15<=original_volume<=85 else 50
original_ui=json.loads(command({'command':'settings-state'}))
x=C.CDLL('libX11.so.6');xt=C.CDLL('libXtst.so.6');ss=C.CDLL('libXss.so.1')
x.XOpenDisplay.argtypes=[C.c_char_p];x.XOpenDisplay.restype=C.c_void_p
x.XDefaultRootWindow.argtypes=[C.c_void_p];x.XDefaultRootWindow.restype=C.c_ulong
x.XStringToKeysym.argtypes=[C.c_char_p];x.XStringToKeysym.restype=C.c_ulong
x.XKeysymToKeycode.argtypes=[C.c_void_p,C.c_ulong];x.XKeysymToKeycode.restype=C.c_uint
x.XFlush.argtypes=[C.c_void_p];x.XCloseDisplay.argtypes=[C.c_void_p]
x.XGetScreenSaver.argtypes=[C.c_void_p]+[C.POINTER(C.c_int)]*4
x.XSetScreenSaver.argtypes=[C.c_void_p]+[C.c_int]*4
xt.XTestFakeKeyEvent.argtypes=[C.c_void_p,C.c_uint,C.c_int,C.c_ulong]
ext=C.CDLL('libXext.so.6')
ext.DPMSInfo.argtypes=[C.c_void_p,C.POINTER(C.c_ushort),C.POINTER(C.c_int)]
class Saver(C.Structure):
 _fields_=[('window',C.c_ulong),('state',C.c_int),('kind',C.c_int),
           ('til_or_since',C.c_ulong),('idle',C.c_ulong),('eventMask',C.c_ulong)]
ss.XScreenSaverQueryInfo.argtypes=[C.c_void_p,C.c_ulong,C.POINTER(Saver)]
d=x.XOpenDisplay(None);assert d,'Cannot open the phone X11 display'
saved_saver=[C.c_int() for _ in range(4)]
x.XGetScreenSaver(d,*[C.byref(value) for value in saved_saver])
held=set()
def actual_blank():
 info=Saver();assert ss.XScreenSaverQueryInfo(d,x.XDefaultRootWindow(d),C.byref(info))
 return info.state in (1,2)
def guard_panel():
 level=C.c_ushort();enabled=C.c_int()
 assert ext.DPMSInfo(d,C.byref(level),C.byref(enabled))
 assert not enabled.value,'DPMS must be disabled before software-blank tests'
 info=Saver();assert ss.XScreenSaverQueryInfo(d,x.XDefaultRootWindow(d),C.byref(info))
 assert info.kind==2,'External software saver is not registered; no blanking attempted'
def panel_marker():
 output=subprocess.check_output(['dmesg','--color=never'],text=True,errors='replace')
 return [line for line in output.splitlines() if 'dsi_panel_disable' in line][-1:]
def key(name,down):
 code=x.XKeysymToKeycode(d,x.XStringToKeysym(name.encode()));assert code
 if down:held.add(name)
 else:held.discard(name)
 assert xt.XTestFakeKeyEvent(d,code,int(down),0)
 x.XFlush(d)
def press(name,duration=.09):
 key(name,True);time.sleep(duration);key(name,False)
def wait(predicate,timeout=3):
 start=time.monotonic()
 while not predicate():
  assert time.monotonic()-start<timeout,'State transition timed out'
  time.sleep(.02)
 return time.monotonic()-start
def counters():
 fields=(proc/'stat').read_text().rsplit(')',1)[1].split()
 status=dict(line.split(':',1) for line in (proc/'status').read_text().splitlines() if ':' in line)
 return dict(cpuTicks=int(fields[11])+int(fields[12]),
             voluntaryContextSwitches=int(status['voluntary_ctxt_switches']))
original_blank=actual_blank()
guard_panel()
panel_before=panel_marker()
result={'scope':'Synthetic XTest events on the real phone; not physical switches or a visual panel acceptance',
        'exe':str((proc/'exe').resolve()),'initialVolume':original_volume,'testVolume':reference_volume,'originalBlank':original_blank}
try:
 if reference_volume!=original_volume:pactl('set-sink-volume',default,str(reference_volume)+'%')
 display('on');wait(lambda:not actual_blank())
 before=display();cpu_before=counters();time.sleep(10);cpu_after=counters();after=display()
 result['idle10Seconds']={k:cpu_after[k]-cpu_before[k] for k in cpu_before}
 if 'x11' in after:
  queries=after['x11']['displayQueries']-before['x11']['displayQueries']
  result['x11']=after['x11'];result['idle10Seconds']['displayQueries']=queries
  assert after['x11']['softBlank'] and after['x11']['pollIntervalMs']==1000
  assert 7<=queries<=13,queries
 cycles=[]
 for i in range(CYCLES):
  guard_panel()
  time.sleep(.65)
  start=time.monotonic();press('XF86PowerOff');wait(actual_blank)
  blank_ms=round((time.monotonic()-start)*1000,1)
  wait(lambda:display()['blank'] is True)
  guard_panel()
  time.sleep(.65)
  start=time.monotonic();press('XF86PowerOff');wait(lambda:not actual_blank())
  wake_ms=round((time.monotonic()-start)*1000,1)
  time.sleep(.65);assert not actual_blank(),'Wake press reblanked the screen'
  wait(lambda:display()['blank'] is False)
  assert panel_marker()==panel_before,'Kernel panel disable detected during software blanking'
  cycles.append(dict(blankMs=blank_ms,wakeMs=wake_ms))
 result['powerCycles']=cycles
 press('XF86AudioLowerVolume');wait(lambda:volume()==reference_volume-5)
 down=volume();press('XF86AudioRaiseVolume');wait(lambda:volume()==reference_volume)
 result['volumeSingleSteps']={'down':down,'up':volume()}
 key('XF86AudioLowerVolume',True);time.sleep(.75);key('XF86AudioLowerVolume',False)
 wait(lambda:volume()<=reference_volume-10)
 result['volumeHold']=volume()
 # Repeated steps go through the audio service asynchronously. Let replies and
 # queued steps finish before establishing the independent chord baseline.
 if 'audioBusy' in display().get('x11',{}):
  wait(lambda:not display()['x11']['audioBusy'] and not display()['x11']['pendingVolumeDelta'],10)
 else:time.sleep(2)
 pactl('set-sink-volume',default,str(reference_volume)+'%');time.sleep(.3)
 pictures=Path(subprocess.check_output(user+['xdg-user-dir','PICTURES'],text=True).strip())/'Screenshots'
 def chord(first,second):
  existing=set(pictures.glob('Screenshot-*.png'))
  time.sleep(.65)
  key(first,True);time.sleep(.03);key(second,True)
  time.sleep(.1);key(second,False);key(first,False)
  wait(lambda:bool(set(pictures.glob('Screenshot-*.png'))-existing),5)
  time.sleep(.65)
  created=set(pictures.glob('Screenshot-*.png'))-existing
  assert len(created)==1,len(created)
  photo=created.pop();data=photo.read_bytes();assert data.startswith(b'\x89PNG') and len(data)>100
  observed={'blank':actual_blank(),'volume':volume(),'expectedVolume':reference_volume}
  photo.unlink() # Only the single newly created test screenshot, never library contents.
  assert not observed['blank'] and observed['volume']==reference_volume,('Screenshot chord changed power/volume',observed)
  return {'firstKey':first,'singleFile':True,'sha256':hashlib.sha256(data).hexdigest(),
          'volumeUnchanged':True,'screenAwake':True}
 result['screenshotChords']=[chord('XF86PowerOff','XF86AudioLowerVolume'),
                             chord('XF86AudioLowerVolume','XF86PowerOff')]
 press('XF86PowerOff',1.7);time.sleep(.2)
 menu=display().get('powerMenuVisible')
 if menu is not None:assert menu is True,'Long press did not open Power menu'
 assert not actual_blank(),'Long press unexpectedly blanked the screen'
 press('Escape');time.sleep(.2)
 if menu is not None:assert display()['powerMenuVisible'] is False,'Power menu did not close'
 result['powerLongPress']={'menuVisible':menu,'screenAwake':True}
 # Check the idle path too, using the already registered external saver.
 guard_panel()
 x.XSetScreenSaver(d,2,saved_saver[1].value,saved_saver[2].value,saved_saver[3].value)
 x.XFlush(d)
 wait(actual_blank,5)
 wait(lambda:display()['blank'] is True)
 press('XF86PowerOff');wait(lambda:not actual_blank())
 time.sleep(.65);assert not actual_blank(),'Idle wake reblanked the screen'
 result['idleBlankAndPowerWake']=True
 guard_panel()
 assert panel_marker()==panel_before,'Kernel panel disable detected during acceptance'
 result['dpmsStayedDisabled']=True
 result['kernelPanelDisableUnchanged']=True
 result['passed']=True
except Exception as error:
 result['passed']=False
 result['error']=str(error)
finally:
 for name in list(held):key(name,False)
 x.XSetScreenSaver(d,*[value.value for value in saved_saver]);x.XFlush(d)
 pactl('set-sink-volume',default,*original_values)
 display('off' if original_blank else 'on')
 if original_ui.get('page')=='settings':
  command({'command':'settings-page','route':original_ui.get('route','home')})
 elif original_ui.get('page')=='home':command({'command':'home'})
 x.XCloseDisplay(d)
print(json.dumps(result,indent=2))
raise SystemExit(0 if result.get('passed') else 1)
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--label', required=True, choices=('baseline', 'optimized', 'rollback'))
    parser.add_argument('--cycles', type=int, choices=range(1, 6), default=3)
    args = parser.parse_args()
    source = SOURCE.replace('range(CYCLES)', f'range({args.cycles})')
    result = subprocess.run(SSH + ['python3 -c ' + shlex.quote(source)],
                            capture_output=True, text=True, timeout=90)
    if result.returncode and not result.stdout.strip().startswith('{'):
        raise SystemExit(result.stderr[-5000:] or result.stdout[-5000:])
    data = json.loads(result.stdout)
    target = ROOT / 'evidence' / f'ethershell-x11-polling-{args.label}.json'
    target.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(data, indent=2))
    if result.returncode:
        raise SystemExit('Device acceptance failed; see ' + str(target))


if __name__ == '__main__':
    main()
