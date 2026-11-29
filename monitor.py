
import os
import time
import re
import requests
from datetime import datetime, timezone

BASE = "https://loefflerrandall.com/en-gb"
SIZE = "8.5"
INTERVAL = 15

PRODUCTS = [
    {
        "name": "Danny Brown Stretch Suede Boot",
        "handle": "danny-brown-stretch-suede-boot"
    },
    {
        "name": "Danny Brown Leather Lug Boot",
        "handle": "danny-brown-leather-lug-boot"
    }
]

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"].strip()
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"].strip()

session = requests.Session()
session.headers.update({
    "User-Agent": "PersonalStockMonitor/1.0",
    "Accept": "application/json",
    "Accept-Language": "en-GB,en;q=0.9"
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
    if not response.ok:
        raise RuntimeError(
            f"Telegram error: {response.status_code}"
        )

def check_stock(product):
    url = f"{BASE}/products/{product['handle']}.js"

    response = session.get(url, timeout=15)
    response.raise_for_status()
    data = response.json()

    matches = [
        variant for variant in data["variants"]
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
        raise ValueError("Cannot uniquely identify US 8.5")

    return matches[0]

last_available = {
    product["handle"]: False
    for product in PRODUCTS
}

notify(
    "UK boot stock monitor is running!\n\n"
    "Monitoring both products in US 8.5:\n"
    "- Brown Stretch Suede Boot\n"
    "- Brown Leather Lug Boot"
)

delay = INTERVAL

while True:
    failed = False
    retry_after = 0

    for product in PRODUCTS:
        try:
            variant = check_stock(product)
            available = variant["available"] is True
            handle = product["handle"]
            name = product["name"]

            print(
                datetime.now(timezone.utc).isoformat(),
                f"{name} | US {SIZE} | "
                f"{'IN STOCK' if available else 'Sold out'}",
                flush=True
            )

            if available and not last_available[handle]:
                cart_url = (
                    f"{BASE}/cart/{variant['id']}:1"
                )
                product_url = (
                    f"{BASE}/products/{handle}"
                    f"?variant={variant['id']}"
                )

                notify(
                    "YOUR BOOTS ARE BACK IN STOCK!\n\n"
                    f"{name}\n"
                    f"Size: US {SIZE}\n"
                    "Store: UK\n\n"
                    f"BUY NOW: {cart_url}\n\n"
                    f"Product page: {product_url}"
                )

            last_available[handle] = available

        except requests.HTTPError as error:
            status = error.response.status_code
            print(
                f"{product['name']}: HTTP {status}",
                flush=True
            )
            failed = True

            if status == 429:
                retry = error.response.headers.get(
                    "Retry-After", ""
                )
                if retry.isdigit():
                    retry_after = int(retry)
                break

        except Exception as error:
            print(
                f"{product['name']}: "
                f"{type(error).__name__}",
                flush=True
            )
            failed = True

    if failed:
        delay = min(max(delay * 2, 60), 3600)
        delay = max(delay, retry_after)
    else:
        delay = INTERVAL

    time.sleep(delay)

