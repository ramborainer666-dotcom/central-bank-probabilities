"""One-shot official RBNZ B2 download and spreadsheet structure probe.

No market data are ingested into the live dashboard by this probe.
Complies with published RBNZ agent identifier; requests only one official file.
"""
import io
import json
import urllib.request
import zipfile
import xml.etree.ElementTree as ET

URL="https://www.rbnz.govt.nz/-/media/project/sites/rbnz/files/statistics/series/b/b2/hb2-daily-close.xlsx"
HEADERS={"User-Agent":"RBNZ-Automated-Agent/IndependentResearch/CentralBankMonitor"}
def probe():
    req=urllib.request.Request(URL,headers=HEADERS)
    try:
        with urllib.request.urlopen(req,timeout=25) as resp:
            body=resp.read(1200000)
            status=resp.status
            ctype=resp.headers.get("Content-Type","")
    except Exception as e:
        print(json.dumps({"status":"unavailable","error":str(e)[:250],"url":URL}))
        return
    good=status==200 and body.startswith(b"PK\x03\x04")
    summary={"http_status":status,"content_type":ctype,"bytes":len(body),
             "valid_xlsx":good,"url":URL}
    if good:
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            files=z.namelist()
            summary["sheets_xml"]=[x for x in files if x.startswith("xl/worksheets/sheet") and x.endswith(".xml")]
            if "xl/sharedStrings.xml" in files:
                root=ET.fromstring(z.read("xl/sharedStrings.xml"))
                ns={"x":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
                vals=["".join(n.itertext()) for n in root.findall("x:si",ns)]
                summary["matching_headers"]=[s[:160] for s in vals if any(k in s.lower() for k in ("bank bill","overnight","official cash","swap","30 day","60 day","90 day","90-day"))][:35]
            ns={"m":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
            strings=[]
            if "xl/sharedStrings.xml" in files:
                shared=ET.fromstring(z.read("xl/sharedStrings.xml"))
                strings=["".join(n.itertext()) for n in shared.findall("m:si",ns)]
            for sheet_path in summary["sheets_xml"]:
                doc=ET.fromstring(z.read(sheet_path))
                rows=doc.findall(".//m:sheetData/m:row",ns)
                sample=[]
                for rr in rows[:15]+rows[-3:]:
                    cells=[]
                    for c in rr.findall("m:c",ns)[:24]:
                        v=c.find("m:v",ns)
                        inline=c.find("m:is",ns)
                        value=v.text if v is not None else ("".join(inline.itertext()) if inline is not None else "")
                        if c.get("t")=="s" and value is not None and value.isdigit():
                            ix=int(value)
                            value=strings[ix] if ix<len(strings) else value
                        if value is not None and value!="":
                            cells.append([c.get("r"),str(value)[:85]])
                    if cells:sample.append(cells)
                summary.setdefault("sheet_samples",{})[sheet_path]=sample
    print(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=="__main__":
    probe()
