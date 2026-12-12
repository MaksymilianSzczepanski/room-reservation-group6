"""Fill the running system with demo faculties, rooms, accounts and reservations.

Usage: API_URL=http://localhost:8002 python scripts/seed_demo.py
Reads DJANGO_SUPERUSER_USERNAME and DJANGO_SUPERUSER_PASSWORD from the environment or .env.

Everything goes through the API gateway, so the normal business rules apply
(guardians decide, reservations are only accepted for future dates, 07:00-22:00).
Running the script again does not duplicate rooms, accounts or reservations.
"""
import json
import os
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE = os.environ.get("API_URL", "http://localhost:8002").rstrip("/")
# Demo dates fall between December and March, when Warsaw uses CET (UTC+1).
WARSAW = timezone(timedelta(hours=1))

WORKER_PASSWORD = "Pracownik123!"
GUARDIAN_PASSWORD = "Opiekun123!"
STUDENT_PASSWORD = "Student123!"

FACULTIES = {
    "Wydział Matematyki i Informatyki": ("opiekun.wmi", "Marek", "Zieliński"),
    "Wydział Nauk Technicznych": ("opiekun.wnt", "Ewa", "Lewandowska"),
    "Wydział Humanistyczny": ("opiekun.wh", "Tomasz", "Kamiński"),
    "Wydział Biologii i Biotechnologii": ("opiekun.wbib", "Agnieszka", "Dąbrowska"),
    "Centrum Konferencyjne": ("opiekun.ck", "Paweł", "Szymański"),
}

# name, building, capacity, attributes, description
ROOMS = [
    ("WMI 1.05 Laboratorium komputerowe", "Wydział Matematyki i Informatyki", 24,
     ["Komputer", "Rzutnik", "Dostęp Wi-Fi", "Tablica"], "24 stanowiska z Linuxem i Windows, tablica interaktywna."),
    ("WMI 1.12 Laboratorium sieci", "Wydział Matematyki i Informatyki", 16,
     ["Komputer", "Dostęp Wi-Fi", "Tablica"], "Szafa z przełącznikami i routerami do ćwiczeń z sieci."),
    ("WMI 2.20 Sala seminaryjna", "Wydział Matematyki i Informatyki", 30,
     ["Rzutnik", "Tablica", "Dostęp Wi-Fi"], "Sala seminaryjna z ustawieniem w podkowę."),
    ("WMI Aula A", "Wydział Matematyki i Informatyki", 180,
     ["Rzutnik", "Nagłośnienie", "Kamera", "Dostęp Wi-Fi"], "Aula wykładowa z transmisją wykładów online."),
    ("WNT 0.14 Pracownia druku 3D", "Wydział Nauk Technicznych", 12,
     ["Drukarka 3D", "Komputer", "Dostęp Wi-Fi"], "Trzy drukarki 3D FDM i stanowiska CAD."),
    ("WNT 1.02 Laboratorium elektroniki", "Wydział Nauk Technicznych", 20,
     ["Komputer", "Tablica", "Rzutnik"], "Stanowiska z oscyloskopami i zasilaczami laboratoryjnymi."),
    ("WNT 2.10 Sala wykładowa", "Wydział Nauk Technicznych", 90,
     ["Rzutnik", "Nagłośnienie", "Tablica"], "Sala wykładowa z dwoma ekranami."),
    ("WH 105 Sala ćwiczeniowa", "Wydział Humanistyczny", 28,
     ["Rzutnik", "Tablica", "Dostęp Wi-Fi"], "Sala do zajęć językowych i ćwiczeń."),
    ("WH 210 Pracownia multimedialna", "Wydział Humanistyczny", 18,
     ["Komputer", "Kamera", "Nagłośnienie", "Dostęp Wi-Fi"], "Montaż audio i wideo, mikrofony studyjne."),
    ("WH Aula im. Kopernika", "Wydział Humanistyczny", 220,
     ["Rzutnik", "Nagłośnienie", "Kamera"], "Największa aula wydziału, scena i kabina tłumacza."),
    ("WBiB 1.08 Laboratorium mikroskopowe", "Wydział Biologii i Biotechnologii", 16,
     ["Mikroskop", "Komputer", "Rzutnik"], "16 mikroskopów z kamerami podłączonymi do rzutnika."),
    ("WBiB 2.03 Sala ćwiczeniowa", "Wydział Biologii i Biotechnologii", 32,
     ["Tablica", "Rzutnik"], "Sala do ćwiczeń audytoryjnych."),
    ("CK Sala konferencyjna Bursztynowa", "Centrum Konferencyjne", 60,
     ["Rzutnik", "Nagłośnienie", "Kamera", "Dostęp Wi-Fi"], "Sala konferencyjna z systemem do wideokonferencji."),
    ("CK Sala warsztatowa", "Centrum Konferencyjne", 25,
     ["Tablica", "Dostęp Wi-Fi"], "Mobilne stoły, flipcharty, możliwość podziału na grupy."),
]

