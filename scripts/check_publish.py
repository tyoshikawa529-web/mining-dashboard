"""Check source bytes and the rendered dashboard before deployment and after Pages propagation."""
import datetime, json, urllib.request, hashlib, time, subprocess, tempfile, shutil, re, pathlib, threading, sys, http.server
ROOT=pathlib.Path(__file__).resolve().parents[1]
LIVE='https://tyoshikawa529-web.github.io/mining-dashboard/'
files=['index.html','mining_data_latest.json','market_observations.json']
def check(url,remote=False):
    if remote:
        for name in files:
            with urllib.request.urlopen(url+name+'?verify='+str(int(time.time())),timeout=15) as r:
                if hashlib.sha256(r.read()).digest()!=hashlib.sha256((ROOT/name).read_bytes()).digest():
                    raise ValueError('Pending or mismatched Pages file: '+name)
    data=json.loads((ROOT/files[1]).read_text())
    oil=json.loads((ROOT/files[2]).read_text())
    with tempfile.TemporaryDirectory() as profile:
        shell=shutil.which('google-chrome') or shutil.which('chromium')
        if not shell:raise RuntimeError('Chrome is required to verify the rendered page')
        result=subprocess.run([shell,'--headless','--disable-gpu','--user-data-dir='+profile,'--disable-background-networking','--virtual-time-budget=12000','--dump-dom',url+'?monitor='+str(int(time.time()))],capture_output=True,timeout=55,check=True)
    html=result.stdout.decode()
    for k,v in [('sync','verified'),('oil','verified'),('as-of',data['as_of']),('mines',len(data['changes'])),('market',len(data['market_changes'])),('map',len(data['map_updates']['mines'])),('coordinates',len(data['map_updates']['coordinates']))]:
        if f'data-{k}="{v}"' not in html:raise ValueError('Missing rendered check: '+k)
    if html.count('data-commodity="')<20:raise ValueError('Missing commodity cards')
    for name in ['WTI','Brent']:
        part=html.split('data-commodity="'+name+'"',1)[-1].split('</article>',1)[0]
        spot=re.search(r'class="datum spot" data-date="([0-9-]+)"(.*?)(?:<div class="datum |</article>|$)',part,re.S)
        last=oil[name][-1]
        if not spot or spot[1]<last['date']:raise ValueError('Incorrect observation date: '+name)
        if spot[1]==last['date'] and ('>'+format(last['value'],'g')+' <small>USD/bbl' not in spot[2]):raise ValueError('Incorrect visible spot value: '+name)
        if (datetime.date.today()-datetime.date.fromisoformat(last['date'])).days>12:print('::warning::Delayed oil series: '+name)
    if '2026年11月18日まで' in html or '静的HTML／Web自動更新なし' in html:raise ValueError('Legacy banner resurfaced')
    print('Verified',url,'as of',data['as_of'],'including WTI, Brent, regions and map data')
if __name__=='__main__':
    if '--live' in sys.argv:
        for i in range(5):
            try:check(LIVE,True);break
            except Exception as e:
                if i==4:raise
                print('Retry after propagation:',e);time.sleep(10*(i+1))
    else:
        with http.server.ThreadingHTTPServer(('127.0.0.1',0),http.server.SimpleHTTPRequestHandler) as server:
            threading.Thread(target=server.serve_forever,daemon=True).start()
            check('http://127.0.0.1:'+str(server.server_port)+'/')
            server.shutdown()
