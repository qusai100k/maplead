# MAPLEAD Architecture

## Pluggable Provider Architecture (`app/services/providers/`)
- `base.py`: Defines `BusinessDataProvider` (`search_text`, `get_place_details`, `get_usage_summary`), `ProviderError`, and `ProviderUsage`.
- `osm_overpass_provider.py`: **Primary default provider** using Nominatim (`/search`) to geocode city/area names (or accepting `lat,lon` directly) and Overpass API (`/api/interpreter`) to query `node`, `way`, and `relation` elements with `out center tags`. Includes rate limiting, in-memory TTL caching, request timeouts, and exponential backoff retries.
- `google_places_provider.py`: Optional adapter around `GooglePlacesClient` (Places API New).
- `mock_provider.py`: Offline mock adapter for development and testing.

## Core Modules
- `app/config.py`: Resolves `effective_provider` (`openstreetmap`, `google_places`, or `mock`) from `.env`, environment variables, and local `config.json`.
- `app/models/lead.py`: `LeadRecord`, `SearchQuery`, `BUSINESS_CATEGORIES`, and `OSM_CATEGORY_TAGS`.
- `app/services/scoring_engine.py`: Transparent 0–100 scoring engine with configurable weights.
- `app/services/csv_exporter.py`: UTF-8 (`utf-8-sig`) CSV exporter including `Coordinates` and `Map URL`.
- `app/database/db_manager.py`: SQLite CRM persistence keyed by unique `place_id` (supporting both `osm:node/...` and Google Place IDs).
- `app/ui/`: PySide6 dark desktop interface (`#09090C` primary, `#121218` secondary, `#8B1E2D` accent, `#410B13` secondary accent, `#E6E9EE` text).