WORKERS = [
    ("jan.kowalski", "Jan", "Kowalski"),
    ("anna.nowak", "Anna", "Nowak"),
    ("piotr.wisniewski", "Piotr", "Wiśniewski"),
    ("katarzyna.wojcik", "Katarzyna", "Wójcik"),
    ("michal.kaczmarek", "Michał", "Kaczmarek"),
]
STUDENT = ("student.demo", "Ola", "Studencka")

# room name, worker login, days after next Monday, start hour, hours, title, outcome, comment
RESERVATIONS = [
    ("WMI 1.05 Laboratorium komputerowe", "jan.kowalski", 0, 8, 2, "Programowanie w Pythonie — laboratorium", "approved", ""),
    ("WMI 1.05 Laboratorium komputerowe", "anna.nowak", 0, 12, 3, "Kolokwium z baz danych", "approved", "Proszę o zgłoszenie się po klucz 15 minut wcześniej."),
    ("WMI 1.05 Laboratorium komputerowe", "piotr.wisniewski", 1, 10, 2, "Warsztaty Docker dla doktorantów", "approved", ""),
    ("WMI 1.05 Laboratorium komputerowe", "katarzyna.wojcik", 2, 9, 4, "Hackathon wydziałowy", "rejected", "Sala zarezerwowana na egzamin poprawkowy — proponuję WMI 1.12."),
    ("WMI 1.05 Laboratorium komputerowe", "michal.kaczmarek", 3, 14, 2, "Konsultacje projektowe", "pending", ""),
    ("WMI 1.12 Laboratorium sieci", "jan.kowalski", 2, 9, 4, "Hackathon wydziałowy — sieci", "approved", ""),
    ("WMI 1.12 Laboratorium sieci", "anna.nowak", 4, 8, 2, "Sieci komputerowe — laboratorium", "approved", ""),
    ("WMI 2.20 Sala seminaryjna", "piotr.wisniewski", 1, 13, 2, "Seminarium dyplomowe", "approved", ""),
    ("WMI 2.20 Sala seminaryjna", "jan.kowalski", 8, 13, 2, "Seminarium dyplomowe", "pending", ""),
    ("WMI Aula A", "anna.nowak", 3, 10, 2, "Wykład: Systemy rozproszone", "approved", ""),
    ("WMI Aula A", "michal.kaczmarek", 7, 16, 3, "Dzień otwarty wydziału", "rejected", "Aula w tym terminie przechodzi przegląd nagłośnienia."),
    ("WNT 0.14 Pracownia druku 3D", "katarzyna.wojcik", 1, 9, 3, "Druk prototypów — projekt inżynierski", "approved", ""),
    ("WNT 0.14 Pracownia druku 3D", "piotr.wisniewski", 2, 12, 6, "Całodniowy druk modeli", "rejected", "Maksymalnie 3 godziny na grupę, proszę rozbić na dwa terminy."),
    ("WNT 0.14 Pracownia druku 3D", "jan.kowalski", 9, 10, 2, "Szkolenie BHP przy drukarkach", "pending", ""),
    ("WNT 1.02 Laboratorium elektroniki", "michal.kaczmarek", 0, 10, 3, "Elektronika cyfrowa — laboratorium", "approved", ""),
    ("WNT 1.02 Laboratorium elektroniki", "anna.nowak", 4, 12, 2, "Pomiary oscyloskopowe", "approved", ""),
    ("WNT 2.10 Sala wykładowa", "katarzyna.wojcik", 3, 8, 2, "Wykład: Mechanika", "approved", ""),
    ("WNT 2.10 Sala wykładowa", "jan.kowalski", 10, 18, 2, "Spotkanie koła naukowego", "rejected", "Budynek zamykany o 18:00 w okresie przerwy świątecznej."),
    ("WH 105 Sala ćwiczeniowa", "anna.nowak", 1, 8, 2, "Lektorat języka angielskiego", "approved", ""),
    ("WH 105 Sala ćwiczeniowa", "anna.nowak", 3, 8, 2, "Lektorat języka angielskiego", "approved", ""),
    ("WH 105 Sala ćwiczeniowa", "piotr.wisniewski", 4, 15, 2, "Debata oksfordzka", "pending", ""),
    ("WH 210 Pracownia multimedialna", "michal.kaczmarek", 2, 11, 3, "Nagranie podcastu uczelnianego", "approved", ""),
    ("WH Aula im. Kopernika", "katarzyna.wojcik", 7, 10, 4, "Konferencja studencka", "approved", "Proszę o kontakt z technikiem w sprawie mikrofonów."),
    ("WH Aula im. Kopernika", "jan.kowalski", 8, 17, 3, "Koncert chóru", "rejected", "Aula zarezerwowana na próbę generalną konferencji."),
    ("WBiB 1.08 Laboratorium mikroskopowe", "piotr.wisniewski", 0, 9, 3, "Histologia — ćwiczenia", "approved", ""),
    ("WBiB 1.08 Laboratorium mikroskopowe", "katarzyna.wojcik", 2, 13, 2, "Mikrobiologia — laboratorium", "approved", ""),
    ("WBiB 1.08 Laboratorium mikroskopowe", "anna.nowak", 9, 9, 2, "Pokaz dla licealistów", "pending", ""),
    ("WBiB 2.03 Sala ćwiczeniowa", "michal.kaczmarek", 1, 14, 2, "Genetyka — ćwiczenia audytoryjne", "approved", ""),
    ("CK Sala konferencyjna Bursztynowa", "jan.kowalski", 4, 10, 3, "Posiedzenie rady wydziału", "approved", ""),
    ("CK Sala konferencyjna Bursztynowa", "anna.nowak", 8, 9, 8, "Szkolenie z dydaktyki cyfrowej", "rejected", "Sala zajęta przez konferencję zewnętrzną."),
    ("CK Sala warsztatowa", "piotr.wisniewski", 3, 12, 3, "Warsztaty design thinking", "approved", ""),
    ("CK Sala warsztatowa", "katarzyna.wojcik", 10, 9, 2, "Spotkanie zespołu projektowego", "cancelled", ""),
]


