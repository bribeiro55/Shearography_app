# Plano Shearo — Scan Station

Internal web app used at a tire-intake scan station: scan a barcode, look up
its Article in BD MCAT (read-only), find the mapped PT(s) and current sample
count, add a sample, and print a label. See `plano_shearo_claude_code_brief.md`
for the full background and requirements this build is based on.

## Structure

```
app/
  config.py            # reads & validates env vars at startup (fail fast)
  models.py             # PTRecord, Label

  db/
    mcat_client.py       # read-only BD MCAT lookup (barcode -> Article).
                           # only file that builds a SQL connection string.
    mapping_repo.py        # Article -> PT -> sample count store, behind
                             # MappingRepository interface. CSVMappingRepository
                             # is the only implementation for now.

  services/
    scan_service.py         # barcode -> article -> PT list, add-sample logic
    label_service.py          # builds a Label; print_label() is a stub

  web/
    routes.py                  # Flask app + HTTP endpoints (thin)
    static/                       # frontend: index.html, style.css, app.js

run.py                             # entrypoint
data/mapping.csv                     # local/dev seed data (not for prod)
requirements.txt
Dockerfile
pergola.yaml
.env.example
```

Dependency direction is one-way: `web` -> `services` -> `db`.

## Running locally

```
pip install -r requirements.txt
cp .env.example .env   # fill in MCAT_USERNAME / MCAT_PASSWORD at minimum
# export the vars in .env into your shell, or use a tool like python-dotenv/direnv
python run.py
```

Then open http://localhost:8050. Try barcodes that don't exist in
`data/mapping.csv`'s articles to see the "not found" / "no mapping" states,
or wire up real MCAT credentials to test the full flow.

Note: `mcat_client.py` requires the Microsoft ODBC Driver 17 for SQL Server
to be installed on your machine to run locally outside Docker (`pyodbc`
depends on it) — the Dockerfile installs it automatically.

## API

- `GET /api/scan/<barcode>` → `{status: "found"|"article_not_found"|"no_mapping", ...}`
- `POST /api/samples` `{article, pt}` → increments and returns the updated PT record
- `POST /api/labels` `{article, pt}` → builds a label for the PT's current
  sample count and attempts to print it (currently a stub — returns HTTP 501
  with the generated label anyway, so the UI can still show it)

## What's intentionally stubbed

- **`label_service.print_label`** — raises `NotImplementedError`. Real print
  integration depends on Open Question #4 below.
- **`mapping_repo.CSVMappingRepository`** — works for a single scan station;
  not safe for concurrent writers across multiple stations/processes (only
  has an in-process lock). See Open Question #3.
- **`mcat_client`'s ODBC driver choice** (`msodbcsql17`) — may need to change
  to FreeTDS depending on Open Question #1.

## Open questions (from the brief, still unresolved)

1. Is BD MCAT auth genuinely Kerberos, or NTLM with username/password? Determines
   ODBC driver choice.
2. Is there an internal base Docker image with the SQL Server ODBC driver
   pre-installed, to avoid installing it in this Dockerfile?
3. Will multiple scan stations run concurrently against the same mapping
   store? If so, CSV needs to be replaced with something transactional.
4. What does the existing Excel-driven label printing actually call (print
   driver, printer share, watched folder)?
5. Is there an existing Article↔PT list to seed the mapping store with, or
   does it start empty?

## Out of scope

- Any change to CORE or task creation there.
- Bringing TO/TP onto the label.
- Physical scanner configuration — scanned input is treated as plain
  keyboard text.
