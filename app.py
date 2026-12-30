"""The booking desk: a page that scores a reservation and says what drives the risk.

Standard library HTTP server, no framework. The model is loaded once at startup.

Routes
  GET  /                 the page
  GET  /static/<file>    css and js
  GET  /api/meta         the numbers from results.json plus the option lists
  POST /api/score        a booking in, a probability and the drivers out
"""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import joblib
import pandas as pd

ROOT = Path(__file__).parent
STATIC = ROOT / "static"
PORT = 8060

BUNDLE = joblib.load(ROOT / "model.joblib")
MODEL = BUNDLE["model"]
CLEAN = BUNDLE["clean"]
COLUMNS = BUNDLE["columns"]
CLEAN_COLUMNS = BUNDLE["clean_columns"]
RESULTS = json.loads((ROOT / "results.json").read_text(encoding="utf-8"))

MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]

OPTIONS = {
    "hotel": ["City Hotel", "Resort Hotel"],
    "meal": ["BB", "HB", "FB", "SC", "Undefined"],
    "market_segment": ["Online TA", "Offline TA/TO", "Direct", "Corporate", "Groups",
                       "Complementary", "Aviation", "Undefined"],
    "distribution_channel": ["TA/TO", "Direct", "Corporate", "GDS", "Undefined"],
    "deposit_type": ["No Deposit", "Non Refund", "Refundable"],
    "customer_type": ["Transient", "Transient-Party", "Contract", "Group"],
    "reserved_room_type": ["A", "B", "C", "D", "E", "F", "G", "H", "L", "P"],
    "assigned_room_type": ["A", "B", "C", "D", "E", "F", "G", "H", "I", "K", "L", "P"],
    "months": MONTHS,
}

# what a booking looks like when nothing is unusual, used to explain the score
TYPICAL = {
    "lead_time": 45.0, "stays_in_weekend_nights": 1.0, "stays_in_week_nights": 2.0,
    "adults": 2.0, "children": 0.0, "babies": 0.0, "previous_cancellations": 0.0,
    "previous_bookings_not_canceled": 0.0, "booking_changes": 0.0,
    "days_in_waiting_list": 0.0, "adr": 100.0, "required_car_parking_spaces": 0.0,
    "total_of_special_requests": 0.0, "is_repeated_guest": 0.0,
}

LABELS = {
    "lead_time": ("how far ahead it was booked", "كم يوم قبل الحجز"),
    "deposit_type": ("the deposit type", "نوع العربون"),
    "market_segment": ("the market segment", "شريحة السوق"),
    "previous_cancellations": ("earlier cancellations", "حجوزات ملغية قبل كده"),
    "total_of_special_requests": ("special requests", "طلبات خاصة"),
    "booking_changes": ("booking changes", "تعديلات على الحجز"),
    "customer_type": ("the customer type", "نوع العميل"),
    "adr": ("the nightly rate", "سعر الليلة"),
    "total_nights": ("the length of stay", "عدد الليالي"),
    "arrival_month_num": ("the month", "الشهر"),
}


def row_from(payload: dict) -> pd.DataFrame:
    month = payload.get("month") or "July"
    month_num = MONTHS.index(month) + 1 if month in MONTHS else 7
    weekend = float(payload.get("weekend_nights", 1))
    week = float(payload.get("week_nights", 2))
    adults = float(payload.get("adults", 2))
    children = float(payload.get("children", 0))
    babies = float(payload.get("babies", 0))
    row = {
        "hotel": payload.get("hotel", "City Hotel"),
        "meal": payload.get("meal", "BB"),
        "market_segment": payload.get("market_segment", "Online TA"),
        "distribution_channel": payload.get("distribution_channel", "TA/TO"),
        "deposit_type": payload.get("deposit_type", "No Deposit"),
        "customer_type": payload.get("customer_type", "Transient"),
        "reserved_room_type": payload.get("room_type", "A"),
        "assigned_room_type": payload.get("room_type", "A"),
        "lead_time": float(payload.get("lead_time", 45)),
        "stays_in_weekend_nights": weekend,
        "stays_in_week_nights": week,
        "adults": adults,
        "children": children,
        "babies": babies,
        "previous_cancellations": float(payload.get("previous_cancellations", 0)),
        "previous_bookings_not_canceled": 0.0,
        "booking_changes": float(payload.get("booking_changes", 0)),
        "days_in_waiting_list": 0.0,
        "adr": float(payload.get("adr", 100)),
        "required_car_parking_spaces": float(payload.get("parking", 0)),
        "total_of_special_requests": float(payload.get("special_requests", 0)),
        "is_repeated_guest": 1.0 if payload.get("repeated") else 0.0,
        "arrival_month_num": float(month_num),
        "total_nights": weekend + week,
        "total_guests": adults + children + babies,
    }
    return pd.DataFrame([row])


def probability(frame: pd.DataFrame, clean: bool = False) -> float:
    cols = CLEAN_COLUMNS if clean else COLUMNS
    return float(MODEL.predict_proba(frame[COLUMNS])[0, 1]) if not clean else float(CLEAN.predict_proba(frame[cols])[0, 1])


def drivers(frame: pd.DataFrame, base: float) -> list[dict]:
    """Nudge each feature to its ordinary value and keep the biggest moves."""
    out = []
    for key, typical in TYPICAL.items():
        if key in ("stays_in_weekend_nights", "stays_in_week_nights"):
            continue  # already represented by total_nights
        probe = frame.copy()
        probe[key] = typical
        moved = probability(probe)
        out.append({"key": key, "delta": round(100 * (base - moved), 1), "base": base, "moved": moved})
    for key, typical in (("deposit_type", "No Deposit"), ("market_segment", "Direct"),
                         ("customer_type", "Transient")):
        probe = frame.copy()
        probe[key] = typical
        moved = probability(probe)
        out.append({"key": key, "delta": round(100 * (base - moved), 1), "base": base, "moved": moved})
    out.sort(key=lambda d: -abs(d["delta"]))
    return [d for d in out if abs(d["delta"]) > 0.2][:3]


class Desk(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def send(self, body, status=200, ctype="application/json; charset=utf-8"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False)
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path in ("/", "/index.html"):
            return self.send((STATIC / "index.html").read_text(encoding="utf-8"), ctype="text/html; charset=utf-8")
        if url.path.startswith("/static/"):
            name = url.path.split("/")[-1]
            target = STATIC / name
            if not target.exists():
                target = ROOT / "fonts" / name
            if not target.exists():
                return self.send({"error": "not found"}, 404)
            if target.suffix == ".ttf":
                return self.send(target.read_bytes(), ctype="font/ttf")
            kind = {"css": "text/css; charset=utf-8", "js": "application/javascript; charset=utf-8"}.get(name.rsplit(".", 1)[-1], "text/plain; charset=utf-8")
            return self.send(target.read_text(encoding="utf-8"), ctype=kind)
        if url.path == "/api/meta":
            return self.send({"results": RESULTS, "options": OPTIONS})
        return self.send({"error": "not found"}, 404)

    def do_POST(self):
        url = urlparse(self.path)
        if url.path != "/api/score":
            return self.send({"error": "not found"}, 404)
        length = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            return self.send({"error": "bad json"}, 400)
        frame = row_from(payload)
        base = probability(frame)
        return self.send({
            "risk": round(100 * base, 1),
            "risk_without_deposit": round(100 * probability(frame, clean=True), 1),
            "drivers": drivers(frame, base),
        })


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Desk)
    print(f"booking desk on http://127.0.0.1:{PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
