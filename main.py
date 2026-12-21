import os
import json
import requests
from bs4 import BeautifulSoup

BOT_TOKEN = os.getenv("BOT_TOKEN")
CHAT_ID = os.getenv("596895787")
SEEN_FILE = "seen_jobs.json"

# KeyWords
KEYWORDS = ["devops", "docker", "media", "broadcast", "linux", "ffmpeg", "praktikum", "intern"]


def load_seen():
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, "r") as f:
            return set(json.load(f))
    return set()


def save_seen(seen_set):
    with open(SEEN_FILE, "w") as f:
        json.dump(list(seen_set), f, indent=2)


def send_telegram(text):
    url = f"https://api.telegram.org/bot{9106162371:AAHCIHwUm7rODnG5QkK1OnfIfcMrgEfWqUY}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }
    requests.post(url, json=payload)


def fetch_jobs():
    """
    Пример парсинга. Замени URL и CSS-селекторы под нужный тебе сайт
    (или используй requests.get к RSS/JSON API).
    """
    jobs = []
    url = "https://example-job-board.com/jobs?q=devops+intern"
    headers = {"User-Agent": "Mozilla/5.0"}

    response = requests.get(url, headers=headers)
    soup = BeautifulSoup(response.text, "html.parser")

    # Ищем карточки вакансий (селекторы нужно подсмотреть через F12)
    for card in soup.select(".job-card"):
        title = card.select_one(".job-title").get_text(strip=True)
        link = card.select_one("a")["href"]
        company = card.select_one(".company").get_text(strip=True)

        jobs.append({"id": link, "title": title, "company": company, "link": link})
    return jobs


def main():
    seen = load_seen()
    new_jobs = fetch_jobs()

    for job in new_jobs:
        if job["id"] in seen:
            continue

        title_lower = job["title"].lower()
        # Простой фильтр по ключевым словам
        if any(kw in title_lower for kw in KEYWORDS):
            msg = (
                f"🚀 <b>Новая стажировка!</b>\n\n"
                f"<b>Должность:</b> {job['title']}\n"
                f"<b>Компания:</b> {job['company']}\n"
                f"🔗 <a href='{job['link']}'>Открыть и откликнуться</a>"
            )
            send_telegram(msg)

        seen.add(job["id"])

    save_seen(seen)


if __name__ == "__main__":
    main()