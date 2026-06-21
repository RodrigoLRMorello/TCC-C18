# Repository Screening Dashboard

Static dashboard for inspecting the repository-screening datasets.

Serve the repository root over HTTP and open `dashboard/index.html`. The dashboard first reads the current CSV files under `data/` and falls back to `data/dashboard-data.js` when direct CSV loading is unavailable.

Regenerate the fallback snapshot with:

```powershell
python tools/repository-screening/commands/generate-dashboard-data.py
```

