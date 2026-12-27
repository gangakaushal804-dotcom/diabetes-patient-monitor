# Diabetes Patient Monitor

A Windows desktop app for recording and reviewing patient glucose readings.

## Download

Download `DiabetesPatientMonitor.exe` from the latest GitHub Release and run it on Windows 10 or 11. The app stores its local SQLite database at `%LOCALAPPDATA%\DiabetesPatientMonitor\diabetes_patients.db`.

## Build on Windows

Requires Python 3.11+ and pip:

```powershell
py -m pip install -r requirements.txt
py -m PyInstaller --clean --onefile --windowed --name DiabetesPatientMonitor --collect-all reportlab diabetes_patient_monitor.py
```

The executable will be in `dist\DiabetesPatientMonitor.exe`.

## Publish a release

Create and push a version tag (for example `v1.0.0`). GitHub Actions builds the Windows executable and attaches it to a GitHub Release for download.

## Data and intended use

Patient records stay on the local computer and are not uploaded by this application. The database is not encrypted. Protect the computer and back up the database securely. This is a record-keeping and educational screening tool, not a diagnostic system; clinicians must interpret results and make treatment decisions.
