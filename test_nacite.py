import json
import io
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import nacite as n

class EvidenceTests(unittest.TestCase):
    def test_synthetic_batch(self):
        rows = n.local_rows(n.EXAMPLE)
        self.assertEqual([r["status"] for r in rows], ["review", "review", "hold", "hold"])
        self.assertEqual(rows[0]["s_per_cm"], "0.00024")
        self.assertEqual((rows[1]["relation"],rows[1]["temperature"]),("<","room temperature"))
        for row in rows:
            self.assertEqual(n.EXAMPLE[row["start"]:row["end"]],row["quote"])
    def test_unit_and_sample(self):
        text="Na3PS4 ionic conductivity was 1 S/m at 298 K."
        self.assertEqual(n.local_rows(text)[0]["s_per_cm"],"0.01")
        self.assertEqual(n.local_rows(text.replace("Na3PS4","Na3PS4 and Na3SbS4"))[0]["status"],"hold")
    def test_ranges(self):
        for value in ("1–2 mS/cm","1 to 2 mS/cm","1 ± 2 mS/cm"):
            row=n.local_rows(f"Na3PS4 ionic conductivity was {value} at 298 K.")[0]
            self.assertEqual(row["status"], "hold", value)
    def test_model_evidence(self):
        rows=n.local_rows(n.EXAMPLE)
        first=rows[0]
        valid={"start":first["start"],"quote":first["quote"]}
        self.assertEqual(n.validate_selected(n.EXAMPLE,[valid,valid])[0]["mode"],"chutes")
        for invalid in (dict(start=0,quote="fabricated"),dict(start=1,quote=first["quote"]),dict(start=0,quote=first["quote"][:-1])):
            with self.assertRaises(ValueError):
                n.validate_selected(n.EXAMPLE,[invalid])
    def test_local_api_and_missing_key(self):
        def request(method,path):
            body=json.dumps({"text":n.EXAMPLE}).encode() if method=="POST" else b""
            headers=(f"{method} {path} HTTP/1.0\r\nHost: 127.0.0.1:8765\r\n"
                     "Origin: http://127.0.0.1:8765\r\nContent-Type: application/json\r\n"
                     f"Content-Length: {len(body)}\r\n\r\n")
            incoming=io.BytesIO(headers.encode()+body)
            outgoing=io.BytesIO()
            socket=SimpleNamespace(makefile=lambda *args:incoming,sendall=outgoing.write)
            n.App(socket,("127.0.0.1",1234),SimpleNamespace(server_port=8765))
            return outgoing.getvalue().split(b"\r\n\r\n",1)
        self.assertIn(b"NaCite",request("GET","/")[1])
        self.assertEqual(len(json.loads(request("POST","/local")[1])),4)
        with patch.dict("os.environ",{"CHUTES_API_KEY":"","CHUTES_MODEL":""}):
            self.assertIn(b"400",request("POST","/chutes")[0].splitlines()[0])
