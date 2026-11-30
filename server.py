import http.server
import socketserver
import mimetypes
import json
import os
import time
import sqlite3
from urllib.parse import urlparse, parse_qs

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
    if lot.get("overseas") and len([p for p in squad if p.get("overseas")]) >= 8:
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
    cat = lot.get("category", "")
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
    if code == "SRH" and ((lot.get("bat") or 0) >= 85):
        need_mul *= 1.2
    if code == "RCB" and ovr >= 85:
        need_mul *= 1.2

    purse_scale = min(1.35, max(0.65, f.get("purse", 0) / 50.0))
    final_val = base_val * need_mul * purse_scale
    final_val = min(final_val, max_available)
    return max(base_price, round(final_val, 2))


from pathlib import Path
from auction_service import AuctionService, AuctionError
ROOT = Path(__file__).resolve().parent
AUCTION_SERVICE = AuctionService(os.environ.get("POWERPLAY_DB_PATH", str(ROOT / ".data" / "auctions.sqlite3")), calculate_ai_valuation)
AUCTION_ROOMS = AUCTION_SERVICE.rooms
class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(ROOT),**kwargs)
    def end_headers(self):
        self.send_header('X-Content-Type-Options','nosniff')
        # Revalidate application assets so a reload cannot mix old cards with a new build.
        self.send_header('Cache-Control','no-store' if self.path.startswith('/api/') else 'no-cache')
        super().end_headers()
    def reply(self,value,status=200):
        body=json.dumps(value,allow_nan=False).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def token(self):
        value=self.headers.get('Authorization','');return value[7:] if value.startswith('Bearer ') else ''
    def do_GET(self):
        parsed=urlparse(self.path);path=parsed.path;query=parse_qs(parsed.query)
        try:
            if path in ('/health','/api/health'):return self.reply(dict(ok=True,status='healthy',app='Powerplay',version='2026.2',timestamp=int(time.time()),rooms=len(AUCTION_ROOMS),storage='sqlite'))
            if path=='/api/config':return self.reply(CONFIG_DATA)
            if path in ('/api/auction/room','/api/auction/poll','/api/auction/history'):
                version=int(query.get('version',['0'])[0]) if path.endswith('/poll') else None
                return self.reply(AUCTION_SERVICE.get(query.get('code',[''])[0],self.token(),version,history=path.endswith('/history')))
            if path.startswith('/api/'):return self.reply(dict(error='Endpoint not found.'),404)
            from urllib.parse import unquote
            clean=unquote(path);target=(ROOT/clean.lstrip('/')).resolve()
            allowed=clean in ('/','/index.html','/favicon.ico') or clean.startswith(('/app/','/sim/'))
            if not allowed or not target.is_relative_to(ROOT) or any(x.startswith('.') for x in target.relative_to(ROOT).parts):return self.send_error(404)
            return super().do_GET()
        except AuctionError as e:return self.reply(dict(error=str(e)),e.status)
        except (ValueError,TypeError):return self.reply(dict(error='Invalid request.'),400)
        except (sqlite3.Error,OSError):return self.reply(dict(error='Room storage is temporarily unavailable. Please retry.'),503)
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
            if path=='/api/auction/create':return self.reply(AUCTION_SERVICE.create(body))
            if path=='/api/auction/join':return self.reply(AUCTION_SERVICE.join(body))
            if path=='/api/auction/act':return self.reply(AUCTION_SERVICE.act(body,self.token()))
            return self.reply(dict(error='Endpoint not found.'),404)
        except AuctionError as e:return self.reply(dict(error=str(e)),e.status)
        except (ValueError,TypeError):return self.reply(dict(error='Invalid request.'),400)
        except (sqlite3.Error,OSError):return self.reply(dict(error='Room storage is temporarily unavailable. Please retry.'),503)
class ThreadedTCPServer(socketserver.ThreadingMixIn,socketserver.TCPServer):
    allow_reuse_address=True
    daemon_threads=True
if __name__=='__main__':
    AUCTION_SERVICE.start()
    try:
        with ThreadedTCPServer(('',PORT),Handler) as httpd:
            print(f'Serving Powerplay at http://localhost:{PORT}',flush=True);httpd.serve_forever()
    finally:AUCTION_SERVICE.close()
