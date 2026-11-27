"""Fetch today's Nasugbu weather + PHP/USD rate, append to CSV, redraw chart + README."""
import csv, json, os, urllib.request
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV = os.path.join(ROOT, "data", "daily.csv")
FIELDS = ["date_utc", "temp_max_c", "temp_min_c", "rain_mm", "usd_php"]
PHT = timezone(timedelta(hours=8))


def get(url):
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r)


def fetch():
    w = get("https://api.open-meteo.com/v1/forecast?latitude=14.07&longitude=120.63"
            "&daily=temperature_2m_max,temperature_2m_min,precipitation_sum"
            "&timezone=Asia%2FManila&forecast_days=1")["daily"]
    fx = get("https://open.er-api.com/v6/latest/USD")
    if fx.get("result") != "success":
        raise RuntimeError("exchange rate API failed")
    return {
        "date_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "temp_max_c": w["temperature_2m_max"][0],
        "temp_min_c": w["temperature_2m_min"][0],
        "rain_mm": w["precipitation_sum"][0],
        "usd_php": round(fx["rates"]["PHP"], 4),
    }


def load():
    if not os.path.exists(CSV):
        return []
    with open(CSV, newline="") as f:
        return list(csv.DictReader(f))


def save(rows):
    with open(CSV, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=FIELDS)
        wr.writeheader()
        wr.writerows(rows)


def sparkline(values, color, w=720, h=160, pad=24):
    if len(values) < 2:
        values = values * 2
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1
    step = (w - 2 * pad) / (len(values) - 1)
    pts = " ".join(f"{pad + i * step:.1f},{h - pad - (v - lo) / span * (h - 2 * pad):.1f}"
                   for i, v in enumerate(values))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
            f'<rect width="100%" height="100%" rx="12" fill="#0d1117"/>'
            f'<polyline fill="none" stroke="{color}" stroke-width="2.5" stroke-linejoin="round" points="{pts}"/>'
            f'<text x="{pad}" y="18" fill="#8b949e" font-family="sans-serif" font-size="12">max {hi}</text>'
            f'<text x="{pad}" y="{h - 6}" fill="#8b949e" font-family="sans-serif" font-size="12">min {lo}</text>'
            f'</svg>')


HOURLY = os.path.join(ROOT, "data", "hourly.csv")


def log_hourly(usd_php):
    c = get("https://api.open-meteo.com/v1/forecast?latitude=14.07&longitude=120.63"
            "&current=temperature_2m,relative_humidity_2m,wind_speed_10m")["current"]
    new = not os.path.exists(HOURLY)
    with open(HOURLY, "a", newline="") as f:
        wr = csv.writer(f)
        if new:
            wr.writerow(["time_utc", "temp_c", "humidity_pct", "wind_kmh", "usd_php"])
        wr.writerow([datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
                     c["temperature_2m"], c["relative_humidity_2m"], c["wind_speed_10m"], usd_php])


def main():
    rows = [r for r in load() if r["date_utc"] != datetime.now(timezone.utc).strftime("%Y-%m-%d")]
    today = fetch()
    rows.append({k: str(v) for k, v in today.items()})
    save(rows)
    log_hourly(today["usd_php"])

    last = rows[-90:]
    with open(os.path.join(ROOT, "data", "usd_php.svg"), "w") as f:
        f.write(sparkline([float(r["usd_php"]) for r in last], "#3fb950"))
    with open(os.path.join(ROOT, "data", "temp.svg"), "w") as f:
        f.write(sparkline([float(r["temp_max_c"]) for r in last], "#f78166"))

    recent = "\n".join(f"| {r['date_utc']} | {r['temp_max_c']} / {r['temp_min_c']} | {r['rain_mm']} | {r['usd_php']} |"
                       for r in reversed(rows[-7:]))
    updated = datetime.now(PHT).strftime("%b %d, %Y %I:%M %p PHT")
    with open(os.path.join(ROOT, "README.md"), "w", encoding="utf-8") as f:
        f.write(f"""# PH Daily Pulse

Hourly automated snapshot of **Nasugbu, Batangas weather** and the **USD → PHP exchange rate**, collected by GitHub Actions.

_Last updated: {updated} · {len(rows)} days tracked_

## USD → PHP (last 90 days)
![USD/PHP](data/usd_php.svg)

## Max temperature °C (last 90 days)
![Temperature](data/temp.svg)

## Last 7 days
| Date (UTC) | Temp max / min °C | Rain mm | 1 USD in PHP |
|---|---|---|---|
{recent}

Data: [Open-Meteo](https://open-meteo.com) · [ExchangeRate-API](https://www.exchangerate-api.com). Daily history in [`data/daily.csv`](data/daily.csv), hourly readings in [`data/hourly.csv`](data/hourly.csv).
""")
    print(f"ok {today}")


if __name__ == "__main__":
    main()
