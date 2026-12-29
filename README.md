# Dues45

**Collections that use the law, not just reminders.**

Dues45 helps Indian micro and small businesses manage delayed invoice payments. It predicts which unpaid invoices are at risk, explains the main risk factors, shows the buyer the potential cost of paying late, and helps the supplier manage a measured collection workflow.

**Team:** MNNITBugs (MNNIT Allahabad)  
**Event:** Build to Lead Challenge 2026-27  
**Track:** Fintech & Digital Payments

## Website Link

link: https://due45.onrender.com

## Demo Video

[![Watch the Dues45 teaser](teaser-poster.jpg)](https://drive.google.com/file/d/1YfVf8q2E64oTVfZecL4p3qTsP2jfgHaH/view?usp=sharing)

## The problem

Small businesses often wait well beyond agreed payment terms to receive money for goods or services already delivered. Delays tie up working capital, increase borrowing needs, and leave owners spending time chasing payments. Generic reminders can be easy for buyers to ignore when paying late has no visible immediate cost.

## Our proposed solution

Dues45 brings invoice intake, payment-risk prediction, buyer-facing legal-cost information, follow-ups, payment links, and cash-flow measurement into one workflow:

1. **Ingest:** Import invoices from CSV and validate invoice details and GSTINs.
2. **Predict:** Estimate the likelihood an unpaid invoice will miss its payment deadline, with human-readable reasons.
3. **Escalate:** Schedule a graduated follow-up plan. Friendly reminders can be sent automatically; statutory messages wait for owner approval.
4. **Collect:** Give buyers a payment page with the balance, UPI link or bank details, and a QR code.
5. **Measure:** Track outstanding and overdue amounts, DSO, payment outcomes, and an explicitly illustrative impact replay.

## Product features

- Invoice import with row-level validation and actionable error messages
- Buyer, invoice, risk, and follow-up dashboards
- Risk explanations based on buyer and invoice history
- MSME payment deadline, statutory-interest, and estimated buyer-cost calculations
- Owner approval and cancellation controls for legal follow-ups
- Buyer payment page, UPI deep link, QR code, and bank-transfer details
- Signed payment-webhook handling and duplicate-event protection
- Recourse PDF for eligible overdue invoices
- Demo reset and time-advance controls for a repeatable walkthrough
- SQLite for a local run; PostgreSQL support through Docker Compose

## Prediction model

The prediction pipeline is implemented in [`backend/app/step2_predict.py`](backend/app/step2_predict.py), with feature engineering in [`backend/app/features.py`](backend/app/features.py).

- **Model:** LightGBM binary classifier, with logistic-regression probability calibration.
- **Prediction:** A probability that an unpaid invoice will miss its legal payment deadline.
- **Inputs:** Historical payment delays and disputes, other overdue invoices, buyer history, recent GST filing delays, invoice size relative to the buyer's usual invoices, agreement/payment terms, and calendar features.
- **Explanations:** LightGBM feature contributions are converted into plain-language reasons for each score.
- **Validation design:** Time-ordered train, calibration, and test periods; the feature pipeline avoids using facts that would not have been known when the invoice was raised. The report compares results to a simple historical late-payment baseline.
- **Collection policy:** Risk influences the timing of follow-ups. Fixed rules determine the message/action, and statutory messages require owner approval.

**Demo-data limitation:** The current demo dataset is generated locally and deterministically. Model metrics displayed by the app are results on synthetic data, not evidence of real-world performance. A real pilot and validation on appropriately authorized business data are needed before relying on the scores operationally.

## What is novel

Dues45 combines three steps that are commonly disconnected:

1. **Prioritize collection** using per-invoice late-payment risk and understandable reasons.
2. **Make late-payment consequences visible** to buyers, including estimated MSME-related interest and tax effects where applicable.
3. **Make payment and follow-up actionable** through graduated reminders, owner-approved legal steps, and a buyer payment page.

The aim is to make timely payment more attractive while keeping escalation explainable and under the supplier's control. The product is designed to support collection decisions, not to replace legal or tax advice.

## How to run the app

### Windows

**Requirements:** Python 3.11 or newer on `PATH`, plus internet access for the first dependency installation.

1. Open Command Prompt or PowerShell in the project folder.
2. Run:

   ```bat
   run.bat
   ```

3. Wait for `Application startup complete`, then open [http://localhost:8000](http://localhost:8000).
4. Stop the app with **Ctrl+C** in the terminal.

The script creates `backend/.venv` and installs the Python dependencies. On first startup, the app creates the demo database and generates demo data. The demo model is bundled so startup and demo resets do not need to retrain it.

### macOS or Linux

**Requirements:** Python 3.11 or newer.

```sh
./run.sh
```

If needed, make the script executable once with `chmod +x run.sh`. Open [http://localhost:8000](http://localhost:8000) after startup and press **Ctrl+C** to stop. On macOS, install `libomp` with `brew install libomp` if LightGBM reports that it is missing.

### Docker with PostgreSQL

With Docker Desktop or Docker Engine and the Compose plugin installed:

```sh
docker compose up --build
```

Open [http://localhost:8000](http://localhost:8000). Stop the containers with `Ctrl+C`; run `docker compose down` to remove the stopped containers. The Compose file uses example local-demo credentials and must be secured before any shared or production use.

### Run the backend tests

After the app has installed its Python dependencies:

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

Install Node.js 22 or newer. Start the backend as above, then in another terminal:

```sh
cd frontend
npm ci
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). To rebuild the static frontend served by the Python app:

```sh
npm run build
```

## Demo data and integrations

- The initial supplier, buyers, invoices, GST filing history, and future demo payments are fictional. Use **Reset demo** in the app to restore the initial state.
- Use **Advance 7 days** to demonstrate scheduled actions and simulated payment outcomes.
- The sample invoice CSV is at [`sample_data/sample_invoices.csv`](sample_data/sample_invoices.csv).
- Invoice import, risk scoring, legal-cost estimates, follow-up rules, payment-page generation, QR generation, recourse PDF creation, and reporting run locally.
- The payment page and signed webhook flow are available for a local demonstration. The **demo payment action simulates a gateway event**; a live payment-gateway integration is not configured.
- WhatsApp and email delivery require real account credentials. Without them, demo actions are stored locally rather than delivered.
- GST filing history is not fetched from a live GST provider. Tally, Vyapar, and other accounting-system integrations are not currently connected.
- The impact replay is a scenario simulation based on stated response assumptions, not measured pilot results.

## Project structure

```text
backend/app/       FastAPI app, prediction, ingestion, follow-ups, payments, and legal calculations
backend/tests/     Backend tests
backend/storage/   Local database and trained model/report files
frontend/src/      React application
frontend/dist/     Built frontend served by the Python app and Docker image
sample_data/       Sample invoice CSV
run.bat            Windows setup and launch script
run.sh             macOS/Linux setup and launch script
```

## Disclaimer

Dues45 is a hackathon project and its demo uses synthetic data. Legal and tax figures are estimates based on configured assumptions and should be reviewed by qualified professionals before real-world use. This project is not legal, tax, or financial advice.
