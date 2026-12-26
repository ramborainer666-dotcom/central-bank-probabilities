"""One-shot diagnostic of unauthenticated Barchart NZ 90-day bank-bill quotes.

Does not bypass access controls or harvest protected endpoints. Does not publish
market prices or alter the existing RBNZ model. Zero third-party dependencies.
"""
import json
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone

SYMBOLS = ("BFH27", "BFM27", "BFU27", "BFZ27")


def inspect_page(body: str, status: int) -> dict:
    text = body.lower()
    blocked = (
        "verify that you're not a robot" in text
        or "javascript is disabled" in text
        or "captcha" in text
        or "access denied" in text
        or status in (202, 401, 403, 429)
    )
    return {
        "http_status": status,
        "blocked_or_js_required": blocked,
        "recognizable_nz_bill_page": bool(
            re.search(r"nz\s*90.day\s*b", body, re.IGNORECASE)
        ),
        "usable_structured_settlement_quote": False,
        "reason": (
            "Anti-bot/JavaScript/challenge or access restriction"
            if blocked else
            "No verified structured EOD settlement price and trade date exposed"
        ),
    }


def check(symbol: str) -> dict:
    url = f"https://www.barchart.com/futures/quotes/{symbol}/overview"
    req = urllib.request.Request(
        url, headers={"User-Agent": "CentralBankProbabilityMonitor/1.0 (availability-check)"}
    )
    try:
        with urllib.request.urlopen(req, timeout=16) as response:
            status = response.status
            body = response.read(500_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        status = error.code
        body = error.read(4000).decode("utf-8", "replace")
    except Exception as error:
        return {"symbol": symbol, "url": url, "accessible": False,
                "reason": f"{type(error).__name__}: {str(error)[:160]}"}
    return {"symbol": symbol, "url": url,
            "accessible": status == 200 and not inspect_page(body, status)["blocked_or_js_required"] and inspect_page(body, status)["recognizable_nz_bill_page"],
            **inspect_page(body, status)}


if __name__ == "__main__":
    print(json.dumps({
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "purpose": "Feasibility only; NOT a market-data collector",
        "contracts": [check(symbol) for symbol in SYMBOLS],
    }, indent=2, ensure_ascii=False))
