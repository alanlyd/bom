BOM Management System Operation Guide

The specific libraries can be found in requirements.txt.

【Environment Requirements】

1.  Install Python 3.10+
2.  Install MySQL 8.0 or above
3.  Recommended: Use Windows to run the system



Step 1: Import the Database

1.  Open the command line and log in to MySQL:
    `mysql -u root -p`
2.  Create the database:
    `CREATE DATABASE bom2;`
3.  Import the provided `bom2.sql` file:
    `mysql -u root -p bom2 < bom2.sql`


Step 2: Start the Backend API

1.  Navigate to the `bom2-api` folder
2.  Install dependencies:
    `pip install -r requirements.txt`
3.  Run the project:
    `python app.py`
4.  When you see the display:
    `Running on http://127.0.0.1:5000`
    This indicates that the backend is running successfully.


Step 3: Start the Frontend

Method A (Recommended) — Use VSCode Live Server Directly

Open the `5003-frontend` folder → Right-click `login.html` → Open with Live Server

Method B — Manually Open HTML

You can also directly double-click `login.html`



System Login Credentials

Account: 1
Password:123456


---
BOM Management System Code Structure Summary

This system employs a Four-Layer Architecture to manage component information, ensuring clear logic and easy maintenance .

1.  UI Layer – Browser Frontend
    - Technology: HTML, JavaScript (Fetch API, SheetJS).
    - Core Function: Responsible for user interaction**, displaying data, and sending requests to the backend API.

2.  Application Layer – Flask API
    - Technology: Python (Flask).
    - Core Function:** The core **business logic layer; handles routing, login validation, and provides REST APIs for projects and materials.

3.  Data Access Layer (DAL)
    - Technology: Python (`database.py`).
    - Core Function: Isolates SQL operations, executing database commands (SELECT, INSERT, UPDATE, DELETE).

4.  Database Layer – MySQL
    - Technology: MySQL (`bom2` DB).
    - Core Function: Provides persistent data storage**; contains three core tables: `users` (login credentials), `projects`, and `project_materials` (BOM items).

