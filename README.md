# M3List New Listing Alert 🏎️

Automatically monitors [m3list.com](https://m3list.com/listings/?pagination=1&sort-by=newest&view=card) for new BMW M3 listings and sends you an email alert when one appears.

Uses **Playwright** (headless Chromium) to render the JS-powered listing page, and **GitHub Actions** to run every 30 minutes — completely free.

---

## Setup (15 minutes)

### 1. Fork / create this repo on GitHub
Put these three files in a new GitHub repo:
```
scraper.py
.github/workflows/alert.yml
```

### 2. Create a Gmail App Password
You need a **Gmail App Password** (not your regular password):
1. Go to [myaccount.google.com/security](https://myaccount.google.com/security)
2. Enable **2-Step Verification** if not already on
3. Search for "App Passwords" → Create one named "M3List Alert"
4. Copy the 16-character password

### 3. Add GitHub Secrets
In your repo: **Settings → Secrets and variables → Actions → New repository secret**

| Secret Name | Value |
|---|---|
| `EMAIL_SENDER` | your Gmail address (e.g. `you@gmail.com`) |
| `EMAIL_PASSWORD` | the 16-char App Password from step 2 |
| `EMAIL_RECIPIENT` | where alerts go (can be same as sender) |
| `FILTER_GENERATION` | *(optional)* e.g. `E46` or `F80` to only alert on one gen |

### 4. Enable GitHub Actions
- Go to **Actions** tab in your repo
- Click **"I understand my workflows, go ahead and enable them"**
- Optionally click **"Run workflow"** to test it immediately

### 5. First run behavior
The first run will **not** send an email — it just seeds the list of known listings. Every run after that will alert you to anything new.

---

## How it works

```
Every 30 min:
  1. Launch headless Chromium
  2. Load m3list.com/listings (waits for JS to render)
  3. Extract all listing IDs on page 1
  4. Compare against known_listings.json (cached between runs)
  5. If new listings found → send HTML email with title, price, photo, link
  6. Save updated state
```

---

## Running locally

```bash
pip install playwright
playwright install chromium

# Set env vars
export EMAIL_SENDER="you@gmail.com"
export EMAIL_PASSWORD="your-app-password"
export EMAIL_RECIPIENT="you@gmail.com"

python scraper.py
```

---

## Filtering by generation

Set the `FILTER_GENERATION` secret (or env var) to only get alerted on specific gens:

| Value | Matches |
|---|---|
| `E30` | 1986–1991 |
| `E36` | 1992–1999 |
| `E46` | 2000–2006 |
| `E9X` | 2007–2013 |
| `F80` | 2014–2018 |
| `G80` | 2020+ |

Leave it empty to get alerts for **all** new listings.

---

## Troubleshooting

**No listings found** — m3list may have changed their HTML structure. Open an issue or adjust the CSS selectors in `scraper.py` under `scrape_listings()`.

**Email not sending** — Double-check your App Password. Regular Gmail passwords won't work. Make sure 2FA is enabled.

**GitHub Actions not running** — GitHub may pause scheduled workflows on repos with no recent commits. Do a small commit or manually trigger the workflow to reactivate.
