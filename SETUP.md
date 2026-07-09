# Setup & Configuration Guide

Practical guide for two things: (1) running this app on a different machine,
and (2) changing where it looks for SQL Server / the mapping file. For the
overall project structure and business context, see [README.md](README.md)
and [plano_shearo_claude_code_brief.md](plano_shearo_claude_code_brief.md).

## 1. Running on another computer

### Prerequisites on the target machine

- Python 3.11+ installed and on PATH.
- The code itself (copy the whole `Shearo` folder, or `git clone` if it's
  pushed to a repo — there's no git repo here yet, so for now just copy the
  folder, e.g. via a USB drive, network share, or zip).
- If running **outside Docker** (i.e. directly with `python run.py`, not via
  the Dockerfile): the machine also needs the **Microsoft ODBC Driver 17 for
  SQL Server** installed at the OS level, because `pyodbc` uses it to talk to
  BD MCAT.
  - Windows: install "ODBC Driver 17 for SQL Server" from Microsoft
    (search "Microsoft ODBC Driver 17 for SQL Server download").
  - If you instead run via Docker (see step 6 below), this is handled
    automatically inside the container and you don't need to install
    anything on the host.

### Commands (PowerShell, Windows)

From inside the copied project folder:

```powershell
# 1. Create an isolated Python environment
python -m venv .venv

# 2. Install dependencies into it
.\.venv\Scripts\pip.exe install -r requirements.txt

# 3. Create your local config file from the template
copy .env.example .env

# 4. Edit .env with real values (see section 2 below), then load it into
#    the shell. PowerShell has no built-in ".env loader", so either:
#    a) set the variables manually for this session, e.g.:
$env:MCAT_SERVER = "your-server-value"
$env:MCAT_DATABASE = "historianandreports"
$env:MCAT_VIEW = "mcat_TireObject_View13"
$env:MCAT_USERNAME = "your-username"
$env:MCAT_PASSWORD = "your-password"
$env:MAPPING_CSV_PATH = ".\data\mapping.csv"
#    b) or install python-dotenv and load .env automatically (not wired up
#       yet - ask if you want this added to run.py).

# 5. Run it
.\.venv\Scripts\python.exe run.py
```

Then open http://localhost:8050 (or whatever `APP_PORT` you set) in a
browser on that machine.

### Commands (macOS/Linux, if ever needed)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# edit .env, then:
export $(grep -v '^#' .env | xargs)   # simple way to load .env into the shell
python run.py
```

Linux/macOS also need an ODBC driver installed at the OS level if running
outside Docker — see the `Dockerfile` for the exact `apt-get` steps that
install it on Debian-based systems.

## 2. Changing SQL Server (BD MCAT) connection info

Nothing about the SQL Server connection is hardcoded in the code — it's all
read from environment variables in one place: [app/config.py](app/config.py).
The only file that actually uses these values to build a connection is
[app/db/mcat_client.py](app/db/mcat_client.py).

| Variable | What it controls | Example |
|---|---|---|
| `MCAT_SERVER` | SQL Server host\instance | `LOTM75849C02DB02.xxxxx.xxxxx.com\LO_MCAT_HIST` |
| `MCAT_DATABASE` | Database name | `historianandreports` |
| `MCAT_VIEW` | View queried for barcode → article | `mcat_TireObject_View13` |
| `MCAT_USERNAME` | SQL auth username | — |
| `MCAT_PASSWORD` | SQL auth password | — |

**To change any of these:**

- **Local dev**: edit your `.env` file (or the `$env:...` lines you set in
  PowerShell) and restart `run.py`. Nothing in the code needs to change.
- **Docker/Pergola deployment**: edit the `env:` section of
  [pergola.yaml](pergola.yaml) — plain values (`MCAT_SERVER`, `MCAT_DATABASE`,
  `MCAT_VIEW`) are set directly with `value:`; secrets (`MCAT_USERNAME`,
  `MCAT_PASSWORD`) are set via `config-ref:` and their actual values live in
  Pergola's secret store, not in this file.

If the ODBC driver itself ever needs to change (e.g. switching from
`msodbcsql17` to FreeTDS — see Open Question #1 in the brief), that's the one
thing that *is* a code change: `_ODBC_DRIVER` at the top of
[app/db/mcat_client.py](app/db/mcat_client.py).

## 3. Changing the mapping file (Article ↔ PT) path

Controlled by a single variable, also read in `app/config.py`:

| Variable | What it controls | Example |
|---|---|---|
| `MAPPING_CSV_PATH` | Path to the Article→PT→SampleCount CSV | `./data/mapping.csv` |

- **Local dev**: change it in `.env` / `$env:MAPPING_CSV_PATH`. If the file
  doesn't exist yet at that path, the app creates an empty one (with just
  the header row) automatically on startup.
- **Docker/Pergola**: change the `MAPPING_CSV_PATH` value in `pergola.yaml`.
  If this needs to point at shared storage (so multiple scan stations see
  the same file), that path needs to be mounted into the container — that's
  not wired up yet in `pergola.yaml` (no volume/mount defined), so flag this
  before a multi-station deployment (see Open Question #3 in the brief).

## 4. Other environment variables (less likely to need changing)

| Variable | Default | What it controls |
|---|---|---|
| `APP_HOST` | `0.0.0.0` | Interface the server binds to |
| `APP_PORT` | `8050` | Port the server listens on |
| `APP_DEBUG` | `false` | Flask debug mode (auto-reload, verbose errors) — keep `false` in production |
| `MAX_SAMPLES_PER_PT` | `1000` | Cap enforced before "Add sample" is allowed |

## 5. Quick sanity check after moving to a new machine

The app **refuses to start** if any required variable is missing (this is
intentional — NF2 in the brief), so if you see something like:

```
Configuration error: Missing required environment variable: MCAT_SERVER
```

it means the `.env` / `$env:` values weren't loaded into the shell before
running `run.py` — go back to step 4 above.
