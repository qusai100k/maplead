# Google Places API (New) Setup Guide

MAPLEAD uses the official **Google Places API (New)** (`places.googleapis.com/v1`) for business discovery.

## 1. Enable the API in Google Cloud
1. Open the [Google Cloud Console](https://console.cloud.google.com/).
2. Create or select a project and ensure billing is enabled.
3. Go to **APIs & Services > Library**.
4. Search for **Places API (New)** and click **Enable**.

## 2. Create & Restrict Your API Key
1. Go to **APIs & Services > Credentials > Create Credentials > API key**.
2. Click **Edit API key** and restrict it:
   - **API restrictions**: Restrict key to **Places API (New)** only.
   - **Quota / Budget alerts**: Set daily request caps and billing alerts in Google Cloud Billing.

## 3. Configure MAPLEAD Securely
Choose either method (never commit your key to Git):

### Option A: `.env` file
Copy `.env.example` to `.env` in the `maplead/` folder:
```env
GOOGLE_PLACES_API_KEY=your_actual_api_key_here
MAPLEAD_MOCK_MODE=false
```

### Option B: In-App Settings
Launch MAPLEAD and open **Settings** in the left sidebar. Paste your API key and click **Save Settings**. It is stored locally in your user data directory (`%LOCALAPPDATA%\MAPLEAD\config.json` on Windows).

## 4. Mock Mode (No API Key Required)
If `GOOGLE_PLACES_API_KEY` is empty (or `MAPLEAD_MOCK_MODE=true`), MAPLEAD automatically runs in **Mock Mode**, displaying a clearly marked badge and using deterministic sample data without making any paid API requests.
