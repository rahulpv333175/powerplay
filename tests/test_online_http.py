"""Integration test for Draft/League Multiplayer HTTP & SSE endpoints."""
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import Request, urlopen

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from online_service import OnlineService


class OnlineHttpTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        os.environ.update(DATABASE_URL="",POWERPLAY_DB_PATH=str(Path(cls.tmp.name)/"unused-auctions.sqlite3"),POWERPLAY_ONLINE_DB_PATH=str(Path(cls.tmp.name)/"unused-online.sqlite3"))
        global server
        import server
        cls.orig_online = server.ONLINE_SERVICE
        server.ONLINE_SERVICE = OnlineService(Path(cls.tmp.name) / "online.sqlite3")
        cls.httpd = server.ThreadedTCPServer(("127.0.0.1", 0), server.Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        server.ONLINE_SERVICE.db.close()
        server.ONLINE_SERVICE = cls.orig_online
        server.AUCTION_SERVICE.close()
        cls.orig_online.store.close()
        cls.tmp.cleanup()

    def post(self, path, body):
        if path.endswith('/act'):
            import secrets
            body=dict(body,requestId=secrets.token_hex(16),expectedVersion=server.ONLINE_SERVICE.rooms[path.split('/')[3]]['version'])
        req = Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(req, timeout=5) as res:
            return res.status, json.loads(res.read().decode())

    def test_create_join_draft_and_sse(self):
        st, s1 = self.post("/api/session", {"name": "Alice"})
        self.assertEqual(st, 200)
        st, s2 = self.post("/api/session", {"name": "Bob"})
        self.assertEqual(st, 200)

        st, prof = self.post("/api/profile", {"token": s1["token"]})
        self.assertEqual(st, 200)
        self.assertTrue(prof["accounts"])

        st, created = self.post("/api/rooms", {"token": s1["token"], "mode": "h2h"})
        self.assertEqual(st, 200)
        code = created["code"]
        self.assertEqual(len(code), 5)

        st, joined = self.post(f"/api/rooms/{code}/join", {"token": s2["token"]})
        self.assertEqual(st, 200)
        self.assertEqual(joined["code"], code)

        st, mine = self.post("/api/rooms/mine", {"token": s1["token"]})
        self.assertEqual(st, 200)
        self.assertEqual(len(mine["rooms"]), 1)

        with urlopen(f"http://127.0.0.1:{self.port}/api/rooms/{code}/events?token={s1['token']}", timeout=5) as sse:
            self.assertEqual(sse.headers.get("Connection"), "close")
            line = sse.readline().decode().strip()
            self.assertTrue(line.startswith("data: "))
            room = json.loads(line[6:])
            self.assertEqual(room["code"], code)
            self.assertEqual(len(room["players"]), 2)

        st, started = self.post(f"/api/rooms/{code}/act", {"token": s1["token"], "action": {"type": "start"}})
        self.assertEqual(st, 200)
        self.assertTrue(started["ok"])

        st, closed = self.post(f"/api/rooms/{code}/act", {"token": s1["token"], "action": {"type": "close"}})
        self.assertEqual(st, 200)


if __name__ == "__main__":
    unittest.main()
