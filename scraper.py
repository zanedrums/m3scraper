#!/usr/bin/env python3
"""
M3List New Listing Alert
Scrapes m3list.com for new listings and sends email alerts.
Designed to run on a schedule (GitHub Actions, cron, etc.)
"""

import json
import os
import smtplib
import sys
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

# ─── CONFIG ────────────────────────────────────────────────────────────────────
# Set these as environment variables (GitHub Actions Secrets recommended)
EMAIL_SENDER   = os.environ.get("EMAIL_SENDER", "")      # your Gmail address
EMAIL_PASSWORD = os.environ.get("EMAIL_PASSWORD", "")    # Gmail App Password
EMAIL_RECIPIENT = os.environ.get("EMAIL_RECIPIENT", "")  # where alerts go

# Optionally filter by generation (leave empty to alert on ALL new listings)
# Examples: "E30", "E36", "E46", "E9X", "F80", "G80"
FILTER_GENERATION = os.environ.get("FILTER_GENERATION", "")

STATE_FILE = Path("known_listings.json")
TARGET_URL = "https://m3list.com/listings/?pagination=1&sort-by=newest&view=card"
# ───────────────────────────────────────────────────────────────────────────────


def load_known_ids() -> set:
    if STATE_FILE.exists():
        with open(STATE_FILE) as f:
            return set(json.load(f))
    return set()


def save_known_ids(ids: set):
    with open(STATE_FILE, "w") as f:
        json.dump(list(ids), f)


def scrape_listings() -> list[dict]:
    """Use Playwright to render the JS-heavy page and extract listing cards."""
    from playwright.sync_api import sync_playwright

    listings = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        print(f"Fetching {TARGET_URL} ...")
        page.goto(TARGET_URL, wait_until="networkidle", timeout=60000)

        # Wait for listing cards to appear
        try:
            page.wait_for_selector("article.listing-card, .listing-card, [class*='listing']", timeout=20000)
        except Exception:
            print("WARNING: Timed out waiting for listing cards. Page may have changed structure.")

        # Grab all listing links — m3list uses WordPress CPT links
        # Try multiple selectors to be resilient to layout changes
        cards = page.query_selector_all("article, .listing-card, .wp-block-post")

        for card in cards:
            listing = {}

            # Try to get the listing URL / ID
            link_el = card.query_selector("a[href*='/listing/'], a[href*='/listings/']")
            if not link_el:
                link_el = card.query_selector("a")
            if link_el:
                href = link_el.get_attribute("href") or ""
                if "m3list.com" in href or href.startswith("/"):
                    listing["url"] = href
                    # Use URL path as unique ID
                    listing["id"] = href.rstrip("/").split("/")[-1]

            # Try to grab title
            title_el = card.query_selector("h2, h3, .listing-title, [class*='title']")
            if title_el:
                listing["title"] = title_el.inner_text().strip()

            # Try to grab price
            price_el = card.query_selector("[class*='price'], .price")
            if price_el:
                listing["price"] = price_el.inner_text().strip()

            # Try to grab image
            img_el = card.query_selector("img")
            if img_el:
                listing["image"] = img_el.get_attribute("src") or ""

            if listing.get("id") and listing.get("url"):
                listings.append(listing)

        browser.close()

    print(f"Found {len(listings)} listings on page.")
    return listings


def matches_filter(listing: dict) -> bool:
    """Return True if listing passes the optional generation filter."""
    if not FILTER_GENERATION:
        return True
    gen = FILTER_GENERATION.upper()
    title = listing.get("title", "").upper()
    url = listing.get("url", "").upper()
    return gen in title or gen in url


def send_email_alert(new_listings: list[dict]):
    """Send an HTML email summarizing new listings."""
    if not EMAIL_SENDER or not EMAIL_PASSWORD or not EMAIL_RECIPIENT:
        print("ERROR: Email credentials not configured. Set EMAIL_SENDER, EMAIL_PASSWORD, EMAIL_RECIPIENT.")
        sys.exit(1)

    count = len(new_listings)
    subject = f"🚗 {count} New BMW M3 Listing{'s' if count > 1 else ''} on M3List!"

    # Build HTML body
    cards_html = ""
    for l in new_listings:
        title = l.get("title", "New Listing")
        url = l.get("url", TARGET_URL)
        price = l.get("price", "Price not listed")
        image = l.get("image", "")

        img_tag = f'<img src="{image}" style="max-width:300px;border-radius:8px;margin-bottom:8px;" /><br/>' if image else ""

        cards_html += f"""
        <div style="border:1px solid #ddd;border-radius:12px;padding:16px;margin-bottom:16px;background:#fff;">
            {img_tag}
            <h3 style="margin:0 0 6px 0;color:#1a1a1a;">{title}</h3>
            <p style="margin:0 0 10px 0;font-size:18px;font-weight:bold;color:#0066cc;">{price}</p>
            <a href="{url}" style="background:#0066cc;color:#fff;padding:10px 18px;border-radius:6px;
               text-decoration:none;font-weight:bold;">View Listing →</a>
        </div>
        """

    html_body = f"""
    <html><body style="font-family:Arial,sans-serif;background:#f4f4f4;padding:24px;">
        <div style="max-width:600px;margin:auto;">
            <h2 style="color:#1a1a1a;">🏎️ New BMW M3 Listings on M3List</h2>
            <p style="color:#555;">
                {count} new listing{'s' if count > 1 else ''} appeared since your last check.
                {f'Filtered to: <strong>{FILTER_GENERATION}</strong>' if FILTER_GENERATION else ''}
            </p>
            {cards_html}
            <p style="color:#999;font-size:12px;margin-top:24px;">
                <a href="{TARGET_URL}">View all listings on M3List</a> · 
                Alert generated by m3list-alert scraper
            </p>
        </div>
    </body></html>
    """

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = EMAIL_SENDER
    msg["To"] = EMAIL_RECIPIENT
    msg.attach(MIMEText(html_body, "html"))

    print(f"Sending email to {EMAIL_RECIPIENT} ...")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(EMAIL_SENDER, EMAIL_PASSWORD)
        smtp.sendmail(EMAIL_SENDER, EMAIL_RECIPIENT, msg.as_string())
    print("Email sent!")


def main():
    known_ids = load_known_ids()
    is_first_run = len(known_ids) == 0

    listings = scrape_listings()
    current_ids = {l["id"] for l in listings if l.get("id")}

    if is_first_run:
        print("First run — seeding known listings. No alert sent.")
        save_known_ids(current_ids)
        return

    new_listings = [l for l in listings if l.get("id") not in known_ids and matches_filter(l)]

    if new_listings:
        print(f"{len(new_listings)} new listing(s) found!")
        send_email_alert(new_listings)
        # Add newly seen IDs to known set
        save_known_ids(known_ids | current_ids)
    else:
        print("No new listings.")
        # Still update in case any disappeared and reappeared
        save_known_ids(known_ids | current_ids)


if __name__ == "__main__":
    main()
