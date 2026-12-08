#!/usr/bin/env python3
"""Erstellt das Story-Bild mit den freien Plätzen von Pulse Pilates Atelier.

Aufruf: python3 tool/render_story.py [YYYY-MM-DD]
Ohne Datum: morgen (Europe/Zurich).
Schreibt stories/<datum>.jpg und gibt eine JSON-Zusammenfassung aus.
"""
import json
import sys
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

COMPANY = 5211  # bsport-ID von Pulse Pilates Atelier
API = "https://api.production.bsport.io/book/v1/offer/?company={c}&min_date={d}&max_date={d}"
ROOT = Path(__file__).resolve().parent.parent
TZ = ZoneInfo("Europe/Zurich")


def kurse(datum: str):
    with urllib.request.urlopen(API.format(c=COMPANY, d=datum), timeout=30) as r:
        data = json.load(r)
    rows = []
    for o in sorted(data.get("results", []), key=lambda o: o["date_start"]):
        start = datetime.fromisoformat(o["date_start"]).astimezone(TZ)
        if start.strftime("%Y-%m-%d") != datum:
            continue
        kap = o.get("effectif") or 0
        gebucht = o.get("validated_booking_count") or 0
        frei = 0 if o.get("full") else max(kap - gebucht, 0)
        rows.append({
            "time": start.strftime("%H:%M"),
            "kurs": (o.get("name_override") or o.get("activity_name") or "").strip(),
            "frei": frei,
            "gebucht": gebucht,
            "kapazitaet": kap,
        })
    return rows


def render(datum: str, rows, out: Path):
    from playwright.sync_api import sync_playwright
    logo = ROOT / "tool" / "logo.png"
    story = {
        "date": datum,
        "rows": [{"time": r["time"], "kurs": r["kurs"], "frei": str(r["frei"])} for r in rows],
        "logo": "logo.png" if logo.exists() else None,
    }
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception:
            browser = p.chromium.launch(executable_path="/usr/bin/google-chrome")
        page = browser.new_page(viewport={"width": 1080, "height": 1920})
        page.goto((ROOT / "tool" / "story.html").as_uri())
        page.evaluate("s => { window.STORY = s; start(); }", story)
        page.wait_for_function("window.DONE === true", timeout=15000)
        data_url = page.evaluate("document.getElementById('cv').toDataURL('image/jpeg', 0.92)")
        browser.close()
    import base64
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(base64.b64decode(data_url.split(",", 1)[1]))


def main():
    datum = sys.argv[1] if len(sys.argv) > 1 else (datetime.now(TZ) + timedelta(days=1)).strftime("%Y-%m-%d")
    rows = kurse(datum)
    out = ROOT / "stories" / f"{datum}.jpg"
    if rows:
        render(datum, rows, out)
    print(json.dumps({
        "datum": datum,
        "kurse": rows,
        "bild": str(out) if rows else None,
        "url": f"https://raw.githubusercontent.com/PulsePilatesAtelier/pulse-stories/main/stories/{datum}.jpg" if rows else None,
    }, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