def api(path, method="GET", data=None, token=None):
    request = Request(
        BASE + path, data=None if data is None else json.dumps(data).encode(), method=method,
        headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})},
    )
    try:
        with urlopen(request, timeout=15) as result:
            return json.load(result)
    except HTTPError as exc:
        raise RuntimeError(f"{method} {path}: HTTP {exc.code}: {exc.read().decode()}") from exc


def load_env():
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def login(username, password):
    return api("/api/users/login/", "POST", {"username": username, "password": password})["token"]


def ensure_user(admin, existing, username, first, last, password, student=False):
    if username not in existing:
        api("/api/users/", "POST", {"username": username, "password": password, "email": f"{username}@uniwrersu.example",
                                    "is_admin": False, "is_student": student}, admin)
        print(f"  + konto {username}")
    user = next((u for u in api("/api/users/", token=admin) if u["username"] == username))
    api(f"/api/users/{user['id']}/", "PATCH", {"first_name": first, "last_name": last}, admin)
    try:
        token = login(username, password)
    except RuntimeError:
        # Konto istniało wcześniej z innym hasłem: ustaw hasło demonstracyjne.
        api(f"/api/users/{user['id']}/", "PATCH", {"password": password}, admin)
        token = login(username, password)
    return user, token


def next_monday():
    today = datetime.now(WARSAW).date()
    return today + timedelta(days=7 - today.weekday())


def at(day: date, hour: int):
    return datetime(day.year, day.month, day.day, hour, tzinfo=WARSAW)


