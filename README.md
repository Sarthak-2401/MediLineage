# MediLineage

MediLineage manages patient records, runs the original Keras diabetes classifier, and supports evidence-based review of recorded genetic variants. Doctors can store patient profiles, dated measurements, lab-reported variants, and family history. Patients sign in to view their own records.

## Run locally on Windows

Use Python 3.11–3.13 and Node.js 22.12 or later. Run these commands from the repository root in PowerShell.

```powershell
py -3 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r .\backend2\backend\requirements.txt

Set-Location .\backend2\backend
$python = '..\..\.venv\Scripts\python.exe'
$env:MEDILINEAGE_SECRET_KEY = (& $python -c "import secrets; print(secrets.token_hex(32))")

& $python app.py
```

The backend creates missing database tables and starts on port 5000. Keep the terminal open. Reuse the environment's secret across restarts to preserve existing sign-ins.

In a second PowerShell window, start from the repository root.

```powershell
Set-Location .\frontend
npm.cmd ci
npm.cmd run dev
```

Open the localhost URL shown by Vite and select **Doctor → Register as a doctor** to create your login. Use a password of at least 12 characters. For later sessions, start Flask and Vite again and sign in with the account you created. The Vite development and preview servers forward `/api` to Flask. Set `MEDILINEAGE_API_TARGET` before starting Vite to use a different backend port.

If you already set up MediLineage, reinstall the backend requirements for the diabetes model. Restarting with `app.py` creates the prediction history and patient sharing tables in your existing database. If you use `flask run`, run `flask --app app init-db` from the backend folder first.

## Try the main workflow

1. Add a fictional patient. Open the record to edit the profile or add dated measurements and family history.
2. Save glucose, diastolic blood pressure, skin thickness, insulin, and BMI in one measurement set. Select **Use for diabetes prediction**, check the patient's age at the measurement date, and run the prediction. The app loads the checked-in `diabetes_model.keras` and `scaler.save`. The result shows the model's conclusion and percentage score, and you can expand it to see the exact saved inputs.
3. On **Variants**, enter the ClinVar Variation ID from the lab report. Compare the exact variant displayed with the report, enter the recorded zygosity, and confirm. The app sends the public Variation ID to NCBI for lookup. Lookup and refresh require internet access.
4. Open **Genetic review** and run a review. The summary says whether there is a DNA change to discuss, whether more information is needed, or whether the changes checked look harmless. Open **View source details** to see the saved ClinVar evidence for each DNA change.
5. In the patient's **Profile** tab, select **Set up patient login**. Enter the patient's username, email, and chosen password. The patient can select **Patient** on the sign-in page and use those credentials to access their own record. Existing patients can sign in with their current username and password.
6. To consult another doctor, select **Create patient review ID** on the patient's **Profile** tab. Share that ID directly with the doctor. They can open **Patients → Review by patient ID**, paste the full ID starting with `ML-`, and view the record in read-only mode.
7. Use **Stop sharing** in the patient's profile to block future lookups with that ID. Archiving also revokes the ID. Turn on **Include archived records** under **Patients** to restore a record later.

The diabetes classifier uses age and recorded measurements. It runs locally with TensorFlow 2.20 and applies the same threshold as the original app, with scores above 50% assigned to the positive class. The **Genetic review** tab uses variant-level and condition-specific evidence from ClinVar. **Refresh evidence** retrieves the current ClinVar record. Each saved review keeps its original evidence and method version. Clinical diagnosis requires evaluation. [ClinVar review status](https://www.ncbi.nlm.nih.gov/clinvar/docs/review_status/)

## Data and deployment

- The active app defaults to `backend2/backend/instance/medilineage.local.db`. Set `MEDILINEAGE_DATABASE_URL` to use another database URI. Relative SQLite filenames resolve inside the Flask instance directory.
- To bring forward existing modular SQLite records, back up the database and use a copy. Run `init-db` against the copy, then use `flask --app app grant-patient DOCTOR_USERNAME PATIENT_ID` to assign existing records to doctors.
- The root-level MySQL apps and training script are standalone prototypes. Historical MySQL records require a separate import. The legacy apps read `MEDILINEAGE_LEGACY_MYSQL_USER` and `MEDILINEAGE_LEGACY_MYSQL_PASSWORD` from the environment.
- For hosting, serve the built frontend and proxy `/api` on the same HTTPS origin. Configure a persistent `MEDILINEAGE_SECRET_KEY` and `MEDILINEAGE_SECURE_COOKIE=1`. Use synthetic records in demos.

## Checks

```powershell
# From backend2/backend, using the virtual environment
& ..\..\.venv\Scripts\python.exe -m unittest discover -s tests

# From frontend
npm.cmd run lint
npm.cmd run build
```

The backend tests use isolated SQLite databases and ClinVar fixtures. They cover persistence, older SQLite schemas, permissions, validation, review history, and prediction with the original model artifacts.
