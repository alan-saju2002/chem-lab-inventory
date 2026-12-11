# ChemStock Lab — Chemistry Lab Inventory App

A local web application for managing chemistry lab chemical stock, demand levels, restocking, filtering, and PDF reporting.

## Features
- **Record Chemicals**: Store chemical name, available quantity, unit (`g`, `kg`, `mg`, `mL`, `L`, `mol`, `bottles`, `pcs`), demand level (`High`, `Medium`, `Low`), formula, CAS number, category, storage location, minimum threshold, and notes.
- **Update Stock When New Arrives**: Quick `+ Stock` (restock arrived shipments), `− Use` (dispense/consume), and exact quantity adjustment with full movement history.
- **Filter & Sort**: Filter by chemical name/formula/CAS, remaining quantity range (`min`–`max`), demand level (`High`/`Medium`/`Low`), and availability status (`Available`, `Low Stock`, `Out of Stock`).
- **PDF Report**: Download formatted PDF reports listing available chemicals and their remaining quantities (`All Available`, `Filtered View`, or `All Chemicals`).

## Running the App
1. Run `python app.py` (or double-click `run_app.bat`).
2. Open `http://127.0.0.1:8050` in your browser.
