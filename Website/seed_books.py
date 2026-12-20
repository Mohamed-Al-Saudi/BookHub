import json
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)

OUTPUT = DATA_DIR / "books.json"

CATEGORIES = {
    "Computer Science": "computer science",
    "Artificial Intelligence": "artificial intelligence",
    "Islamic Studies": "Islamic studies",
    "Quran & Tafsir": "Quran commentary",
    "Stories of the Prophets": "stories of prophets Islam",
    "Stories of the Sahaba": "companions of prophet Muhammad",
    "Science": "science",
    "History": "history",
    "Mathematics": "mathematics",
    "Literature": "literature"
}

TARGET_PER_CATEGORY = 100


def search_books(subject, page):
    params = urlencode({
        "q": subject,
        "fields": "key,title,author_name,cover_i,first_publish_year",
        "limit": 100,
        "page": page
    })

    url = f"https://openlibrary.org/search.json?{params}"

    request = Request(
        url,
        headers={"User-Agent": "BookHub/1.0"}
    )

    with urlopen(request, timeout=30) as response:
        return json.load(response).get("docs", [])


def generate_catalog():
    books = []
    used_keys = set()

    for category, subject in CATEGORIES.items():
        count = 0
        print(f"\nLoading: {category}")

        for page in range(1, 11):
            try:
                results = search_books(subject, page)
            except Exception as error:
                print("Request failed:", error)
                break

            if not results:
                break

            for item in results:
                key = item.get("key")
                cover = item.get("cover_i")
                authors = item.get("author_name", [])

                if not key or not cover or not authors:
                    continue

                if key in used_keys:
                    continue

                book = {
                    "id": len(books) + 1,
                    "title": item["title"],
                    "author": authors[0],
                    "category": category,
                    "cover": (
                        "https://covers.openlibrary.org/"
                        f"b/id/{cover}-L.jpg"
                    ),
                    "year": item.get("first_publish_year"),
                    "price": 350,
                    "price_type": "estimated",
                    "source": f"https://openlibrary.org{key}"
                }

                books.append(book)
                used_keys.add(key)
                count += 1

                if count >= TARGET_PER_CATEGORY:
                    break

            if count >= TARGET_PER_CATEGORY:
                break

            time.sleep(1)

        print(f"Added {count} books")

    with open(OUTPUT, "w", encoding="utf-8") as file:
        json.dump(
            books,
            file,
            ensure_ascii=False,
            indent=2
        )

    print(f"\nTotal books: {len(books)}")
    print(f"Saved to: {OUTPUT}")


if __name__ == "__main__":
    generate_catalog()
