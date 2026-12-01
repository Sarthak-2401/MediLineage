# MediLineage

MediLineage manages patient records and supports evidence-based review of recorded genetic variants. Doctors can store patient profiles, dated measurements, lab-reported variants, and family history. Patients activate an invited account to view their own records. Saved reviews retain the evidence and variant details used at the time.

## Run locally on Windows

Use Python 3.11 or later and Node.js 22.12 or later. Run these commands from the repository root in PowerShell.

```powershell
py -3 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r .\backend2\backend\requirements.txt

Set-Location .\backend2\backend
$python = '..\..\.venv\Scripts\python.exe'
$env:MEDILINEAGE_SECRET_KEY = (& $python -c "import secrets; print(secrets.token_hex(32))")

& $python -m flask --app app init-db
& $python -m flask --app app create-doctor doctor doctor@example.test
& $python -m flask --app app run --host 127.0.0.1 --port 5000
```

Choose a password of at least 12 characters when prompted. Keep the backend terminal open. Reuse the environment's secret across restarts to preserve existing sign-ins.

In a second PowerShell window, start from the repository root.

```powershell
Set-Location .\frontend
npm.cmd ci
npm.cmd run dev
```

Open the localhost URL shown by Vite and sign in as `doctor` with the password you chose. Create the account and install dependencies once. For later sessions, start Flask and Vite again. The Vite development and preview servers forward `/api` to Flask. Set `MEDILINEAGE_API_TARGET` before starting Vite to use a different backend port.

## Try the main workflow

1. Add a fictional patient. Open the record to edit the profile or add dated measurements and family history.
2. On **Variants**, enter the ClinVar Variation ID from the lab report. Compare the exact variant displayed with the report, enter the recorded zygosity, and confirm. The app sends the public Variation ID to NCBI for lookup. Lookup and refresh require internet access.
3. Open **Genetic review** and run a review. The app distinguishes reviewed pathogenic or likely pathogenic classifications, benign or likely benign classifications, and findings that need review. Two or more ClinVar review stars are required for the first two groups.
4. Generate a one-time invitation from the **Profile** tab. Open the site in a private window, choose **Activate account**, and create the patient account using the invitation.
5. Archive a record from its profile. Turn on **Include archived records** under **Patients** to restore it later.

A saved review records the variant-level and condition-specific evidence from ClinVar. Estimating a person's disease probability or making a diagnosis requires clinical evaluation. **Refresh evidence** retrieves the current ClinVar record. Each saved review keeps its original evidence and method version. [ClinVar review status](https://www.ncbi.nlm.nih.gov/clinvar/docs/review_status/)

## Data and deployment

- The active app defaults to `backend2/backend/instance/medilineage.local.db`. Set `MEDILINEAGE_DATABASE_URL` to use another database URI. Relative SQLite filenames resolve inside the Flask instance directory.
- To bring forward existing modular SQLite records, back up the database and use a copy. Run `init-db` against the copy, then use `flask --app app grant-patient DOCTOR_USERNAME PATIENT_ID` to assign existing records to doctors.
- The root-level MySQL and Keras scripts are historical prototypes. Historical MySQL records require a separate import. The legacy scripts read `MEDILINEAGE_LEGACY_MYSQL_USER` and `MEDILINEAGE_LEGACY_MYSQL_PASSWORD` from the environment.
- For hosting, serve the built frontend and proxy `/api` on the same HTTPS origin. Configure a persistent `MEDILINEAGE_SECRET_KEY` and `MEDILINEAGE_SECURE_COOKIE=1`. Use synthetic records in demos.

## Checks

```powershell
# From backend2/backend, using the virtual environment
& ..\..\.venv\Scripts\python.exe -m unittest discover -s tests

# From frontend
npm.cmd run lint
npm.cmd run build
```

The backend tests use isolated SQLite databases and ClinVar fixtures. They cover persistence, older SQLite schemas, permissions, sign-out, validation, review history, and unavailable or uncertain evidence.
