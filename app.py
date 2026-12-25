from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import discovery, portfolio, recovery, exits
import json,webbrowser,threading,sys,pathlib
from engine import CHAINS,Network,split,fetch
ROOT=pathlib.Path(__file__).parent
HOST='127.0.0.1:8765'
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def send(self,data,code=200,typ='application/json'):
        self.send_response(code)
        self.send_header('Content-Type',typ+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(data if isinstance(data,bytes) else json.dumps(data).encode())
    def do_GET(self):
        if self.headers.get('Host')!=HOST or self.path not in ('/','/ui.js','/recovery.js','/exits.js','/aave.json'):return self.send({},404)
        self.send((ROOT/('index.html' if self.path=='/' else self.path[1:])).read_bytes(),200,'text/html' if self.path=='/' else 'application/json' if self.path=='/aave.json' else 'text/javascript')
    def do_POST(self):
        if self.path not in ('/scan','/related','/arbswap-exit','/arbswap-receipt','/exit-quote','/exit-receipt') or self.headers.get('Host')!=HOST or self.headers.get('Origin')!='http://'+HOST or self.headers.get_content_type()!='application/json':return self.send({},403)
        try:
            n=int(self.headers.get('Content-Length',0))
            if not 0<n<4096:raise ValueError()
            d=json.loads(self.rfile.read(n));i=int(d['id'])
            if i not in CHAINS or (self.path=='/related' and i!=2741):raise ValueError()
            a,=split(d['wallet'],1)
            extra=split(d.get('extra',''),15);stakes=split(d.get('stakes',''),5)
        except Exception:return self.send({'error':'Invalid address or network'},400)
        try:
            if self.path in ('/arbswap-exit','/arbswap-receipt') and i!=42161:
                return self.send({'error':'Select Arbitrum One'},400)
            network=Network(i)
            if self.path=='/arbswap-receipt':
                tx_hash=d.get('hash','')
                if not isinstance(tx_hash,str) or not recovery.HASH.fullmatch(tx_hash):
                    return self.send({'error':'Invalid transaction hash'},400)
                result=recovery.verify_receipt(network,a,tx_hash)
            elif self.path=='/arbswap-exit':
                result=portfolio.arbswap_exit(network,a)
            elif self.path=='/exit-receipt':
                result=exits.receipt(network,a,d['hash'],d['tx'],d['asset'],d['expected_raw'])
            elif self.path=='/exit-quote':
                contract,=split(d['contract'],1)
                asset=d.get('asset')
                if asset is not None and asset!=portfolio.ZERO:
                    asset,=split(asset,1)
                result=exits.quote(network,a,d['route'],contract,asset)
            elif self.path=='/related':
                result=discovery.related(network,a,fetch)
            else:
                result=network.scan(a,extra,stakes,d.get('myriad') is True,d.get('mode')!='quick')
        except Exception as e:return self.send({'error':'Network check failed · '+str(e)[:130]},502)
        self.send(result)
if __name__=='__main__':
    server=ThreadingHTTPServer(('127.0.0.1',8765),Handler)
    print('http://'+HOST+'   Ctrl+C to stop')
    if '--no-browser' not in sys.argv:threading.Timer(.5,webbrowser.open,args=['http://'+HOST]).start()
    try:server.serve_forever()
    except KeyboardInterrupt:server.server_close()
