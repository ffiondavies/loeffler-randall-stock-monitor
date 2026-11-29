
import os
import time
import re
import requests
from datetime import datetime, timezone

BASE = "https://loefflerrandall.com/en-gb"
PRODUCT = BASE + "/products/danny-brown-stretch-suede-boot"

SIZE = "8.5"
INTERVAL = 15

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

session = requests.Session()
session.headers.update({
    "User-Agent": "PersonalStockMonitor/1.0",
    "Accept": "application/json"
})

def notify(message):
    response = requests.post(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        json={
            "chat_id": CHAT_ID,
            "text": message,
            "disable_notification": False
        },
        timeout=15
    )
    response.raise_for_status()

def check_stock():
    response = session.get(PRODUCT + ".js", timeout=15)
    response.raise_for_status()
    product = response.json()

    matches = [
        variant for variant in product["variants"]
        if any(
            re.fullmatch(
                r"(?:US\s*)?8\.5",
                str(variant.get(option) or "").strip(),
                re.IGNORECASE
            )
            for option in ("option1", "option2", "option3")
        )
    ]

    if len(matches) != 1:
        raise ValueError("Cannot uniquely identify size US 8.5")

    return matches[0]

notify("Boot stock monitor is running. Watching US 8.5.")

last_available = False
delay = INTERVAL

while True:
    try:
        variant = check_stock()
        available = variant["available"] is True

        print(
            datetime.now(timezone.utc).isoformat(),
            f"US {SIZE}: {'IN STOCK' if available else 'Sold out'}",
            flush=True
        )

        if available and not last_available:
            cart_url = f"{BASE}/cart/{variant['id']}:1"

            notify(
                "YOUR BOOTS ARE BACK IN STOCK!\n\n"
                "Danny Brown Stretch Suede Boot\n"
                "US 8.5\n\n"
                f"BUY NOW: {cart_url}"
            )

        last_available = available
        delay = INTERVAL

    except requests.HTTPError as error:
        status = error.response.status_code
        print(f"HTTP error: {status}", flush=True)
        delay = min(max(delay * 2, 60), 3600)
        if status == 429:
            retry = error.response.headers.get("Retry-After", "")
            if retry.isdigit():
                delay = max(delay, int(retry))

    except Exception as error:
        print(type(error).__name__, flush=True)
        delay = min(max(delay * 2, 60), 3600)

    time.sleep(delay)
