# STLCC Cognos API Test

A Python toolkit for testing and interacting with the IBM Cognos Analytics REST API at **St. Louis Community College (STLCC)**. Use this to verify API connectivity, authenticate with your API key, browse available reports, and download report output directly.

## Quick Start

### 1. Clone & set up

```bash
git clone https://github.com/<your-username>/stlcc-cognos-api-test.git
cd stlcc-cognos-api-test

python3 -m venv venv
source venv/bin/activate       # macOS / Linux
# venv\Scripts\activate        # Windows

pip install -r requirements.txt
```

### 2. Configure your API key

```bash
cp .env.example .env
```

Edit `.env` and fill in:

| Variable | Description |
|---|---|
| `COGNOS_API_KEY` | Your Cognos API key |
| `COGNOS_BASE_URL` | Base URL for the Cognos REST API (e.g. `https://cognos.stlcc.edu/api/v1`) |
| `COGNOS_NAMESPACE` | *(Optional)* Authentication namespace |
| `COGNOS_TIMEOUT` | *(Optional)* Request timeout in seconds (default: 30) |

> **⚠️ Important:** The `.env` file is gitignored and will never be committed. Keep your API key safe!

### 3. Test the connection

```bash
python test_connection.py
```

This runs three checks:
1. **Server reachability** — can you reach the Cognos host?
2. **API key authentication** — does your key work?
3. **Content listing** — can you browse reports?

### 4. Download reports

```bash
# Interactive mode — browse and select
python download_report.py

# List all available reports
python download_report.py --list

# Download a specific report as CSV
python download_report.py --report-id <STORE_ID> --format CSV
```

Supported formats: `CSV`, `PDF`, `XLSX`, `XML`, `HTML`

Downloads are saved to the `downloads/` directory (gitignored).

## Project Structure

```
stlcc-cognos-api-test/
├── .env.example          # Template — copy to .env and add your key
├── .gitignore            # Keeps secrets and downloads out of git
├── requirements.txt      # Python dependencies
├── cognos_client.py      # Reusable API client class
├── test_connection.py    # Connection test script
├── download_report.py    # Report browser & downloader
└── README.md
```

## Adapting for Your Cognos Instance

IBM Cognos Analytics REST API endpoints can vary by version and configuration. If the default authentication payload doesn't work, you may need to adjust `CognosClient.login()` in [`cognos_client.py`](cognos_client.py). Common variations:

- **Auth endpoint**: `PUT /session` vs `POST /session` vs `POST /login`
- **Payload format**: JSON credentials vs CAMAPILoginRequest XML
- **Content paths**: `/content` vs `/objects` vs `/folders`

Check your institution's Cognos documentation or admin panel for the exact API structure.

## Security Notes

- API keys are loaded from `.env` at runtime — never hardcoded
- `.env` is in `.gitignore` — it will not be committed
- The `downloads/` folder is also gitignored
- API key is masked in terminal output (only first 4 chars shown)

## License

MIT
