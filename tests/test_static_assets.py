"""Static gzip cache correctness, conditional requests, and safe invalidation."""
import gzip,os,sys,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import Request,urlopen
from urllib.error import HTTPError
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
class StaticAssets(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.temp=tempfile.TemporaryDirectory()
  os.environ.update(DATABASE_URL='',POWERPLAY_DB_PATH=cls.temp.name+'/auction.db',POWERPLAY_ONLINE_DB_PATH=cls.temp.name+'/online.db',POWERPLAY_ADMIN_DB_PATH=cls.temp.name+'/admin.db')
  import server
  from tools.build_runtime_assets import build
  build();cls.module=server;cls.http=server.ThreadedTCPServer(('127.0.0.1',0),server.Handler)
  cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True);cls.thread.start()
  cls.base=f'http://127.0.0.1:{cls.http.server_address[1]}'
 @classmethod
 def tearDownClass(cls):
  cls.http.shutdown();cls.http.server_close();cls.thread.join()
  cls.module.AUCTION_SERVICE.close();cls.module.ONLINE_SERVICE.close();cls.module.ADMIN_STORE.close();cls.temp.cleanup()
 def get(self,path,**headers):
  with urlopen(Request(self.base+path,headers={'Accept-Encoding':'gzip',**headers}),timeout=5) as r:return r.status,dict(r.headers),r.read()
 def test_precompressed_bytes_and_conditional_request(self):
  with patch('server.gzip.compress',side_effect=AssertionError('Static response recompressed')):
   status,headers,body=self.get('/sim/runtime-data.json')
   self.assertEqual(status,200);self.assertEqual(headers['Content-Encoding'],'gzip')
   self.assertEqual(gzip.decompress(body),(self.module.ROOT/'sim/runtime-data.json').read_bytes())
   with self.assertRaises(HTTPError) as error:self.get('/sim/runtime-data.json',**{'If-None-Match':headers['ETag']})
   self.assertEqual(error.exception.code,304)
   self.assertEqual(error.exception.headers['Vary'],'Accept-Encoding')
 def test_changed_source_invalidates_etag_and_stale_gzip(self):
  with tempfile.TemporaryDirectory(dir=self.module.ROOT/'app',prefix='verify-static-') as folder:
   target=Path(folder)/'sample.js';target.write_text('old '*400)
   cached=self.module.ROOT/'.data/static-gzip'/target.relative_to(self.module.ROOT);cached=cached.with_name(cached.name+'.gz');cached.parent.mkdir(parents=True,exist_ok=True)
   cached.write_bytes(gzip.compress(target.read_bytes()))
   try:
    _,first,_=self.get('/'+target.relative_to(self.module.ROOT).as_posix())
    target.write_text('new content '*400);os.utime(cached,(1,1))
    _,second,body=self.get('/'+target.relative_to(self.module.ROOT).as_posix(),**{'If-None-Match':first['ETag']})
    self.assertNotEqual(first['ETag'],second['ETag']);self.assertEqual(gzip.decompress(body),target.read_bytes())
   finally:cached.unlink();cached.parent.rmdir()
 def test_api_remains_uncached(self):
  with urlopen(self.base+'/api/config') as r:self.assertEqual(r.headers['Cache-Control'],'no-store')
if __name__=='__main__':unittest.main()
