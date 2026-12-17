# Tour Booking Widget

[![Python](https://img.shields.io/badge/python-3.9%2B-blue?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104-%00030A?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![CI](https://github.com/Fararouille/tour-booking-widget/actions/workflows/ci.yml/badge.svg)](https://github.com/Fararouille/tour-booking-widget/actions/workflows/ci.yml)

A self-hosted, embeddable **tour booking widget** with a full admin panel. Define your tour programs (dates, vehicles, hotels, activities), then drop a single snippet into any website — visitors pick a date, see live pricing, and submit a booking.

Built with **FastAPI + SQLite**, zero external services required.

## Features

- 📋 **Admin panel** — manage programs, motorcycles, hotels, activities, departure dates, and incoming bookings from your browser
- 🔌 **Embeddable anywhere** — one iframe or one `<script>` block works on any site (WordPress, IONOS, Wix HTML blocks, plain HTML)
- 💰 **Live price breakdown** — the widget computes totals client-side as the visitor selects options
- 🐌 **Refresh-proof embed** — the snippet is built so CMS lazy-loading never resets the visitor's selections on scroll
- 🔐 **JWT-secured admin API** — public widget endpoints are auth-free; everything else needs a token
- 🗄️ **Single-file database** — SQLite, no Postgres/Redis to install
- 🌍 **CORS-ready** — configurable origins for cross-site embedding

## Quick Start

### 1. Run the API

```bash
cd tour-booking-widget
python -m venv venv
venv\Scripts\activate        # Windows: venv\Scripts\activate — macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
python main.py
```

Or on Windows, just double-click / run:

```bat
run.bat
```

The API starts at **http://localhost:8000**.

### 2. Open the admin panel

Visit **http://localhost:8000/admin-panel**

Default credentials (change them in `.env` before deploying!):

- Username: `admin`
- Password: `admin123`

### 3. Add your content

| Section    | What it does                                                          |
|------------|-----------------------------------------------------------------------|
| Programs   | Tour programs with slug (URL id), duration, base price                |
| Motorcycles| Vehicles per program (brand, model, cc, price/day, availability)      |
| Hotels     | Hotels per program (name, stars, location, price/night)               |
| Activities | Activities per program (included in price, or extra cost)             |
| Dates      | Departure dates with spot limits and optional price overrides         |
| Bookings   | View and manage incoming customer booking requests                    |

### 4. Embed the widget on your site

**Option A — iframe snippet:**

```html
<iframe src="https://your-api.example.com/embed/widget?program_slug=my-first-tour"
        width="100%" height="1200" style="border:none;border-radius:16px;display:block;background:#f8fafc;"
        allow="payment"></iframe>
```

> **Important:** do NOT add `loading="lazy"` to the iframe. Lazy iframes unload
> when scrolled out of view and reload when they come back, which wipes the
> visitor's selections.

**Option B — the loadable snippet (see [`EMBED_SNIPPET.html`](EMBED_SNIPPET.html)):**

Each program page gets its own widget by changing the `data-program-slug` attribute:

```html
<div id="tourbooking-embed"></div>
<script data-api-url="https://your-api.example.com" data-program-slug="my-first-tour">
  // paste the script from EMBED_SNIPPET.html
</script>
```

The snippet creates the iframe *after* page load and guards against re-execution, so it is immune to CMS lazy-loading and scroll-triggered reloads.

## API Endpoints

### Public (widget-facing, no auth)

| Method | Endpoint                          | Description                          |
|--------|-----------------------------------|--------------------------------------|
| GET    | `/widget/programs`                | List all active programs             |
| GET    | `/widget/programs/{slug}`         | Full program detail (dates, bikes, hotels, activities) |
| POST   | `/widget/bookings`                | Submit a booking                     |
| GET    | `/embed/widget?program_slug=X`    | Self-contained HTML widget page for iframe |

### Admin (JWT auth required)

| Method | Endpoint                          | Description                    |
|--------|-----------------------------------|--------------------------------|
| POST   | `/admin/login`                    | Get JWT token                  |
| GET/POST | `/admin/programs`              | List / create programs         |
| GET/PUT/DELETE | `/admin/programs/{id}`    | Get / update / delete program  |
| GET/POST | `/admin/motorcycles`           | List / create motorcycles      |
| PUT/DELETE | `/admin/motorcycles/{id}`    | Update / delete motorcycle     |
| GET/POST | `/admin/hotels`                | List / create hotels           |
| PUT/DELETE | `/admin/hotels/{id}`          | Update / delete hotel          |
| GET/POST | `/admin/activities`            | List / create activities       |
| PUT/DELETE | `/admin/activities/{id}`      | Update / delete activity       |
| GET/POST | `/admin/dates`                  | List / create dates            |
| PUT/DELETE | `/admin/dates/{id}`            | Update / delete date           |
| GET    | `/admin/bookings`                 | List bookings                   |
| PUT    | `/admin/bookings/{id}/status`     | Change booking status           |

> The same routers are also mounted under `/api/public/...` and `/api/admin/...` for clients that prefer a namespaced prefix.

## Configuration (`.env`)

Copy `.env.example` to `.env`:

```
SQLITE_PATH=./tour_booking.db      # SQLite file location
API_HOST=0.0.0.0
API_PORT=8000
CORS_ORIGINS=...                   # Comma-separated allowed origins
ADMIN_USERNAME=admin               # CHANGE THIS
ADMIN_PASSWORD=admin123            # CHANGE THIS
JWT_SECRET=your-secret-key         # CHANGE THIS
```

## Demo data (optional)

Seed a demo program (dates, bikes, hotels, activities) into the database:

```bash
python seed_demo.py
```

## Development helpers

- `run.bat` — create venv, install deps, start the API (Windows)
- `watchdog.py` + `run_with_watchdog.bat` — restart the API automatically if it crashes
- `test-widget.html` — local preview page for the embedded widget
- `/docs` — interactive Swagger UI while the API is running

## Project Structure

```
tour-booking-widget/
├── main.py                  # FastAPI app entry, route mounting, health checks
├── admin.html               # Admin panel UI (single-file SPA)
├── EMBED_SNIPPET.html       # Copy-paste embed snippet for your site
├── seed_demo.py             # Idempotent demo data seeder
├── watchdog.py              # Auto-restart supervisor
├── run.bat / run_with_watchdog.bat
├── requirements.txt
├── .env.example
└── app/
    ├── config.py            # Settings (env-driven)
    ├── database.py          # SQLite layer + schema
    ├── auth.py              # Admin auth + JWT
    ├── models.py            # Pydantic models
    └── routes/
        ├── admin.py         # Admin CRUD API
        ├── widget.py        # Public widget API
        └── embed_widget.py  # Embed HTML page
```

## Testing

A 28-test pytest suite covers health checks, admin auth (JWT), program CRUD,
the public widget endpoints, booking price math, spot reservation and the
hotel/stop/activity resources. Every test runs against its own throwaway
SQLite file, so your real database is never touched.

```bash
pip install -r requirements.txt
pip install pytest "httpx==0.27.2"   # httpx <0.28 required by fastapi 0.104
pytest
```

CI (`.github/workflows/ci.yml`) runs the suite on **Ubuntu and Windows ×
Python 3.11/3.12**, then boots the API with uvicorn and probes `/health`,
`/` and `/api/public/widget/programs` as a live smoke test.

## Deployment

1. Deploy the FastAPI app to any host that can run Python (Fly.io, Render, Railway, a VPS, or behind a reverse proxy / tunnel).
2. Set `CORS_ORIGINS` in `.env` to include your site's domain.
3. Change `ADMIN_USERNAME`, `ADMIN_PASSWORD`, and `JWT_SECRET`.
4. Use the iframe or script snippet on your site pointing at the deployed API.

## License

[MIT](LICENSE)
