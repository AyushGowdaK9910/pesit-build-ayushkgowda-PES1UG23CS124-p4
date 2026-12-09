"""Pincode serviceability API.

Run:  python3 app.py
Try:  http://127.0.0.1:8000/serviceability?pincode=560067&cod_amount=1200
"""
import csv
import logging
import os
import re

from flask import Flask, jsonify, request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(BASE_DIR, "p4_pincodes.csv")
PINCODE_RE = re.compile(r"^[1-9][0-9]{5}$")

log = logging.getLogger("serviceability")
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")


def _parse_max_cod(raw):
    """Blank / non-numeric limit -> None (treated as 'no COD limit configured')."""
    raw = (raw or "").strip()
    if raw == "":
        return None
    try:
        value = float(raw)
    except ValueError:
        return None
    return value if value >= 0 else None


def _more_restrictive(a, b):
    """Merge two rows for the same pincode, keeping the safest answer."""
    if a["max_cod"] is None or b["max_cod"] is None:
        max_cod = None
    else:
        max_cod = min(a["max_cod"], b["max_cod"])
    return {
        "pincode": a["pincode"],
        "city": a["city"] or b["city"],
        "serviceable": a["serviceable"] and b["serviceable"],
        "cod_enabled": a["cod_enabled"] and b["cod_enabled"],
        "max_cod": max_cod,
    }


def load_pincodes(path=CSV_PATH):
    table = {}
    with open(path, newline="", encoding="utf-8") as f:
        for line_no, row in enumerate(csv.DictReader(f), start=2):
            pincode = (row.get("pincode") or "").strip()
            if not PINCODE_RE.match(pincode):
                log.warning("line %d: skipping invalid pincode %r", line_no, pincode)
                continue
            record = {
                "pincode": pincode,
                "city": (row.get("city") or "").strip(),
                "serviceable": (row.get("serviceable") or "").strip().upper() == "Y",
                "cod_enabled": (row.get("cod_allowed") or "").strip().upper() == "Y",
                "max_cod": _parse_max_cod(row.get("max_cod")),
            }
            if pincode in table:
                log.warning("line %d: duplicate pincode %s, keeping the more restrictive values",
                            line_no, pincode)
                record = _more_restrictive(table[pincode], record)
            table[pincode] = record
    log.info("loaded %d pincodes from %s", len(table), path)
    return table


def _num(x):
    return int(x) if x is not None and float(x).is_integer() else x


def check(table, pincode_raw, amount_raw):
    """Returns (http_status, body_dict)."""
    pincode = (pincode_raw or "").strip()
    if not pincode:
        return 400, {"error": "pincode query parameter is required"}
    if not PINCODE_RE.match(pincode):
        return 400, {"error": "pincode must be a 6-digit Indian pincode not starting with 0",
                     "pincode": pincode}

    amount = None
    amount_raw = (amount_raw or "").strip()
    if amount_raw:
        try:
            amount = float(amount_raw)
        except ValueError:
            return 400, {"error": "cod_amount must be a number", "cod_amount": amount_raw}
        if amount != amount or amount in (float("inf"), float("-inf")) or amount <= 0:
            return 400, {"error": "cod_amount must be a positive number", "cod_amount": amount_raw}

    body = {
        "pincode": pincode,
        "city": None,
        "serviceable": False,
        "cod_allowed": False,
        "cod_amount": _num(amount),
        "max_cod": None,
        "reason": None,
    }

    rec = table.get(pincode)
    if rec is None:
        body["reason"] = "Pincode not in our serviceability list, so we do not deliver there"
        return 200, body

    body["city"] = rec["city"]

    if not rec["serviceable"]:
        # max_cod stays None: a COD limit is meaningless where we don't deliver
        body["reason"] = "We do not deliver to this pincode"
        return 200, body
    body["serviceable"] = True
    body["max_cod"] = _num(rec["max_cod"])

    if not rec["cod_enabled"]:
        body["reason"] = "Cash on delivery is not available for this pincode"
    elif rec["max_cod"] is None:
        body["reason"] = "COD limit is not configured for this pincode, so COD is not allowed"
    elif rec["max_cod"] <= 0:
        body["reason"] = "COD limit for this pincode is 0, so COD is not allowed"
    elif amount is None:
        body["cod_allowed"] = True
        body["reason"] = None
        body["note"] = "No cod_amount given; COD is available up to max_cod"
    elif amount > rec["max_cod"]:
        body["reason"] = (f"COD amount {_num(amount)} exceeds the limit of "
                          f"{_num(rec['max_cod'])} for this pincode")
    else:
        body["cod_allowed"] = True
    return 200, body


def create_app(csv_path=CSV_PATH):
    app = Flask(__name__)
    app.json.sort_keys = False
    table = load_pincodes(csv_path)

    @app.get("/")
    def index():
        return (
            "<h3>Pincode serviceability API</h3>"
            "<form action='/serviceability'>"
            "Pincode <input name='pincode' value='560067'> "
            "COD amount <input name='cod_amount' value='1200'> "
            "<button>Check</button></form>"
            "<p>Example: <a href='/serviceability?pincode=560067&cod_amount=1200'>"
            "/serviceability?pincode=560067&amp;cod_amount=1200</a></p>"
        )

    @app.get("/serviceability")
    def serviceability():
        status, body = check(table, request.args.get("pincode"), request.args.get("cod_amount"))
        return jsonify(body), status

    @app.get("/health")
    def health():
        return jsonify({"status": "ok", "pincodes_loaded": len(table)})

    return app


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    create_app().run(host="127.0.0.1", port=port, debug=False)
