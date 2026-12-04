# SMARTS Lab Dashboard

An offline, single-campus **inventory and equipment-loan management system** for the
SMARTS Lab (Strategic Machine Automation and Robotic Technology Solutions Lab).
It replaces paper registers and spreadsheets with a small local web app that tracks
hardware stock, student loan requests, inter-lab transfers, approvals, and printable
request letters.

The app is **fully offline**: SQLite is the only data store. There are no network
calls, no cloud services, and no internet connection required at runtime.

## Purpose

The lab lends sensors, boards, and hardware kits to students and other labs. This
project gives the lab three audiences a single place to work:

- **Students** check live availability, submit a component request from a QR code,
  download a formal letter, and track/re-download it later.
- **Lab in-charge** reviews requests, approves or rejects them (level 1), and sets
  the approved usage scope.
- **Lab assistant** issues stock, checks returns and damage, manages the master
  inventory, and handles inter-lab transfers (level 2).

Every stock movement is transactional, so the app can never oversell an item.

## Features

- **Live stock catalog** with KPI metrics, search, category/availability filters,
  CSV export, and Plotly utilization charts.
- **Two-level approval workflow**: in-charge approval, then assistant issuance.
- **QR-based student requests** with a printable QR poster for the notice board.
- **Formal request letters**: one-page A4 PDF and a print-ready HTML view, with
  approval/rejection markers for both signing stages.
- **Inter-lab transfers**: dispatch items to another lab and check them back in,
  recording any damage.
- **Damage-aware returns**: only undamaged units are credited back to stock.
- **PIN-based role login** using Streamlit secrets (no credentials in source code).
- **Audit history** with safe, exportable columns.
- **Auto-refreshing fragments** for live KPIs without rerunning the whole page.
- **Windows autostart helper** that quietly launches the server at logon.

## Tech stack

| Layer | Technology |
| --- | --- |
| UI | Streamlit 1.62 (`st.navigation`, fragments, `st.html`) |
| Data | SQLite via Python `sqlite3`; pandas for tabular reads |
| Charts | Plotly Express |
| PDF / print | ReportLab + a custom printable HTML view |
| QR codes | `qrcode[pil]` |
| Images | Pillow |
| Config | `.streamlit/config.toml`, `.streamlit/secrets.toml` |
| Language | Python 3.10+ (uses `str | None` union syntax) |
| OS integration | Windows Task Scheduler via `start_server.py` |

See `requirements.txt` for pinned versions.

## Folder structure

```text
SMARTS Dashboard/
├── app.py                     # Entry point: page config, sidebar, navigation
├── auth.py                    # PIN-based login form and session-role checks
├── config.py                  # Paths, constants, secrets-backed staff profiles
├── db.py                      # SQLite schema and all transactional data operations
├── ui.py                      # Shared branding, profile cards, detail rows
├── letter.py                  # A4 PDF + printable HTML request letter
├── qr.py                      # LAN URL detection and QR PNG generation
├── student_form.py            # Shared student component-request form
├── start_server.py            # Windows autostart launcher
├── app_pages/                 # One file per Streamlit page
│   ├── 1_live_stock.py        #   Stock catalog, KPIs, QR, analytics
│   ├── 2_requisition.py       #   Legacy redirect to page 6
│   ├── 3_transfers.py         #   Inter-lab dispatch / check-in
│   ├── 4_incharge.py          #   Level 1 approval portal
│   ├── 5_assistant.py         #   Level 2 issue / returns / master stock
│   ├── 6_student_request.py   #   QR-linked student form
│   ├── 7_track_request.py     #   Student letter lookup
│   ├── 8_letter_print.py      #   Printable letter view
│   └── 9_qr_print.py          #   Printable QR poster
├── tests/
│   ├── run_tests.py           # Dependency-free test runner
│   └── test_smarts.py         # Streamlit AppTest regression checks
├── .streamlit/
│   ├── config.toml            # Server, theme, and CORS settings (committed)
│   └── secrets.toml           # Access PINs and staff identities (gitignored)
├── requirements.txt
├── logo.png                   # SMARTS Lab logo
├── vit_logo.png               # Institute seal used in headers/letters
├── smarts_lab_system.db       # Local database (gitignored, created at runtime)
└── README.md
```

## Setup

### 1. Get the code

```powershell
git clone https://github.com/poovarasanr-wolf/smarts-lab-dashboard.git
cd smarts-lab-dashboard
```

### 2. Create and activate a virtual environment

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

If PowerShell blocks scripts, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`
first.

### 3. Install dependencies

```powershell
.\venv\Scripts\python.exe -m pip install --upgrade pip
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 4. Create `.streamlit/secrets.toml`

This file is gitignored and must be created locally. Add the access PINs and,
optionally, the staff identities shown in the UI:

```toml
[auth]
incharge_pin  = "YOUR_10_DIGIT_PIN"
assistant_pin = "YOUR_10_DIGIT_PIN"

[profile]
incharge_name  = "Lab In-Charge"
incharge_empid = ""
incharge_email = ""
incharge_phone = ""
assistant_name  = "Lab Assistant"
assistant_empid = ""
assistant_email = ""
assistant_phone = ""
```

The `[profile]` section is optional. Without it, the app falls back to generic
role labels. **Never commit real PINs, names, or contact numbers.**

### 5. Review server settings

`.streamlit/config.toml` sets the port to `1111`, binds to `0.0.0.0`, and lists the
allowed local hosts. Add this machine's LAN IP to both `corsAllowedOrigins` and
`allowedHosts` if students will open the QR code from their phones.

## Usage

### Run locally

```powershell
.\venv\Scripts\python.exe -m streamlit run app.py
```

Open <http://localhost:1111>. The stock database is created automatically on first
run; add components through the lab assistant portal.

### Typical workflow

1. Add components and set low-stock thresholds in **Lab assistant admin portal →
   Inventory master control**.
2. Print the QR poster from **Live stock catalog → Print QR poster** and place it
   in the lab.
3. A student scans the QR, selects components, submits the form, and downloads the
   generated PDF letter.
4. The in-charge reviews the letter, chooses the approved usage scope, and approves
   it. On approval, a linked loan request is created.
5. The assistant issues the stock from **Pending Approvals**.
6. On return, the assistant records any damaged units and checks the loan in.
7. Use **Inter-lab movements** to dispatch and receive shared hardware.

### Optional: start automatically on Windows logon

`start_server.py` waits for the network, checks whether port 1111 is already in use,
and otherwise launches `pythonw` with no console window. Register it in Task
Scheduler with a trigger of *At log on* and an action of:

```text
C:\path\to\venv\Scripts\pythonw.exe C:\path\to\SMARTS Dashboard\start_server.py
```

Status messages are appended to `server_autostart.log` (gitignored).

### Run the regression tests

```powershell
.\venv\Scripts\python.exe tests\run_tests.py
```

The tests use Streamlit's `AppTest` and do not need a browser. The login test reads
PINs from `secrets.toml` and skips automatically when no secrets are present.

## Security notes

- Access PINs and staff identities live **only** in `.streamlit/secrets.toml`, which
  is excluded from Git.
- The committed source uses generic role labels as fallbacks; no real names, phone
  numbers, or PINs are stored in the repository.
- SQLite databases, backups, and logs are gitignored because they can contain real
  student records.
- CSV audit exports use a restricted set of safe columns.
- The app is intended for a trusted campus LAN; it is not hardened for public
  internet exposure.
