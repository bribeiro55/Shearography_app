# Plano Shearo — Scan Station App: Build Brief

## 1. Background

This is part of digitizing the "Plano Shearo" tire testing intake process at
a test center in Lousado. Tires arrive at the test center and go through
three steps before being sent for testing:

1. **Intake** — today, an operator reads a paper sheet ("Folha A5") for the
   tire's *Article* and reads the *Barcode* off the tire itself.
2. **PT/Sample assignment** — the *PT* (Test Plan) and *Sample* number are
   worked out via CORE + a manually-maintained Excel file. A PT holds a
   maximum of 1000 samples (40 per Test Order).
3. **Task creation & labeling** — a task is created in CORE (new PT+Sample
   ID), and a label with PT+Sample+Barcode+TO+TP is generated, today mostly
   by hand from a labeling Excel file.

**What we're replacing steps 1–2 (and part of 3) with:**

- Eliminate the paper intake sheet. An operator scans the tire's barcode
  (a barcode scanner behaves like a keyboard typing into a text field —  no
  special scanning API is needed).
- That barcode is looked up in an existing SQL Server database ("BD MCAT")
  to retrieve the associated *Article*. This is a **read-only** lookup —
  nothing in this app writes to MCAT.
- The Article is then looked up in a **new mapping file/table** (does not
  exist yet — we are creating it) that associates Article → PT. One article
  can map to more than one PT, in which case the operator picks the correct
  one from the matches shown.
- Each PT in that mapping file also carries a running **sample count**. When
  the operator clicks "Add sample," the count for the selected PT increments
  by 1.
- A **label** is then generated automatically: PT + new sample number + a
  newly generated barcode (format: `{PT}-{sample, zero-padded to 4 digits}`,
  e.g. `4471-0048`). TO and TP are deliberately **not** on the label — they
  live in CORE and don't need duplicating here (an earlier idea to also
  auto-populate TO/TP on the label via Denodo was rejected: Denodo's update
  delay from CORE makes it unreliable for this use case).
- The label is sent to an existing printer/print mechanism (today driven
  from an Excel file — the exact print integration is still to be
  determined; see Open Questions).

Deployment target is **Pergola**, an internal Kubernetes-based platform
(see section 6).

## 2. Goal of this build

Build a small internal web app used at a scan station (likely a
tablet/kiosk-style device) that an operator uses to:

1. Type or scan a barcode into a search field.
2. See the matched Article (from BD MCAT) and the PT(s) mapped to it, each
   showing its current sample count.
3. Select a PT if more than one matches.
4. Click "Add sample" to increment that PT's count.
5. Click "Print label" to generate the new barcode and send the label to
   print.

This build should focus on **structure first**: a clean, modular skeleton
with clear responsibilities per module and working end-to-end plumbing.
Business logic correctness (especially the exact print integration and the
final choice of mapping-file backend) will be iterated on afterward — don't
over-invest in either of those two areas yet; stub them cleanly instead.

## 3. Functional requirements

- **F1.** Accept a barcode via a plain text input (typed or scanned).
- **F2.** Look up the Article for that barcode in BD MCAT. Barcodes are
  unique in the source view, so this is a single-row lookup, not a "pick the
  most recent" problem.
- **F3.** Look up all PT(s) mapped to that Article in the mapping store, each
  with its current sample count.
- **F4.** If more than one PT matches, let the operator select one before
  taking any action on it.
- **F5.** "Add sample" action: increments the sample count for the
  operator-selected PT by 1, persisted in the mapping store.
- **F6.** "Print label" action: builds a label (PT + sample number + new
  barcode) and sends it to the print mechanism.
- **F7.** Handle the "barcode not found in MCAT" case clearly (distinct from
  "found but no PT mapped yet").
- **F8.** Handle the "Article found but no PT mapped yet" case — this will
  happen for genuinely new articles that haven't been added to the mapping
  file; new PTs are still entered into that file **manually** by a person,
  this app does not create new PT mappings itself.

## 4. Non-functional requirements / constraints

- **NF1. MCAT access is strictly read-only.** No write path to MCAT should
  exist anywhere in the codebase.
