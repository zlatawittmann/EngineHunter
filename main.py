import os
import json
import time
import requests
from bs4 import BeautifulSoup
from urllib.parse import quote

BOT_TOKEN = os.getenv("BOT_TOKEN")
CHAT_ID = os.getenv("CHAT_ID")
SEEN_FILE = "seen_jobs.json"

# Ort: "Nürnberg" (inkl. Umgebung) oder "Deutschland" für Remote/bundesweit
LOCATION = "Nürnberg"

# 1. Gezielte Suchanfragen an LinkedIn (nicht zu lang pro Zeile)
SEARCH_QUERIES = [
    "Praktikum Softwareentwicklung OR Python OR C++",
    "Praktikum DevOps OR Cloud OR Linux",
    "Junior DevOps OR Media Engineer",
    "Praktikum Data Analytics OR Business Intelligence OR SQL",
    "Praktikum Embedded OR Elektronik OR Medientechnik",
    "Praktikum Projektmanagement OR PMO OR Assistenz IT",
]

# 2. Mindestens eines dieser Themen-Wörter muss im Jobtitel stehen
INCLUDE_KEYWORDS = [
    # Software & Web
    "software", "entwickl", "developer", "python", "c++", "backend", "frontend",
    "fullstack", "web", "javascript", "informatik", "it-", " it ", "tech", "usability",
    # DevOps, Infra & Media
    "devops", "cloud", "linux", "docker", "kubernetes", "infrastructure", "infrastruktur",
    "system", "netzwerk", "network", "media", "medien", "broadcast", "streaming", "video",
    # Data & BI
    "data", "daten", "analytics", "business intelligence", "power bi", "sql",
    # Embedded & Hardware
    "embedded", "elektronik", "hardware", "iot", "sensor", "mikroelektronik", "physical",
    # Projektmanagement & Agile
    "projekt", "project", "pmo", "scrum", "agile", "kanban", "product", "produkt",
]

# 3. Mindestens eines dieser Level-Wörter muss im Titel stehen (filtert Mid/Senior raus)
LEVEL_KEYWORDS = [
    "praktik", "praxissemester", "intern", "werkstudent", "working student",
    "student", "junior", "assistenz", "assistant", "trainee", "einstieg", "associate",
]

# 4. Sofort rauswerfen, wenn eines dieser Wörter im Titel vorkommt
EXCLUDE_KEYWORDS = [
    "senior", "lead", "principal", "staff", "director", "head of", "chief",
    "architect", "architekt", "ausbildung", "azubi", "phd", "doktorand",
    "meister", "bauleiter", "verkauf", "pflege", "lager", "buchhaltung",
]


def load_seen():
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, "r", encoding="utf-8") as f:
            try:
                return set(json.load(f))
            except json.JSONDecodeError:
                return set()
    return set()


def save_seen(seen_set):
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(list(seen_set), f, indent=2)


def send_telegram(text):
    if not BOT_TOKEN or not CHAT_ID:
        print("BOT_TOKEN oder CHAT_ID nicht gesetzt – Telegram übersprungen")
        return False
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    resp = requests.post(url, json=payload, timeout=15)
    if resp.status_code != 200:
        print(f"Telegram Fehler: {resp.status_code} - {resp.text}")
        return False
    return True


def is_relevant(title: str) -> bool:
    t = f" {title.lower()} "
    if any(bad in t for bad in EXCLUDE_KEYWORDS):
        return False
    has_topic = any(kw in t for kw in INCLUDE_KEYWORDS)
    has_level = any(lvl in t for lvl in LEVEL_KEYWORDS)
    return has_topic and has_level


def fetch_jobs():
    all_jobs = []
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    for query in SEARCH_QUERIES:
        # f_TPR=r604800 = letzte 7 Tage; distance=50 = 50 km Umkreis
        url = (
            f"https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
            f"?keywords={quote(query)}&location={quote(LOCATION)}&distance=50&f_TPR=r604800"
        )
        try:
            response = requests.get(url, headers=headers, timeout=15)
            if response.status_code != 200:
                print(f"LinkedIn Status {response.status_code} für '{query}'")
                time.sleep(3)
                continue

            soup = BeautifulSoup(response.text, "html.parser")
            for card in soup.select("li"):
                title_el = card.select_one("h3.base-search-card__title")
                company_el = card.select_one("h4.base-search-card__subtitle")
                link_el = card.select_one("a.base-card__full-link")
                location_el = card.select_one("span.job-search-card__location")

                if title_el and link_el:
                    title = title_el.get_text(strip=True)
                    company = company_el.get_text(strip=True) if company_el else "Unbekannt"
                    loc = location_el.get_text(strip=True) if location_el else ""
                    link = link_el["href"].split("?")[0]

                    all_jobs.append({
                        "id": link,
                        "title": title,
                        "location": loc,
                        "company": company,
                        "link": link,
                    })
        except requests.RequestException as e:
            print(f"Netzwerkfehler bei '{query}': {e}")

        # Kurze Pause, damit LinkedIn uns nicht blockt (HTTP 429)
        time.sleep(2)

    return all_jobs


def main():
    seen = load_seen()
    jobs = fetch_jobs()
    print(f"Insgesamt geladen: {len(jobs)} Stellen")

    sent_count = 0
    for job in jobs:
        if job["id"] in seen:
            continue

        if is_relevant(job["title"]):
            loc_text = f" ({job['location']})" if job["location"] else ""
            msg = (
                f"🚀 <b>Neue passende Stelle!</b>\n\n"
                f"<b>Titel:</b> {job['title']}{loc_text}\n"
                f"<b>Firma:</b> {job['company']}\n"
                f"🔗 <a href='{job['link']}'>Auf LinkedIn öffnen</a>"
            )
            if send_telegram(msg):
                seen.add(job["id"])
                sent_count += 1
                time.sleep(0.5)  # Telegram Rate-Limit schonen

    save_seen(seen)
    print(f"Neu gesendet: {sent_count}")


if __name__ == "__main__":
    main()