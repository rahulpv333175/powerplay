"""Bounded, payload-free API failure diagnostics. Never log request contents."""
import json,logging,os,re,secrets,time,traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path

def safe_route(path):
    path=path.split('?',1)[0]
    if re.fullmatch(r'/api/rooms/[A-Za-z0-9]+/(join|act|matches|events)',path):return re.sub(r'/rooms/[^/]+/', '/rooms/:room/',path)
    if path in ('/api/session','/api/profile','/api/rooms','/api/rooms/mine','/api/rooms/from-auction','/api/admin','/api/config','/api/health'):return path
    if re.fullmatch(r'/api/auction/(create|join|act|room|poll|history)',path):return path
    return '/other'

LOGGER=logging.getLogger('powerplay.failures');LOGGER.setLevel(logging.WARNING);LOGGER.propagate=False
if not LOGGER.handlers:
    LOGGER.addHandler(logging.StreamHandler())
    try:
        path=Path(os.environ.get('POWERPLAY_DIAGNOSTICS_PATH',str(Path(__file__).resolve().parent/'.data/diagnostics.log')))
        path.parent.mkdir(parents=True,exist_ok=True)
        LOGGER.addHandler(RotatingFileHandler(path,maxBytes=262144,backupCount=2,encoding='utf8'))
    except OSError:pass

def record_failure(method,path,status,category='request',failure=None):
    reference=secrets.token_hex(5)
    entry=dict(time=int(time.time()),reference=reference,method=method if method in ('GET','POST','HEAD') else 'OTHER',route=safe_route(path),status=int(status),category=category if category in ('request','internal') else 'internal')
    if failure is not None:
        entry['exception']=type(failure).__name__
        entry['frames']=[dict(file=Path(frame.filename).name,line=frame.lineno,function=frame.name) for frame in traceback.extract_tb(failure.__traceback__)[-4:]]
    try:LOGGER.warning(json.dumps(entry,separators=(',',':')))
    except OSError:pass
    return reference
