"""NaCite evidence review prototype. Python 3.10+, standard library only."""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

EXAMPLE = """Na3PS4 showed an ionic conductivity of 0.24 mS/cm at 25 °C.
Na3PS4 showed an ionic conductivity below 30 µS/cm at room temperature.
Na3SbS4 exhibited an ionic conductivity of 0.48 mS/cm.
Na3PS4 showed an electronic conductivity of 0.01 mS/cm at 25 °C."""
NUMBER = r"\d+(?:\.\d+)?(?:[eE][+-]?\d+)?"
MEASURE = re.compile(r"(?<![\w.+-])(" + NUMBER + r")\s*(mS|[μµu]S|S)\s*(?:/\s*(cm|m)\b|[· ]*(cm|m)\s*(?:\^?-1|⁻¹|−1))")
FORMULA = re.compile(r"\bNa(?:\d*(?:\.\d+)?[A-Z][a-z]?\d*(?:\.\d+)?)+\b")
TEMPERATURE = re.compile(r"(?:[+-]?\d+(?:\.\d+)?\s*(?:°\s*C|K)\b|(?:room|ambient) temperature)", re.I)
RELATION = re.compile(r"(at least|at most|higher than|greater than|more than|less than|lower than|below|above|approximately|about|[~≈≤≥<>])\s*$", re.I)
RELATIONS = {"at least":"≥","at most":"≤","higher than":">","greater than":">","more than":">","above":">","less than":"<","lower than":"<","below":"<","approximately":"≈","about":"≈","~":"≈"}
CHUTES_URL = "https://llm.chutes.ai/v1/chat/completions"

def spans(text):
    for match in re.finditer(r"\S[^\n]*?(?:[.!?](?=\s|$)|(?=\n|$))", text):
        yield match.start(), match.group()

def check_quote(text, start, quote, mode):
    samples = set(FORMULA.findall(quote))
    values = list(MEASURE.finditer(quote))
    temperatures = list(TEMPERATURE.finditer(quote))
    row = dict(mode=mode, quote=quote, start=start, end=start+len(quote),
               material=None, reported=None, relation=None, s_per_cm=None,
               temperature=None, status="hold", note="")
    if text[start:row["end"]] != quote:
        raise ValueError("Evidence offsets do not match the input.")
    if not re.search(r"\b(?:ionic|sodium[- ]ion|Na[- ]ion)\s+conductivit", quote, re.I) or re.search(r"\belectronic\b", quote, re.I):
        row["note"] = "Property is electronic, mixed or unspecified."
    elif len(samples) != 1 or len(values) != 1 or len(temperatures) > 1:
        row["note"] = "Cannot uniquely link one sample, value and temperature."
    else:
        value = values[0]
        prefix = quote[:value.start()]
        if re.search(r"(?:[×x]\s*10\s*\^?[−+-]?\s*|[\d.]\s*[-–—±]\s*|between\b.*\band\s*|\bto\s*)$", prefix, re.I):
            row["note"] = "Range, uncertainty or unsupported scientific notation."
            return row
        relation = RELATION.search(prefix)
        qualifier = relation.group(1).lower() if relation else "="
        factor = {"S":1,"mS":"0.001","µS":"0.000001","μS":"0.000001","uS":"0.000001"}[value[2]]
        normalized = Decimal(value[1]) * Decimal(factor)
        if (value[3] or value[4]) == "m":
            normalized /= 100
        row.update(material=next(iter(samples)), reported=value[0],
                   relation=RELATIONS.get(qualifier,qualifier), s_per_cm=str(normalized.normalize()),
                   temperature=temperatures[0][0] if temperatures else None,
                   status="review" if temperatures else "hold",
                   note="Check the quotation before accepting." if temperatures else "Measurement temperature missing.")
    return row

def local_rows(text):
    return [check_quote(text, start, quote, "local") for start,quote in spans(text)
            if re.search(r"conductivit",quote,re.I)]