- **NF2. Fail fast on missing config.** If required environment variables
  (MCAT server, credentials, etc.) are missing at startup, the app should
  refuse to start with a clear error rather than failing on the first
  request.
- **NF3. Mapping store must sit behind an interface**, not be hardwired to
  whatever storage we start with. We are starting with a simple file-based
  store (CSV, on shared storage), but this is very likely to need to move to
  something more concurrency-safe (see Open Questions) — swapping the
  backend should not require changes outside the data-access layer.
- **NF4. Print integration must be isolated behind a single function/module**
  so the real print mechanism can be dropped in later without touching
  anything else.
- **NF5. Keep the UI simple, functional, and fast to use at a physical scan
  station** — this is a utility tool used many times a day, not a showcase.
  White/soft-grey background, orange (`#FFA500` and tonal variations) as the
  accent color for primary actions.

## 5. Data sources

### BD MCAT (SQL Server, read-only)
- Server: `LOTM75849C02DB02.xxxxx.xxxxx.com\LO_MCAT_HIST` (placeholder —
  real value to be confirmed/configured, not hardcoded)
- Database: `historianandreports`
- View: `mcat_TireObject_View13`
- Relevant columns: `barcode`, `PlannedArticle10` (there are other columns
  in the view — `creation_time`, `last_modified_time`, `route_step_name`,
  `dscomment`, `TireCreationShiftID` — not needed for this app's logic)
- Barcode is confirmed unique in this view (confirmed with the process
  owner) — no need to disambiguate multiple rows per barcode.
- **Authentication:** Windows Authentication, using a username + password
  (not an interactive login) — see Open Questions for the exact mechanism,
  since this affects the ODBC driver choice.

### Article → PT mapping store (new — being created for this project)
Minimum columns:
- `Article10` (text — do not treat as numeric, tire article codes may have
  meaningful leading zeros)
- `PT` (text)
- `SampleCount` (integer, starts at 0, capped conceptually at 1000 per PT /
  40 per Test Order — the app should be aware of the 1000 ceiling; the
  40-per-TO rule is a CORE-side concern, not something this app enforces)

Starting point: a CSV file on shared storage, populated manually by staff as
new PT mappings are created. This is explicitly a starting point, not a
final decision — see Open Questions.

## 6. Deployment: Pergola + Docker

Pergola is an internal Kubernetes-based deployment platform. Below is a
working example from another (unrelated) app on the same platform, included
so the structure/conventions can be matched:

**Example Dockerfile (another app, no DB driver needed):**
```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p /app/logs

EXPOSE 8050

CMD ["python", "app.py"]
```

**Example pergola.yaml (same app):**
```yaml
version: v1

components:
  - name: monitoring-app
    docker:
      file: Dockerfile
    ports:
      - 8050
    ingresses:
      - host: monitoring-ec-lousado
        port: 8050
    resources:
      cpu: 500m
      memory: 1Gi
    env:
      - name: GTT_SERVER_USER
        config-ref: GTT_SERVER_USER
      - name: GTT_SERVER_PASS
        config-ref: GTT_SERVER_PASS
```

**What's different for this app:** this app uses `pyodbc` to talk to SQL
Server directly, which needs an OS-level ODBC driver — `python:3.11-slim`
does not include one. The Dockerfile therefore needs an extra step to
install Microsoft's SQL Server ODBC driver (`msodbcsql17` or newer) and its
dependencies (`unixodbc`, plus `curl`/`gnupg` to add Microsoft's package
repo), **unless** an internal base image with the driver already baked in
exists — check for one before adding this complexity (see Open Questions).

For `pergola.yaml`: follow the same shape as the example above.
- `name`: something like `shearo-scan-station`
- `ports` / matching `ingresses.port`: `8050`
- `ingresses.host`: something like `shearo-scan-lousado`
- `env`: MCAT server/database/view name as plain config, MCAT username and
  password as secrets via `config-ref` (same pattern as
  `GTT_SERVER_USER`/`GTT_SERVER_PASS` above). Confirm the exact key used for
  non-secret plain values in Pergola's schema — the only confirmed example
  we have shows secrets (`config-ref`), not plain values.

## 7. Proposed code structure

Structure only — implement with clear stubs/interfaces where noted, don't
over-build business logic yet:

```
app/
  config.py            # single place that reads all environment variables;
                         # validates required ones are present at startup
  models.py             # small data shapes: PT record (article, pt, sample
                         # count), Label (pt, sample, barcode)

  db/
    mcat_client.py       # read-only access to BD MCAT. One function:
                           # given a barcode, return the matched Article
                           # (or None). This is the ONLY file that builds a
                           # SQL connection string or writes SQL.
    mapping_repo.py        # Article -> PT -> sample count store, behind an
                             # abstract interface (get PTs for an article,
                             # increment a PT's sample count). One concrete
                             # implementation (CSV-backed) for now.

  services/
    scan_service.py         # orchestrates: barcode -> mcat_client -> article
                              # -> mapping_repo -> PT list. Also exposes the
                              # "add sample" action. This is where the step
                              # 1 -> step 2 flow lives, not in route handlers.
    label_service.py          # builds the new barcode/label from a PT +
                                # sample number, and hands it to a print
                                # function. The print function is a clearly
                                # marked stub/placeholder to be replaced with
                                # the real print integration later.

  web/
    routes.py                  # HTTP endpoints: scan by barcode, add
                                 # sample, print label. Thin — just calls
                                 # into services/, no business logic here.
    static/                       # the frontend (single page): barcode
                                    # search input, matched article, PT list
                                    # with sample counts, add-sample and
                                    # print-label actions per PT.

run.py                             # app entrypoint
data/                                # local/dev seed data for the mapping
                                       # store (not used in production)
requirements.txt
Dockerfile
pergola.yaml
.env.example                          # documents required environment
                                        # variables for local development
README.md                              # requirements + structure +
                                         # open questions, kept in sync with
                                         # this brief
```

Design intent behind this structure:
- **Layered, one direction of dependency:** `web` → `services` → `db`. No
  layer reaches "sideways" or "up."
- **Swap-ability where we're least certain:** `mapping_repo.py` and
  `label_service.py`'s print function are the two things most likely to
  change (storage backend, real print mechanism) — both are isolated so
  that change doesn't ripple outward.
- **One file owns SQL:** `mcat_client.py` is the only place that should ever
  contain a connection string or a SQL query.

## 8. Open questions to resolve during/around this build

1. **MCAT authentication mechanism.** Is this genuinely Kerberos-based
   Windows Authentication, or NTLM with an explicit username/password? This
   determines whether Microsoft's standard Linux ODBC driver
   (`msodbcsql17`, which supports SQL auth and Kerberos) is sufficient, or
   whether FreeTDS (which supports NTLM) is needed instead. Confirm with
   whoever manages the on-premises data gateway / the existing Power BI
   connection to this same server.
2. **Is there an internal base Docker image with the SQL Server ODBC driver
   already installed?** If so, use it instead of installing the driver
   manually in this Dockerfile — this would bring the Dockerfile back down
   to roughly the same simplicity as the reference example.
3. **Mapping store concurrency.** A CSV file is fine for a single scan
   station. If multiple stations will run concurrently and could increment
   the same PT's sample count at close to the same time, the store needs to
   move to something with real transactional guarantees (e.g. a proper
   database table) — file locking alone only prevents corruption, not race
   conditions on the count itself.
4. **Real print integration.** What does the existing Excel-driven label
   printing actually call — a Windows print driver, a specific printer
   share, a watched folder/file? This needs to be known before
   `label_service`'s print stub can be replaced with something real.
5. **Seeding the mapping file.** Is there an existing (even informal) list
   of Article–PT pairs to seed the mapping store with, or does it start
   empty and get populated manually as PTs come up?

## 9. Explicitly out of scope for this build

- Any change to CORE or how tasks are created there.
- Bringing TO/TP onto the label (deliberately rejected due to Denodo update
  latency).
- Physical scanner configuration/hardware setup — the app should just treat
  scanned input as plain text typed into a field.
