# Dues45

Dues45 helps small businesses get paid on time. It predicts which invoices may be paid late and shows the buyer what late payment could cost under Indian law.

Team MNNITBugs, Build to Lead Challenge 2026-27.

## Run the app

### Requirements

- Python 3.11 or newer, available on your `PATH`
- An internet connection on the first run so Python dependencies can be installed

You do not need to install a database or Node.js to run the app normally. It uses SQLite and serves the built frontend from the Python app.

### Windows

1. Install Python 3.11 or newer. During installation, enable **Add Python to PATH**.
2. From the project folder, double-click `run.bat`. You can also run it from Command Prompt:

   ```bat
   run.bat
   ```

3. Wait until the terminal reports `Application startup complete`, then open [http://localhost:8000](http://localhost:8000).
4. To stop the app, press **Ctrl+C** in the terminal.

### macOS or Linux

1. Install Python 3.11 or newer.
2. Open a terminal in the project folder and start the app:

   ```sh
   ./run.sh
   ```

   If the script is not executable, run `chmod +x run.sh` once, then run it again.
3. Wait until the terminal reports `Application startup complete`, then open [http://localhost:8000](http://localhost:8000).
4. To stop the app, press **Ctrl+C** in the terminal.

On macOS, if LightGBM reports that `libomp` is missing, install it with `brew install libomp`.

The launch script creates `backend/.venv` and installs the Python dependencies. On a fresh database, Dues45 seeds demo invoices and trains the prediction model automatically; the first startup can take a little while.

## Other ways to run and develop

### Run the tests

After running the app once to install its dependencies:

```powershell
cd backend
.\.venv\Scripts\python -m pytest
```

On macOS or Linux:

```sh
cd backend
.venv/bin/python -m pytest
```

### Develop the frontend

Install Node.js 22 or newer. Keep the Python app running in one terminal, then use another:

```sh
cd frontend
npm install
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). To rebuild the frontend served by the Python app:

```sh
npm run build
```

### Run with Docker and PostgreSQL

With Docker Desktop (or Docker Engine and the Compose plugin) running:

```sh
docker compose up --build
```

Then open [http://localhost:8000](http://localhost:8000). The Compose configuration is for local demonstration; change its example database credentials before using it in a shared or production environment.

## Project layout

```text
backend/app/       Python API, invoice processing, prediction, follow-ups, and legal calculations
backend/tests/     Automated tests
frontend/src/      React application
frontend/dist/     Built frontend served by the Python app and Docker image
sample_data/       Sample invoice CSV for import
run.bat            Windows setup and launch script
run.sh             macOS/Linux setup and launch script
```

## Demo and integrations

Invoice import, prediction, legal calculations, follow-up rules, payment links, PDF generation, and reporting run locally. The initial buyers, invoices, GST filings, and payments are demo data. WhatsApp and email integrations need real account credentials; without them, demo actions are stored locally. New buyers' GST filing history is not connected to a live provider.

Use the **Reset demo** action in the app to restore demo data. Runtime database and model files are stored under `backend/storage`.

This is a hackathon project, not legal or tax advice.
