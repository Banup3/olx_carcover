# OLX Car Cover Scraper

Scrapes OLX India search results (default: "car cover") using Selenium.

## Features
- Infinite scroll scraping
- Extracts title, price, location/time, URL, and image
- Saves results to CSV or JSONL in `output/`
- Command-line options

## Usage
```bash
pip install -r requirements.txt
python olx_scraper.py --query "car cover" --max-scrolls 5 --format csv --headless

## Push to GitHub

1. Create a new empty repo on GitHub (do not initialize with README).
2. In this folder, run:
```bash
git init
git add .
git commit -m "feat: OLX car cover scraper (Selenium)"
git branch -M main
git remote add origin <YOUR_REPO_URL>
git push -u origin main
```

## Notes
- OLX HTML changes occasionally. If something breaks, open DevTools and update the CSS selectors in the `SELECTORS` dict.
- Add delays and throttling as needed. Be a good netizen.
- Educational use only.
