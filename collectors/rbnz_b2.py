"""Read official RBNZ B2 daily-close xlsx without third-party dependencies.

A separate NZ bank-bill and OCR market monitor: no fabricated OCR meeting prices.
RBNZ permits measured automated download with registered-format User-Agent.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import io
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

URL="https://www.rbnz.govt.nz/-/media/project/sites/rbnz/files/statistics/series/b/b2/hb2-daily-close.xlsx"
UA="RBNZ-Automated-Agent/IndependentResearch/CentralBankMonitor"
DATA=Path(__file__).resolve().parents[1]/"data"/"rbnz_b2_latest.json"
NS="{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
TARGET={"B":"ocr_pct","F":"bank_bill_30d_pct","G":"bank_bill_60d_pct","H":"bank_bill_90d_pct"}

def parse_xlsx(binary):
    if not binary.startswith(b"PK\x03\x04"):
        raise ValueError("No valid XLSX data")
    with zipfile.ZipFile(io.BytesIO(binary)) as archive:
        raw=archive.read("xl/worksheets/sheet1.xml")
        strings=[]
        if "xl/sharedStrings.xml" in archive.namelist():
            root=ET.fromstring(archive.read("xl/sharedStrings.xml"))
            strings=["".join(n.itertext()) for n in root.findall(NS+"si")]
    root=ET.fromstring(raw)
    def cells(row):
        result={}
        for c in row.findall(NS+"c"):
            col=re.match(r"([A-Z]+)",c.attrib.get("r",""))
            if not col:continue
            val=c.find(NS+"v")
            if val is None:continue
            value=val.text or ""
            if c.attrib.get("t")=="s" and value.isdigit():
                k=int(value)
                value=strings[k] if k<len(strings) else ""
            result[col.group(1)]=value
        return result
    rows=root.findall(".//"+NS+"sheetData/"+NS+"row")
    headers=next((cells(r) for r in rows if r.attrib.get("r")=="2"),{})
    if not (headers.get("B")=="Official Cash Rate (OCR)"
            and headers.get("F")=="30 days"
            and headers.get("G")=="60 days"
            and headers.get("H")=="90 days"):
        raise ValueError("B2 column labels changed, refusing stale mapping")
    data=[]
    for row in rows:
        c=cells(row)
        try:
            serial=float(c["A"])
            if not 40000<serial<90000:continue
            day=(datetime(1899,12,30,tzinfo=timezone.utc)+timedelta(days=serial)).date()
            parsed={}
            for column,key in TARGET.items():
                val=c.get(column)
                number=float(val) if val not in (None,"") else None
                if number is not None and not 0<=number<=30:
                    raise ValueError("Out-of-range B2 rate")
                parsed[key]=number
            if parsed["ocr_pct"] is None:continue
            data.append({"date":day.isoformat(),**parsed})
        except (ValueError,TypeError,OverflowError,KeyError):
            continue
    dedup={record["date"]:record for record in data}
    values=sorted(dedup.values(),key=lambda x:x["date"])
    if not values:raise ValueError("No valid dated B2 rates")
    return values

def acquire():
    req=urllib.request.Request(URL,headers={"User-Agent":UA})
    with urllib.request.urlopen(req,timeout=30) as resp:
        binary=resp.read(3_000_000)
        if resp.status!=200:raise RuntimeError("HTTP "+str(resp.status))
    values=parse_xlsx(binary)
    latest=values[-1]
    if (datetime.now(timezone.utc).date()-datetime.fromisoformat(latest["date"]).date()).days>14:
        raise RuntimeError("B2 dataset stale by >14 days")
    anchor=datetime.fromisoformat(latest["date"]).date()-timedelta(days=7)
    candidates=[v for v in values if 0<=(anchor-datetime.fromisoformat(v["date"]).date()).days<=4]
    before=candidates[-1] if candidates else None
    deltas={}
    for key in TARGET.values():
        a=latest.get(key)
        b=before.get(key) if before else None
        deltas[key]=round((a-b)*100,2) if a is not None and b is not None else None
    return {"bank":"RBNZ","type":"official_b2_wholesale_rates_not_ocr_expectations",
            "source":"Reserve Bank of New Zealand, B2 daily close",
            "url":URL,"retrieved_at":datetime.now(timezone.utc).isoformat(),
            "asof":latest["date"],"previous_asof":before["date"] if before else None,
            "rates":{k:latest[k] for k in TARGET.values()},
            "weekly_change_bp":deltas,
            "note":"90-day bank bill yields incorporate credit and liquidity premiums; not OCR meeting pricing."}

def main():
    report=acquire()
    DATA.parent.mkdir(parents=True,exist_ok=True)
    if DATA.exists():
        try:
            old=json.loads(DATA.read_text(encoding="utf-8"))
            if old.get("asof")==report["asof"] and old.get("rates")==report["rates"]:
                print("RBNZ B2 unchanged as of "+report["asof"]+"; no commit")
                return
        except (ValueError,OSError):
            pass
    DATA.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(json.dumps({"asof":report["asof"],"previous_asof":report["previous_asof"],
                      "rates":report["rates"],"weekly_change_bp":report["weekly_change_bp"]},ensure_ascii=False))

if __name__=="__main__":
    main()
