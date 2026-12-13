# System rezerwacji sal — mikroserwisy

Aplikacja do wyszukiwania i rezerwowania sal uczelni w architekturze mikroserwisowej:
**osiem usług Django** (`users`, `rooms`, `guardians`, `reservations`, `decisions`,
`notifications`, `search`, `reports`), frontend **React + PrimeReact**, **Traefik**
jako brama API, **Consul** jako rejestr usług i **PostgreSQL** z osobnym schematem
dla każdej usługi.

Pełna dokumentacja techniczna jest w [docs/dokumentacja-techniczna.pdf](docs/dokumentacja-techniczna.pdf),
a indeks pozostałych dokumentów (instrukcja użytkownika, utrzymanie, API) w [docs/README.md](docs/README.md).

## Szybki start

Wymagany jest Docker z Docker Compose.

```bash
cp .env.example .env          # przed użyciem poza komputerem lokalnym zmień hasła i klucze
docker compose up -d --build
python scripts/seed_demo.py   # opcjonalnie: wydziały, sale, konta i rezerwacje demonstracyjne
```

| Adres | Zawartość |
|---|---|
| `http://localhost:8002/` | Aplikacja (frontend i API przez bramę) |
| `http://localhost:8500/` | Panel Consula: usługi, instancje, kontrole zdrowia |
| `http://localhost:8080/` | pgAdmin, po `docker compose --profile tools up -d pgadmin` |

Sale i kalendarz są dostępne bez logowania. Do administracji zaloguj się kontem
`DJANGO_SUPERUSER_USERNAME` / `DJANGO_SUPERUSER_PASSWORD` z pliku `.env`.
Skrypt `seed_demo.py` wypisuje na końcu loginy i hasła kont demonstracyjnych.

## Role

- **Student i gość:** wyszukiwanie oraz publiczny kalendarz bez logowania.
- **Pracownik:** wnioski o rezerwację (także przez zaznaczenie godzin w kalendarzu) i anulowanie własnych.
- **Opiekun sali:** zgłoszenia, decyzje, historia i raport zajętości przypisanych sal.
- **Administrator:** konta, sale, wyposażenie, przypisania opiekunów, raporty i historia powiadomień.
  Zatwierdzanie wniosków wymaga również przypisania administratora jako opiekuna sali.

Konta zakłada administrator w **Administracja → Użytkownicy → Dodaj użytkownika**.
Opcjonalne pierwsze konto pracownika można ustawić w `.env` przez `DJANGO_EMPLOYEE_USERNAME`,
`DJANGO_EMPLOYEE_PASSWORD` i `DJANGO_EMPLOYEE_EMAIL`; usługa `users` utworzy je przy starcie,
jeżeli nie istnieje.

Wniosek oczekujący blokuje termin do decyzji lub anulowania. Rezerwować można tylko terminy
w przyszłości, w jednym dniu, w godzinach 07:00–22:00. Publiczny kalendarz pokazuje wyłącznie
zajęte przedziały, bez tytułów i danych wnioskodawcy.

## Testy

Testy każdej usługi (Django, bez Dockera):

```powershell
$env:SERVICE_NAME = 'reservations'
python microservices/manage.py test microservices.reservations
```

Test przejścia przez bramę, Consul, bazę i osiem usług (tworzy dane testowe):

```bash
python scripts/smoke_microservices.py
```

Testy przeglądarkowe z atrapami API (Node.js 22.12+, przy działającym frontendzie):

```bash
cd frontend
npm ci
npx playwright install chromium
npm run test:e2e
```

## Praca nad frontendem

```bash
cd frontend
npm ci
npm run dev
```

Vite uruchamia interfejs na porcie 5173 i przekazuje `/api/` do `http://localhost:8002`
(zmienna `API_PROXY_TARGET` zmienia ten adres). Backend musi działać w Dockerze.

## Rozwiązywanie problemów

**`password authentication failed for user "postgres"` lub `role ... does not exist`.**
Wolumen `postgres_data` został utworzony wcześniej z innymi wartościami `DB_NAME`, `DB_USER`
lub `DB_PASS` niż obecne w `.env` (PostgreSQL czyta je tylko przy pierwszej inicjalizacji).
Przywróć poprzednie wartości albo, jeśli to lokalna baza do odtworzenia, usuń wolumen:
`docker compose down -v` i uruchom ponownie.

**Błąd pobierania obrazów przy `--build`.** Docker nie ma dostępu do sieci (np. DNS
w Docker Desktop). Zrestartuj Docker Desktop i ponów budowanie.

Więcej w [docs/utrzymanie.md](docs/utrzymanie.md). Stan projektu: [docs/status.md](docs/status.md).
