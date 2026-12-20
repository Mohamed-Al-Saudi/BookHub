"""
Builds Website/data/books.json  (about 1000 books, 100 per category).

Source of truth:
  * Google Books API  -> title, author, cover image and the REAL retail price
                         (only books that are actually for sale are used).
  * Open Library      -> optional fallback (--fill-estimated) for categories
                         that cannot reach 100 priced books. Those books are
                         marked  "price_type": "estimated"  and shown with "~".

Usage:
    python seed_books.py                      # USD prices (most coverage)
    python seed_books.py --country EG         # try Egypt store (EGP), fewer books
    python seed_books.py --fill-estimated     # top up short categories

Optional (recommended, free): set GOOGLE_BOOKS_API_KEY to avoid rate limits.
    Windows PowerShell:  $env:GOOGLE_BOOKS_API_KEY="your_key"
    Linux / macOS:       export GOOGLE_BOOKS_API_KEY="your_key"
"""
import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

DATA_DIR = Path(__file__).parent / "data"
OUTPUT = DATA_DIR / "books.json"

GOOGLE_URL = "https://www.googleapis.com/books/v1/volumes"
OPENLIB_URL = "https://openlibrary.org/search.json"

TARGET_PER_CATEGORY = 100
PAGE_SIZE = 40          # Google Books maximum
PAGES_PER_QUERY = 3

# Several sub-topics per category so we can reach 100 unique books each.
CATEGORIES = {
    "Computer Science": [
        "algorithms", "data structures", "python programming",
        "operating systems", "computer networks", "database systems",
        "software engineering", "cybersecurity", "computer architecture",
        "web development", "java programming", "cloud computing",
        "compilers", "clean code",
    ],
    "Artificial Intelligence": [
        "artificial intelligence", "machine learning", "deep learning",
        "neural networks", "natural language processing",
        "computer vision", "reinforcement learning", "data science",
        "AI ethics", "robotics", "generative AI", "large language models",
    ],
    "Islamic Studies": [
        "Islamic studies", "Islamic jurisprudence fiqh", "hadith",
        "seerah prophet Muhammad", "Islamic spirituality", "Sufism",
        "Islamic ethics", "Islam", "Muslim history", "Islamic theology",
        "Islamic law", "Islamic finance",
    ],
    "Quran & Tafsir": [
        "Quran tafsir", "Quran translation", "Quran commentary",
        "Quranic studies", "tafsir Ibn Kathir", "Quran interpretation",
        "Surah Quran", "Quran tajweed recitation", "Quranic stories",
        "understanding the Quran", "Quran sciences",
    ],
    "Stories of the Prophets": [
        "stories of the prophets", "Prophet Ibrahim", "Prophet Musa Moses Islam",
        "Prophet Yusuf Joseph Quran", "Prophet Muhammad biography",
        "Qasas al-Anbiya", "Prophet Isa Jesus Islam", "Prophet Nuh Noah Islam",
        "Prophet Sulaiman Solomon Islam", "Islamic stories for children prophets",
        "Adam prophet Islam",
    ],
    "Stories of the Sahaba": [
        "companions of the Prophet", "Sahaba", "Abu Bakr", "Umar ibn al-Khattab",
        "Uthman ibn Affan", "Ali ibn Abi Talib", "Khadija", "Aisha",
        "Khalid ibn al-Walid", "rightly guided caliphs", "Bilal", "early Muslims",
    ],
    "Science": [
        "physics", "chemistry", "biology", "astronomy", "popular science",
        "evolution", "quantum physics", "neuroscience", "earth science",
        "cosmos universe", "genetics", "climate science",
    ],
    "History": [
        "world history", "ancient history", "Roman empire", "Ottoman empire",
        "Egypt history", "World War II", "medieval history", "American history",
        "Islamic civilization history", "Cold War", "ancient Egypt",
        "history of science",
    ],
    "Mathematics": [
        "calculus", "linear algebra", "statistics", "probability",
        "discrete mathematics", "number theory", "geometry",
        "history of mathematics", "differential equations",
        "mathematical proof", "mathematics puzzles",
    ],
    "Literature": [
        "classic novels", "poetry", "Shakespeare", "Arabic literature",
        "short stories", "Russian literature", "literary criticism",
        "fiction classics", "plays drama", "Naguib Mahfouz",
        "English literature", "world literature",
    ],
}


# --------------------------------------------------------------------------
# Network helper (the only function that touches the internet)
# --------------------------------------------------------------------------
def fetch_json(url, params, retries=4):
    full_url = f"{url}?{urlencode(params)}"
    request = Request(full_url, headers={"User-Agent": "BookHub/1.0"})

    for attempt in range(retries):
        try:
            with urlopen(request, timeout=30) as response:
                return json.load(response)
        except HTTPError as error:
            if error.code in (429, 500, 503) and attempt < retries - 1:
                wait = 3 * (attempt + 1)
                print(f"   ...server busy ({error.code}), waiting {wait}s")
                time.sleep(wait)
                continue
            if error.code in (403, 429):
                print("   !! Google Books quota reached. Set "
                      "GOOGLE_BOOKS_API_KEY (free) and run again.")
            else:
                print(f"   !! HTTP {error.code}")
            return None
        except (URLError, TimeoutError) as error:
            print(f"   !! Network error: {error}")
            if attempt < retries - 1:
                time.sleep(2)
                continue
            return None
    return None