def main():
    load_env()
    admin = None
    for attempt in range(30):
        try:
            admin = login(os.environ["DJANGO_SUPERUSER_USERNAME"], os.environ["DJANGO_SUPERUSER_PASSWORD"])
            break
        except (RuntimeError, OSError):
            if attempt == 29:
                raise
            time.sleep(1)

    print("Wyposażenie")
    attributes = {item["name"]: item["id"] for item in api("/api/rooms/attributes/")}
    for name in sorted({attr for room in ROOMS for attr in room[3]} - set(attributes)):
        attributes[name] = api("/api/rooms/attributes/", "POST", {"name": name}, admin)["id"]
        print(f"  + {name}")

    print("Sale")
    rooms = {room["name"]: room for room in api("/api/rooms/")}
    for name, building, capacity, attrs, description in ROOMS:
        body = {"name": name, "building": building, "capacity": capacity, "description": description,
                "attribute_ids": [attributes[attr] for attr in attrs]}
        if name in rooms:
            rooms[name] = api(f"/api/rooms/{rooms[name]['id']}/", "PATCH", body, admin)
        else:
            rooms[name] = api("/api/rooms/", "POST", body, admin)
            print(f"  + {name} ({building})")

    print("Konta")
    existing = {u["username"] for u in api("/api/users/", token=admin)}
    workers = {}
    for username, first, last in WORKERS:
        workers[username] = ensure_user(admin, existing, username, first, last, WORKER_PASSWORD)
    guardians = {}
    for building, (username, first, last) in FACULTIES.items():
        guardians[building] = ensure_user(admin, existing, username, first, last, GUARDIAN_PASSWORD)
    ensure_user(admin, existing, *STUDENT, STUDENT_PASSWORD, student=True)

    print("Opiekunowie sal")
    assigned = {(item["user_id"], item["room_id"]) for item in api("/api/guardians/", token=admin)}
    for name, building, *_ in ROOMS:
        user = guardians[building][0]
        if (user["id"], rooms[name]["id"]) not in assigned:
            api("/api/guardians/", "POST", {"user_id": user["id"], "room_id": rooms[name]["id"]}, admin)
            print(f"  + {user['username']} -> {name}")

    print("Rezerwacje")
    seeded_rooms = {rooms[name]["id"] for name, *_ in ROOMS}
    if any(item["room_id"] in seeded_rooms for item in api("/api/reservations/", token=admin)):
        print("  Sale demonstracyjne mają już rezerwacje — pomijam, żeby nie tworzyć duplikatów.")
    else:
        monday = next_monday()
        counts = {}
        for room_name, worker, offset, hour, hours, title, outcome, comment in RESERVATIONS:
            day = monday + timedelta(days=offset)
            while day.weekday() >= 5:
                day += timedelta(days=1)
            token = workers[worker][1]
            item = api("/api/reservations/", "POST", {
                "room_id": rooms[room_name]["id"], "title": title,
                "start": at(day, hour).isoformat(), "end": at(day, hour + hours).isoformat(),
                "note": "Wniosek utworzony przez skrypt demonstracyjny.",
            }, token)
            building = next(room[1] for room in ROOMS if room[0] == room_name)
            if outcome in ("approved", "rejected"):
                api("/api/decisions/", "POST", {"reservation_id": item["id"], "status": outcome, "comment": comment},
                    guardians[building][1])
            elif outcome == "cancelled":
                api(f"/api/reservations/{item['id']}/", "DELETE", token=token)
            counts[outcome] = counts.get(outcome, 0) + 1
        labels = {"approved": "zatwierdzone", "rejected": "odrzucone", "pending": "oczekujące", "cancelled": "anulowane"}
        print("  " + ", ".join(f"{labels[key]}: {value}" for key, value in counts.items()))
        print(f"  Terminy od {monday.isoformat()} (najbliższy poniedziałek) przez kolejne dwa tygodnie.")

    print("\nKonta demonstracyjne")
    print(f"  pracownicy ({WORKER_PASSWORD}): " + ", ".join(name for name, *_ in WORKERS))
    print(f"  opiekunowie ({GUARDIAN_PASSWORD}): " + ", ".join(f"{g[0]} — {b}" for b, g in FACULTIES.items()))
    print(f"  student ({STUDENT_PASSWORD}): {STUDENT[0]}")


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as exc:
        sys.exit(f"Błąd: {exc}")