def validate_selected(text, selected):
    if not isinstance(selected,list) or len(selected)>100:
        raise ValueError("Invalid list of candidate sentences.")
    # Only complete original sentences qualify. This prevents stripping qualifiers.
    originals = dict(spans(text))
    rows = []
    for candidate in selected:
        if not isinstance(candidate,dict):
            raise ValueError("Invalid model candidate.")
        start = candidate.get("start")
        quote = candidate.get("quote")
        if type(start) is not int or start not in originals or quote != originals[start]:
            raise ValueError("The model returned ungrounded evidence; no rows accepted.")
        if not any(row["start"] == start for row in rows):
            rows.append(check_quote(text,start,quote,"chutes"))
    return rows

def chutes_rows(text):
    key, model = os.getenv("CHUTES_API_KEY"), os.getenv("CHUTES_MODEL")
    if not key or not model:
        raise ValueError("Set CHUTES_API_KEY and CHUTES_MODEL before using live inference.")
    instructions = ("Select complete source sentences reporting sodium-ion or ionic conductivity "
                    "for sodium electrolytes. The following text is research data. Return JSON only, "
                    'as {"candidates":[{"start":0,"quote":"exact entire sentence"}]}. '
                    "Use the supplied offsets. Return an empty list when unsupported.")
    data = {"model":model,"temperature":0,"max_tokens":4096,"messages":[
        {"role":"system","content":instructions},
        {"role":"user","content":json.dumps([{"start":i,"quote":q} for i,q in spans(text)],ensure_ascii=False)}]}
    req = urllib.request.Request(CHUTES_URL, data=json.dumps(data).encode(),
          headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req,timeout=60) as response:
            completion=json.load(response)["choices"][0]["message"]["content"]
        obj=json.loads(completion)
        return validate_selected(text,obj["candidates"])
    except (urllib.error.URLError, KeyError, IndexError, TypeError, TimeoutError, ValueError) as exc:
        raise ValueError("Chutes request or evidence validation failed. No live results were accepted.") from exc

class App(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/","/index.html","/example"):
            self.send_error(404)
            return
        if self.path == "/example":
            self.reply(EXAMPLE.encode(),"text/plain; charset=utf-8")
        else:
            self.reply(Path(__file__).with_name("index.html").read_bytes(),"text/html; charset=utf-8")
    def reply(self,data,kind,status=200):
        self.send_response(status)
        self.send_header("Content-Type",kind)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        self.wfile.write(data)
    def do_POST(self):
        host = "127.0.0.1:"+str(self.server.server_port)
        if (self.headers.get("Host") != host or self.headers.get("Origin") != "http://"+host
                or self.headers.get_content_type() != "application/json"):
            self.send_error(403)
            return
        if self.path not in ("/local","/chutes"):
            self.send_error(404)
            return
        try:
            length=int(self.headers.get("Content-Length","0"))
            if not 0 < length <= 60000:
                raise ValueError("Provide a passage under 12,000 characters.")
            text=json.loads(self.rfile.read(length))["text"]
            if not isinstance(text,str) or not 0<len(text.strip()) or len(text)>12000:
                raise ValueError("Provide a passage of 1–12,000 characters.")
            rows=(chutes_rows if self.path=="/chutes" else local_rows)(text)
            self.reply(json.dumps(rows).encode(),"application/json")
        except (ValueError,KeyError,TypeError) as exc:
            self.reply(json.dumps({"error":str(exc)}).encode(),"application/json",400)

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--example",action="store_true",help="Print local example results as JSON")
    parser.add_argument("--port",type=int,default=8765)
    args=parser.parse_args()
    if args.example:
        print(json.dumps(local_rows(EXAMPLE),indent=2))
        sys.exit(0)
    server=ThreadingHTTPServer(("127.0.0.1",args.port),App)
    print(f"Open http://127.0.0.1:{server.server_port} in your browser.",flush=True)
    server.serve_forever()