# --------------------------------------------------------------------------
# Google Books (real prices)
# --------------------------------------------------------------------------
def google_search(query, start, country, api_key):
    params = {
        "q": query,
        "filter": "paid-ebooks",
        "printType": "books",
        "maxResults": PAGE_SIZE,
        "startIndex": start,
        "country": country,
        "fields": ("items(id,volumeInfo(title,authors,publishedDate,"
                   "imageLinks/thumbnail,infoLink),"
                   "saleInfo(saleability,retailPrice,listPrice))"),
    }
    if api_key:
        params["key"] = api_key
    data = fetch_json(GOOGLE_URL, params)
    return (data or {}).get("items", [])


def clean_cover(url):
    url = url.replace("http://", "https://").replace("&edge=curl", "")
    url = re.sub(r"zoom=\d", "zoom=2", url)
    return url


def parse_google_item(item):
    info = item.get("volumeInfo", {})
    sale = item.get("saleInfo", {})

    if sale.get("saleability") != "FOR_SALE":
        return None

    price = sale.get("retailPrice") or sale.get("listPrice") or {}
    amount = price.get("amount")
    currency = price.get("currencyCode")
    thumb = info.get("imageLinks", {}).get("thumbnail")
    authors = info.get("authors")
    title = (info.get("title") or "").strip()

    if not (amount and currency and thumb and authors and title):
        return None

    return {
        "gid": item["id"],
        "title": title,
        "author": ", ".join(authors[:2]),
        "cover": clean_cover(thumb),
        "year": (info.get("publishedDate") or "")[:4] or None,
        "price": round(float(amount), 2),
        "currency": currency,
        "price_type": "real",
        "source": info.get("infoLink", ""),
    }


def title_key(title):
    return re.sub(r"[^a-z0-9\u0600-\u06FF]+", "", title.lower())


# --------------------------------------------------------------------------
# Open Library (optional fallback, estimated price)
# --------------------------------------------------------------------------
def openlibrary_fill(topics, needed, seen, currency, fallback_price):
    found = []
    for topic in topics:
        if len(found) >= needed:
            break
        data = fetch_json(OPENLIB_URL, {
            "q": topic,
            "fields": "key,title,author_name,cover_i,first_publish_year",
            "limit": 100,
        })
        time.sleep(1)
        for doc in (data or {}).get("docs", []):
            if len(found) >= needed:
                break
            if not (doc.get("cover_i") and doc.get("author_name")
                    and doc.get("title")):
                continue
            key = title_key(doc["title"])
            if key in seen:
                continue
            seen.add(key)
            found.append({
                "title": doc["title"],
                "author": doc["author_name"][0],
                "cover": ("https://covers.openlibrary.org/b/id/"
                          f"{doc['cover_i']}-L.jpg"),
                "year": doc.get("first_publish_year"),
                "price": fallback_price,
                "currency": currency,
                "price_type": "estimated",
                "source": f"https://openlibrary.org{doc['key']}",
            })
    return found


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def build_catalog(country, fill_estimated, fallback_price):
    api_key = os.environ.get("GOOGLE_BOOKS_API_KEY")
    if not api_key:
        print("Tip: no GOOGLE_BOOKS_API_KEY set - you may hit rate limits.\n")

    books = []
    seen_ids, seen_titles = set(), set()
    currency = None

    for category, topics in CATEGORIES.items():
        print(f"\n== {category}")
        bucket = []

        for topic in topics:
            if len(bucket) >= TARGET_PER_CATEGORY:
                break

            for page in range(PAGES_PER_QUERY):
                items = google_search(topic, page * PAGE_SIZE,
                                      country, api_key)
                time.sleep(0.4)
                if not items:
                    break

                for item in items:
                    book = parse_google_item(item)
                    if not book:
                        continue

                    # One currency for the whole store.
                    currency = currency or book["currency"]
                    if book["currency"] != currency:
                        continue

                    tkey = title_key(book["title"])
                    if book["gid"] in seen_ids or tkey in seen_titles:
                        continue

                    seen_ids.add(book["gid"])
                    seen_titles.add(tkey)
                    book.pop("gid")
                    bucket.append(book)

                    if len(bucket) >= TARGET_PER_CATEGORY:
                        break
                if len(bucket) >= TARGET_PER_CATEGORY:
                    break

            print(f"   {topic:<40} total: {len(bucket)}")

        real = len(bucket)
        if real < TARGET_PER_CATEGORY and fill_estimated:
            extra = openlibrary_fill(
                topics, TARGET_PER_CATEGORY - real,
                seen_titles, currency or "USD", fallback_price)
            bucket.extend(extra)
            print(f"   + {len(extra)} estimated-price books from Open Library")

        print(f"   => {real} real-price, {len(bucket) - real} estimated")
        for book in bucket:
            book["category"] = category
        books.extend(bucket)

    for number, book in enumerate(books, start=1):
        book["id"] = number

    DATA_DIR.mkdir(exist_ok=True)
    with open(OUTPUT, "w", encoding="utf-8") as file:
        json.dump(books, file, ensure_ascii=False, indent=2)

    real_total = sum(b["price_type"] == "real" for b in books)
    print(f"\nTotal books : {len(books)}")
    print(f"Real prices : {real_total}")
    print(f"Currency    : {currency}")
    print(f"Saved to    : {OUTPUT}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--country", default="US",
                        help="Google Books store country, e.g. US, EG, GB")
    parser.add_argument("--fill-estimated", action="store_true",
                        help="top up short categories from Open Library")
    parser.add_argument("--fallback-price", type=float, default=9.99,
                        help="price used for estimated books")
    args = parser.parse_args()
    build_catalog(args.country, args.fill_estimated, args.fallback_price)
