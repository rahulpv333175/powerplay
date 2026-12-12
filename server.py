import gzip
import http.server
import socketserver
import mimetypes
import json
import os
import time
import sqlite3
import subprocess
import hmac
import ipaddress
from urllib.parse import urlparse, parse_qs
from diagnostics import record_failure

mimetypes.init()
mimetypes.add_type('application/javascript', '.js')
mimetypes.add_type('application/javascript', '.mjs')
mimetypes.add_type('application/json', '.json')
mimetypes.add_type('text/css', '.css')
mimetypes.add_type('font/woff2', '.woff2')
mimetypes.add_type('image/svg+xml', '.svg')

PORT = int(os.environ.get("PORT", 3000))

# Supabase Auth configuration (Optional).
# To enable Google OAuth for your own domain, set SUPABASE_URL and SUPABASE_ANON_KEY environment variables.
# When not set, the app runs completely standalone with local profiles and real-time multiplayer display names.
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip()
SUPABASE_KEY = os.environ.get("SUPABASE_ANON_KEY", "").strip()

CONFIG_DATA = {
    "supabase": {
        "url": SUPABASE_URL,
        "key": SUPABASE_KEY
    } if (SUPABASE_URL and SUPABASE_KEY) else None,
    "settings": {
        "rules": {},
        "clocks": {},
        "engine": {},
        "ratings": {}
    },
    "email": bool(os.environ.get("EMAIL_SIGNIN", False))
}

def get_next_bid(current_bid):
    if current_bid < 1.0:
        return round(current_bid + 0.05, 2)
    elif current_bid < 2.0:
        return round(current_bid + 0.10, 2)
    elif current_bid < 5.0:
        return round(current_bid + 0.20, 2)
    else:
        return round(current_bid + 0.50, 2)

def calculate_ai_valuation(f, lot):
    if not f or f.get("purse", 0) <= 0:
        return 0.0
    squad = f.get("squad", [])
    if len(squad) >= 25:
        return 0.0

    slots_needed = max(0, 18 - len(squad) - 1)
    min_reserve = slots_needed * 0.30
    max_available = f.get("purse", 0) - min_reserve
    if max_available <= 0.20:
        return 0.0

    ovr = lot.get("overall") or 75
    base_price = float(lot.get("basePrice", 2.0))

    if ovr >= 92:
        base_val = 18.0 + (ovr - 92) * 1.8
    elif ovr >= 88:
        base_val = 12.0 + (ovr - 88) * 1.3
    elif ovr >= 84:
        base_val = 8.0 + (ovr - 84) * 0.9
    elif ovr >= 80:
        base_val = 5.0 + (ovr - 80) * 0.7
    elif ovr >= 75:
        base_val = 2.8 + (ovr - 75) * 0.45
    elif ovr >= 70:
        base_val = 1.2 + (ovr - 70) * 0.3
    else:
        base_val = 0.3 + (ovr / 70.0) * 0.6

    bowlers = len([p for p in squad if p.get("role") in ("bowler", "all-rounder")])
    keepers = len([p for p in squad if any(k in p.get("name", "") for k in ("Dhoni", "Samson", "Pant", "Rahul", "Pooran", "Klaasen")) or p.get("isWK")])

    need_mul = 1.0
    cat = str(lot.get("category", "")).removeprefix('U').removesuffix('1')
    if cat not in ('WK','AL','BA','FA','SP'):
        cat='WK' if lot.get('isWK') else 'AL' if lot.get('role')=='all-rounder' else 'BA' if lot.get('role')=='batter' else 'SP' if lot.get('kind')=='spin' else 'FA'
    if cat == "WK" and keepers == 0:
        need_mul *= 1.45
    if cat in ("FA", "SP") and bowlers < 5:
        need_mul *= 1.35
    if cat == "AL":
        need_mul *= 1.25

    code = f.get("code", "")
    if code == "PBKS" and f.get("purse", 0) > 50:
        need_mul *= 1.25
    if code == "CSK" and (lot.get("styles") and "Finisher" in lot.get("styles") or cat == "SP"):
        need_mul *= 1.2
    if code == "MI" and (cat == "FA" or (lot.get("styles") and "Hard Hitter" in lot.get("styles"))):
        need_mul *= 1.2
    if code == "SRH" and ("Aggressive" in (lot.get("styles") or []) or (lot.get("bat") or 0) >= 85):
        need_mul *= 1.2
    if code == "RCB" and ovr >= 85:
        need_mul *= 1.2
    if code == "KKR" and cat in ("AL", "SP"):need_mul *= 1.18
    if code == "RR" and (lot.get("uncapped") or cat == "BA"):need_mul *= 1.15
    if code == "DC" and cat in ("WK", "FA"):need_mul *= 1.15
    if code == "GT" and cat in ("FA", "AL"):need_mul *= 1.18
    if code == "LSG" and (cat == "AL" or ovr >= 82):need_mul *= 1.15

    purse_scale = min(1.35, max(0.65, f.get("purse", 0) / 50.0))
    final_val = base_val * need_mul * purse_scale
    avg_per_slot = f.get("purse", 0) / (slots_needed + 1)
    budget_cap = avg_per_slot * 2.2 if slots_needed >= 4 and avg_per_slot < 1.8 else max_available
    final_val = min(final_val, max_available, budget_cap)
    return min(max_available, max(base_price, round(final_val, 2)))


