#!/usr/bin/python3
"""Demand-owned time/XTRA preparation, then replace this process with GNSS."""
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from core import Rejected

HELPER='/usr/libexec/etherlocation-assistance'

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):raise Rejected('XTRA redirect refused')

def assistance_url(url):
    value=urllib.parse.urlsplit(url)
    if value.scheme!='https' or value.hostname not in ('path1.xtracloud.net','path2.xtracloud.net','path3.xtracloud.net') or value.username or value.password or value.port not in (None,443) or value.query or value.fragment:
        raise Rejected('Unsupported modem assistance URL')
    if value.path!='/xtra3Mgrcej.bin':raise Rejected('Unsupported modem assistance format')
    return url

def run(*args):
    reply=subprocess.run([HELPER,*args],capture_output=True,text=True,timeout=45)
    rows=[json.loads(line) for line in reply.stdout.splitlines() if line.startswith('{')]
    for row in rows:print(json.dumps(row,separators=(',',':')),flush=True)
    return rows

def download(url,directory):
    url=assistance_url(url);directory.mkdir(parents=True,exist_ok=True,mode=0o700)
    cache=directory/(hashlib.sha256(url.encode()).hexdigest()+'.bin')
    if cache.is_file() and not cache.is_symlink() and 0<=time.time()-cache.stat().st_mtime<86400 and 100<=cache.stat().st_size<=1048576:return cache
    request=urllib.request.Request(url,headers={'User-Agent':'EtherPocket-EtherLocation/0.1 GNSS assistance'})
    with urllib.request.build_opener(NoRedirect()).open(request,timeout=12) as response:
        raw=response.read(1048577)
    if not 100<=len(raw)<=1048576 or raw.lstrip().lower().startswith((b'<',b'{')):raise Rejected('Invalid XTRA file')
    temporary=cache.with_suffix('.tmp')
    with temporary.open('wb') as output:output.write(raw)
    temporary.chmod(0o600);temporary.replace(cache)
    return cache

def main():
    os.umask(0o077)
    signal.signal(signal.SIGTERM,lambda *args:sys.exit(0))
    online='--online' in sys.argv
    try:
        rows=run('--unlock','--time')
        if online:
            sources=next((r['servers'] for r in rows if r.get('event')=='assistance-sources'),[])
            for url in sources:
                try:
                    cache=download(url,Path.home()/'.cache/etherlocation/xtra')
                    run('--xtra',str(cache));break
                except Exception:continue
    except Exception as e:
        print(json.dumps(dict(event='assistance-error',error=type(e).__name__)),flush=True)
    args=[arg for arg in sys.argv[1:] if arg!='--online']
    os.execv('/usr/libexec/etherlocation-qmi',['/usr/libexec/etherlocation-qmi',*args])

if __name__=='__main__':main()
