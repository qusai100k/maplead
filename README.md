MAPLEAD — Local Business Lead Discovery Desktop Application

MAPLEAD is a Windows desktop application built with Python, PySide6, SQLite, and OpenStreetMap (Overpass API + Nominatim) to help web design and development agencies discover local businesses and identify listings without a registered website—without requiring Google Cloud Billing or paid API keys.

Features

OpenStreetMap Primary Provider (Free, No API Key): Uses the official Overpass API and Nominatim geocoding to discover restaurants, cafés, barbershops, salons, hotels, gyms, clinics, retail stores, automotive services, education centers, and more.

Website Gap Classification: Identifies listings without a website / contact:website / url tag and labels them "No website listed in OpenStreetMap" (never claiming the business has no website).

Pluggable Provider Architecture: BusinessDataProvider supports OpenStreetMapProvider (default), GooglePlacesProvider (optional), and MockBusinessProvider (offline testing).

Dashboard & Search Workspace: Search by city, area, or lat,lon coordinates, business category, custom keyword, and radius; view coordinates, clickable OpenStreetMap links, and live API/cache usage.

Transparent Lead Scoring (0–100): Configurable scoring weights across website presence, rating (when available), review count, phone availability, local business indicators, and data completeness.

SQLite CRM & UTF-8 CSV Export: Duplicate-safe lead saving by OSM/Place ID, custom notes, tags, contact statuses (New, Contacted, Interested, Not Interested), and UTF-8 CSV export for selected or filtered leads.

Quick Start (Windows / Development)

1. Create Virtual Environment & Install Dependencies

cd maplead
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt


(In PowerShell, if script execution is restricted, run Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass before .\.venv\Scripts\Activate.ps1.)

2. Run the Desktop App (Works Immediately with OpenStreetMap)

python -m app.main


No API key or billing setup is required. Optionally copy .env.example to .env to customize MAPLEAD_PROVIDER or MAPLEAD_MOCK_MODE.

3. Run Automated Tests

pytest -v


Or using Python's built-in unittest runner:

python -m unittest discover -s tests -v


4. Build Windows Executable (.exe)

build_windows.bat


This installs dependencies, runs the test suite, and packages the app with PyInstaller into dist\MAPLEAD\MAPLEAD.exe.

Data Sources & Attribution

Map & Business Data: © OpenStreetMap contributors, available under the Open Database License (ODbL). Geocoding powered by Nominatim; business queries powered by Overpass API.

Optional Google Places Provider: When enabled by the user with their own API key, subject to the Google Maps Platform Terms of Service.

Copyright & License

Copyright © 2026 Qusai (qusai100k). All rights reserved.

This project is intended for legitimate local business discovery and agency CRM workflows. Users are responsible for complying with applicable data-source terms of service and local outreach/privacy regulations.