from pathlib import Path
import re
from auction_service import AuctionService, AuctionError
from db_store import DB_ERRORS, SqliteRoomStore
from online_service import OnlineService, OnlineError
ROOT = Path(__file__).resolve().parent
AUCTION_SERVICE = AuctionService(os.environ.get("POWERPLAY_DB_PATH", str(ROOT / ".data" / "auctions.sqlite3")), calculate_ai_valuation)
AUCTION_ROOMS = AUCTION_SERVICE.rooms
ONLINE_SERVICE = OnlineService(os.environ.get("POWERPLAY_ONLINE_DB_PATH", str(ROOT / ".data" / "online.sqlite3")))
ADMIN_STORE = SqliteRoomStore(os.environ.get("POWERPLAY_ADMIN_DB_PATH", str(ROOT / ".data" / "admin.sqlite3")),kind='settings')
_saved_settings = ADMIN_STORE.load()
if _saved_settings: CONFIG_DATA['settings'] = _saved_settings[0]['settings']

class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(ROOT),**kwargs)
    def log_message(self,format,*args):
        super().log_message('%s',re.sub(r'(/[^\s?]*)\?[^\s]*',r'\1?[redacted]',format%args))
    def end_headers(self):
        self.send_header('X-Content-Type-Options','nosniff')
        # Revalidate application assets so a reload cannot mix old cards with a new build.
        self.send_header('Cache-Control','no-store' if self.path.startswith('/api/') else 'no-cache')
        super().end_headers()
    def reply(self,value,status=200,category='request',failure=None):
        if status>=400 and isinstance(value,dict) and 'error' in value:
            value={**value,'reference':record_failure(self.command,self.path,status,category,failure)}
        body=json.dumps(value,allow_nan=False).encode()
        self.send_response(status);self.send_header('Content-Type','application/json')
        if len(body)>1024 and 'gzip' in self.headers.get('Accept-Encoding',''):
            body=gzip.compress(body,compresslevel=5);self.send_header('Content-Encoding','gzip');self.send_header('Vary','Accept-Encoding')
        self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def token(self):
        value=self.headers.get('Authorization','');return value[7:] if value.startswith('Bearer ') else ''
    def _sse_room(self,code,token,compact=False):
        try:
            r=ONLINE_SERVICE._room(code)
            with ONLINE_SERVICE.conds[r['code']]:
                p,s=ONLINE_SERVICE._player(r,token)
                ONLINE_SERVICE.recover_host(r,p['id'])
                ONLINE_SERVICE.refresh_draft_offer(r)
        except OnlineError as e:
            self.send_response(200);self.send_header('Content-Type','text/event-stream');self.send_header('Cache-Control','no-cache');self.end_headers()
            self.wfile.write(f"event: refused\ndata: {json.dumps(dict(error=str(e)))}\n\n".encode());self.wfile.flush();return
        # The stream closes on room exit; do not let browsers reuse that connection for a POST.
        self.send_response(200);self.send_header('Content-Type','text/event-stream');self.send_header('Cache-Control','no-cache');self.send_header('Connection','close');self.end_headers()
        self.connection.settimeout(20)
        cond=ONLINE_SERVICE.conds[r['code']];last_ver=-1;last_key=None
        try:
            while True:
                refused=False
                with cond:
                    if r.get('version',0)==last_ver:cond.wait(timeout=15)
                    try:
                        p,s=ONLINE_SERVICE._player(r,token)
                        ONLINE_SERVICE.recover_host(r,p['id'])
                    except OnlineError as e:
                        message=f"event: refused\ndata: {json.dumps(dict(error=str(e)))}\n\n".encode();refused=True
                    else:
                        ver=r.get('version',0)
                        key=('season',r.get('publicVersion',ver),p.get('seasonStep',0)) if r['phase'] in ('season','done') else ('room',ver,tuple(time.time()-q.get('lastSeen',0)<40 for q in r['players']))
                        last_ver=ver
                        if key!=last_key:
                            view=ONLINE_SERVICE.view(r,p['id'])
                            if compact and last_key is not None:
                                view.pop('cards',None)
                                view.pop('auctionTeams',None)
                            last_key=key
                            payload=json.dumps(view,allow_nan=False,separators=(',',':'))
                            message=f"data: {payload}\n\n".encode()
                        else:message=b": ping\n\n"
                    closed=r.get('closed')
                # A slow phone must not hold the simulation lock while data is sent.
                self.wfile.write(message);self.wfile.flush()
                if refused or closed:break
        except (BrokenPipeError,ConnectionResetError,OSError):pass
        self.close_connection=True
    def do_GET(self):
        parsed=urlparse(self.path);path=parsed.path;query=parse_qs(parsed.query)
        try:
            if path in ('/health','/api/health'):return self.reply(dict(ok=True,status='healthy',app='Powerplay',version='2026.2',timestamp=int(time.time()),rooms=len(AUCTION_ROOMS),onlineRooms=len(ONLINE_SERVICE.rooms),storage=AUCTION_SERVICE.storage_backend))
            if path=='/api/config':return self.reply(CONFIG_DATA)
            if path in ('/api/auction/room','/api/auction/poll','/api/auction/history'):
                version=int(query.get('version',['0'])[0]) if path.endswith('/poll') else None
                return self.reply(AUCTION_SERVICE.get(query.get('code',[''])[0],self.token(),version,history=path.endswith('/history')))
            m_ev=re.fullmatch(r'/api/rooms/([A-Za-z0-9]+)/events',path)
            if m_ev:return self._sse_room(m_ev.group(1),query.get('token',[''])[0],query.get('compact')==['1'])
            if path.startswith('/api/'):return self.reply(dict(error='Endpoint not found.'),404)
            m_join=re.fullmatch(r'/join/([A-Za-z]{5})',path)
            if m_join:
                self.send_response(302);self.send_header('Location',f"/app/#room-{m_join.group(1).upper()}");self.end_headers();return
            if path=='/app/privacy':self.path='/app/privacy.html';path='/app/privacy.html'
            from urllib.parse import unquote
            clean=unquote(path);target=(ROOT/clean.lstrip('/')).resolve()
            allowed=clean in ('/','/index.html','/favicon.ico') or clean.startswith(('/app/','/sim/'))
            if not allowed or not target.is_relative_to(ROOT) or any(x.startswith('.') for x in target.relative_to(ROOT).parts):return self.send_error(404)
            if target.is_file() and target.suffix in ('.json','.js','.mjs','.css','.html','.svg') and target.stat().st_size>1024 and 'gzip' in self.headers.get('Accept-Encoding',''):
                stat=target.stat();etag=f'"{stat.st_mtime_ns:x}-{stat.st_size:x}-gzip"'
                if self.headers.get('If-None-Match')==etag:
                    self.send_response(304);self.send_header('ETag',etag);self.send_header('Vary','Accept-Encoding');self.end_headers();return
                cached=ROOT/'.data/static-gzip'/target.relative_to(ROOT);cached=cached.with_name(cached.name+'.gz')
                comp=cached.read_bytes() if cached.is_file() and cached.stat().st_mtime_ns>=stat.st_mtime_ns else gzip.compress(target.read_bytes(),compresslevel=5)
                ctype=self.guess_type(str(target))
                self.send_response(200);self.send_header('ETag',etag);self.send_header('Content-Type',ctype);self.send_header('Content-Encoding','gzip');self.send_header('Vary','Accept-Encoding');self.send_header('Content-Length',str(len(comp)));self.end_headers();self.wfile.write(comp);return
            return super().do_GET()
        except (AuctionError,OnlineError) as e:return self.reply(dict(error=str(e)),e.status)
        except (ValueError,TypeError):return self.reply(dict(error='Invalid request.'),400)
        except DB_ERRORS:return self.reply(dict(error='Room storage is temporarily unavailable. Please retry.'),503)
        except Exception as error:return self.reply(dict(error='The request could not finish. Sync and try again.'),500,category='internal',failure=error)
    def do_HEAD(self):
        path=urlparse(self.path).path
        from urllib.parse import unquote
        clean=unquote(path);target=(ROOT/clean.lstrip('/')).resolve()
        if not (clean in ('/','/index.html','/favicon.ico') or clean.startswith(('/app/','/sim/'))) or not target.is_relative_to(ROOT) or any(x.startswith('.') for x in target.relative_to(ROOT).parts):return self.send_error(404)
        return super().do_HEAD()
    def list_directory(self,path):return self.send_error(404)
    def do_POST(self):
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=2000000:return self.reply(dict(error='Invalid request size.'),413)
            body=json.loads(self.rfile.read(size))
            if not isinstance(body,dict):raise ValueError()
            path=urlparse(self.path).path
            if path=='/api/admin':
                origin = self.headers.get('Origin')
                if urlparse('http://'+self.headers.get('Host','')).hostname not in ('localhost','127.0.0.1','::1'):
                    return self.reply(dict(error='Use localhost for admin settings.'),403)
                if not ipaddress.ip_address(self.client_address[0]).is_loopback or (origin and urlparse(origin).netloc != self.headers.get('Host')):
                    return self.reply(dict(error='Admin settings are available on this computer only.'),403)
                admin_key = os.environ.get('ADMIN_KEY','')
                if admin_key and not hmac.compare_digest(str(body.get('key','')),admin_key):
                    return self.reply(dict(error='Invalid admin passcode.'),403)
                if 'settings' in body:
                    if not isinstance(body['settings'],dict):raise ValueError()
                    try:proc = subprocess.run(['node',str(ROOT/'tools'/'admin_settings.mjs')],input=json.dumps(body['settings']),text=True,capture_output=True,timeout=15)
                    except (OSError,subprocess.TimeoutExpired):return self.reply(dict(error='Settings validation is unavailable. Check that Node.js is installed.'),503)
                    if proc.returncode:raise ValueError()
                    settings=json.loads(proc.stdout)
                    ADMIN_STORE.save(dict(code='settings',settings=settings))
                    CONFIG_DATA['settings']=settings
                return self.reply(dict(settings=CONFIG_DATA['settings']))
            if path=='/api/auction/create':return self.reply(AUCTION_SERVICE.create(body))
            if path=='/api/auction/join':return self.reply(AUCTION_SERVICE.join(body))
            if path=='/api/auction/act':return self.reply(AUCTION_SERVICE.act(body,self.token(),require_receipt=True))
            if path=='/api/session':return self.reply(ONLINE_SERVICE.create_session(body))
            if path=='/api/profile':return self.reply(ONLINE_SERVICE.profile(body))
            if path=='/api/rooms':return self.reply(ONLINE_SERVICE.create_room(body))
            if path=='/api/rooms/from-auction':return self.reply(ONLINE_SERVICE.create_room_from_auction(body,AUCTION_SERVICE,self.token()))
            if path=='/api/rooms/mine':return self.reply(ONLINE_SERVICE.my_rooms(body))
            if path=='/api/merge':return self.reply(dict(games=0))
            m_room=re.fullmatch(r'/api/rooms/([A-Za-z0-9]+)/(join|act|matches)',path)
            if m_room:
                code,sub=m_room.group(1),m_room.group(2)
                if sub=='join':return self.reply(ONLINE_SERVICE.join_room(code,body))
                if sub=='act':return self.reply(ONLINE_SERVICE.act(code,body,require_receipt=True))
                if sub=='matches':return self.reply(ONLINE_SERVICE.matches(code,body))
            return self.reply(dict(error='Endpoint not found.'),404)
        except (AuctionError,OnlineError) as e:return self.reply(dict(error=str(e)),e.status)
        except (ValueError,TypeError):return self.reply(dict(error='Invalid request.'),400)
        except DB_ERRORS:return self.reply(dict(error='Room storage is temporarily unavailable. Please retry.'),503)
        except Exception as error:return self.reply(dict(error='The request could not finish. Sync and try again.'),500,category='internal',failure=error)
class ThreadedTCPServer(socketserver.ThreadingMixIn,socketserver.TCPServer):
    allow_reuse_address=True
    daemon_threads=True
    # Browsers open many asset connections together, especially during room joins.
    request_queue_size=128
if __name__=='__main__':
    from tools.build_runtime_assets import build
    build()
    AUCTION_SERVICE.start()
    ONLINE_SERVICE.start()
    try:
        with ThreadedTCPServer(('',PORT),Handler) as httpd:
            print(f'Serving Powerplay at http://localhost:{PORT}',flush=True);httpd.serve_forever()
    finally:
        AUCTION_SERVICE.close()
        ONLINE_SERVICE.close()
        ADMIN_STORE.close()
