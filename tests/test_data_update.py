import json
import tempfile
import unittest
from pathlib import Path
from test_local_server import package
from app_update import install_update, UpdateError

def report(timestamp, bank="FED"):
    return {"bank":bank,"meeting_date":"2027-01-27","source":"test","retrieved_at":timestamp}
def latest(timestamp, banks=("FED", "BOE")):
    return {"retrieved_at":timestamp,"records":[report(timestamp,b) for b in banks]}
class DataUpdates(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        (self.root/"dashboard").mkdir()
        (self.root/"dashboard"/"index.html").write_text("old")
        self.old="2026-12-26T19:00:00Z";self.new="2026-12-27T19:00:00Z"
        self.payload=package({"data/latest.json":json.dumps(latest(self.old)),
                              "data/history.json":json.dumps([report(self.old)]),
                              "data/rbnz_b2_latest.json":json.dumps({"asof":"2026-12-23"})})
        install_update(self.payload,self.root)
        (self.root/"data"/"settings.json").write_text('{"mine":true}')
    def tearDown(self):
        self.temp.cleanup()
    def test_repeat_is_noop(self):
        self.assertEqual(install_update(self.payload,self.root)["status"],"up_to_date")
    def test_same_release_new_data(self):
        payload=package({"data/latest.json":json.dumps(latest(self.new)),
                         "data/history.json":json.dumps([report(self.old),report(self.new)]),
                         "data/rbnz_b2_latest.json":json.dumps({"asof":"2026-12-24"}),
                         "data/settings.json":'{"mine":false}'})
        self.assertEqual(install_update(payload,self.root)["status"],"installed")
        self.assertEqual(json.loads((self.root/"data/latest.json").read_text())["retrieved_at"],self.new)
        self.assertEqual((self.root/"data/settings.json").read_text(),'{"mine":true}')
        self.assertEqual(install_update(payload,self.root)["status"],"up_to_date")
    def test_stale_bank_prevents_overwrite(self):
        data=latest(self.new);data["records"][1]["retrieved_at"]="2026-12-25T19:00:00Z"
        payload=package({"data/latest.json":json.dumps(data),"data/history.json":json.dumps([report(self.old)])})
        with self.assertRaisesRegex(UpdateError,"Ältere oder fehlende Daten"):
            install_update(payload,self.root)
        self.assertEqual(json.loads((self.root/"data/latest.json").read_text())["retrieved_at"],self.old)
    def test_independent_feed_old(self):
        payload=package({"data/latest.json":json.dumps(latest(self.new)),
                         "data/history.json":json.dumps([report(self.old),report(self.new)]),
                         "data/rbnz_b2_latest.json":json.dumps({"asof":"2026-12-22","retrieved_at":self.new})})
        with self.assertRaisesRegex(UpdateError,"B2"):
            install_update(payload,self.root)
        self.assertEqual(json.loads((self.root/"data/rbnz_b2_latest.json").read_text())["asof"],"2026-12-23")
    def test_history_loss(self):
        payload=package({"data/latest.json":json.dumps(latest(self.new)),"data/history.json":json.dumps([report(self.new)])})
        with self.assertRaisesRegex(UpdateError,"unvollständige Historie"):
            install_update(payload,self.root)
    def test_same_day_release_downgrade(self):
        html=self.root/"dashboard/index.html"
        html.write_text('<meta name="dashboard-release" content="2026-12-27-manual-update-architecture-2">')
        blob=package({"dashboard/index.html":'<meta name="dashboard-release" content="2026-12-27-manual-update-architecture-1">'})
        with self.assertRaisesRegex(UpdateError,"ältere Dashboard-Version"):
            install_update(blob,self.root)
    def test_real_http_accepts_same_release_and_exact_repeat(self):
        import http.client
        import threading
        from http.server import ThreadingHTTPServer
        from unittest.mock import patch
        import local_server
        payload=package({"data/latest.json":json.dumps(latest(self.new)),
                         "data/history.json":json.dumps([report(self.old),report(self.new)]),
                         "data/rbnz_b2_latest.json":json.dumps({"asof":"2026-12-24"})})
        with patch.object(local_server,"ROOT",self.root), patch.object(local_server,"UPDATE_STATE",{}):
            server=ThreadingHTTPServer(("127.0.0.1",0),local_server.Handler)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                def post():
                    conn=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=4)
                    try:
                        conn.request("POST","/api/install-update",body=payload,headers={
                            "Host":"127.0.0.1:8766","Origin":"http://127.0.0.1:8766",
                            "Content-Type":"application/zip","X-Update-Token":local_server.UPDATE_TOKEN})
                        resp=conn.getresponse();return resp.status,json.loads(resp.read())
                    finally:
                        conn.close()
                code,result=post()
                self.assertEqual((code,result["status"]),(200,"installed"))
                code,result=post()
                self.assertEqual((code,result["status"]),(200,"up_to_date"))
            finally:
                server.shutdown();server.server_close();thread.join(timeout=3)
