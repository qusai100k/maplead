# MAPLEAD — Local Business Lead Discovery Desktop MVP

MAPLEAD is a Windows desktop application built with Python, PySide6, SQLite, and **OpenStreetMap (Overpass API + Nominatim)** to help web design and development agencies discover real local businesses without requiring Google Cloud Billing or paid API keys.

## Features
- **OpenStreetMap Primary Provider (Free, No API Key)**: Uses the official Overpass API and Nominatim geocoding to discover restaurants, cafés, barbershops, salons, hotels, gyms, clinics, retail stores, automotive services, education centers, and more.
- **Website Gap Classification**: Identifies listings without a `website` / `contact:website` / `url` tag and labels them **"No website listed in OpenStreetMap"** (never claiming the business has no website).
- **Pluggable Provider Architecture**: `BusinessDataProvider` supports `OpenStreetMapProvider` (default), `GooglePlacesProvider` (optional), and `MockBusinessProvider` (offline testing).
- **Dashboard & Search Workspace**: Search by city, area, or `lat,lon` coordinates, category, custom keyword, and radius; view coordinates, clickable OpenStreetMap links, and API/cache usage.
- **SQLite CRM & Export**: Duplicate-safe lead saving by OSM/Place ID, custom notes, tags, contact statuses (`New`, `Contacted`, `Interested`, `Not Interested`), configurable 0–100 lead scoring, and UTF-8 CSV export.

## Quick Start (Windows / Development)

### 1. Create Virtual Environment & Install Dependencies
```bat
cd maplead
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Run the Desktop App (Works Immediately with OpenStreetMap)
```bat
python -m app.main
```
No API key or billing setup is required. Optionally copy `.env.example` to `.env` to customize `MAPLEAD_PROVIDER` or `MAPLEAD_MOCK_MODE`.

### 3. Run Automated Tests
```bat
pytest -v
```
Or using Python's built-in unittest runner:
```bat
python -m unittest discover -s tests -v
```

### 4. Build Windows Executable (`.exe`)
```bat
build_windows.bat
```
This installs dependencies, runs `pytest`, and packages the app with PyInstaller into `dist\MAPLEAD\MAPLEAD.exe`.
