# LittleCare

A simple and secure pediatric healthcare management platform connecting parents, pediatricians, and administrators to streamline child healthcare, track growth and immunizations, and schedule medical consultations.

---

## 1. Project Overview

**LittleCare** a Child-focused, web-based pediatric healthcare platform designed to make pediatric care more accessible, organized, and convenient for parents and guardians.
The system provides a centralized platform where users can explore pediatric healthcare services, schedule appointments, manage their children’s health records, and access essential healthcare information.

---

## 2. Main Features

### For Parents
- **Child Profiles & Health Records:** Register children, track growth metrics (weight, height, head circumference), and view vaccination history.
- **Appointment Booking:** Search verified doctors by specialty, check availability, and book or reschedule consultations.
- **Consultation Notes:** View official diagnoses, doctor notes, and prescriptions after appointments.
- **AI Health Assistant:** Consult an integrated pediatric AI assistant for preliminary symptom inquiries and triage guidance.

### For Doctors
- **Appointment Management:** Review, accept, reschedule, or cancel patient booking requests.
- **Clinical Records:** Access medical histories and checkup records for assigned patients.
- **Consultation Documentation:** Record clinical diagnoses, write prescriptions, and maintain private clinical notes.
- **Schedule Management:** Set working hours and consultation availability.

### For Admins
- **Doctor Verification:** Review doctor credentials and PRC medical licenses to approve or reject registrations.
- **User Management:** Search and manage user accounts (including account status and suspensions).
- **Audit & Analytics:** Monitor system activity, audit logs, and platform-wide consultation metrics.
- **Data Privacy Protection:** Enforce strict privacy isolation (admins cannot view sensitive child medical records).

---

## 3. Technology Stack

- **Frontend:** HTML5, CSS3, Vanilla JavaScript (Fetch API, modular ES scripts)
- **Backend:** Python (Flask, Flask-CORS, PyJWT, Gunicorn)
- **Database:** PostgreSQL (managed via Supabase)
- **Authentication:** Supabase Auth (JWT bearer tokens)
- **AI Integration:** Google Gemini API (Pediatric AI Assistant)
- **Hosting & Deployment:**
  - **Frontend:** Vercel
  - **Backend:** Render
  - **Database & Auth:** Supabase

---

## 4. Project Structure

```text
├── backend/                  # Flask REST API server
│   ├── app/                  # Application factory, routes, middleware, and utilities
│   │   ├── routes/           # API endpoints (auth, children, doctors, appointments, etc.)
│   │   ├── middleware/       # JWT authentication and role authorization checks
│   │   └── utils/            # Helper utilities and standard response formatters
│   ├── tests/                # Automated backend test suites
│   ├── manage.py             # CLI management script (e.g., creating admin users)
│   ├── run.py                # Server entry point for local development
│   └── requirements.txt      # Python dependencies
│
│
│
├── frontend/                 # Client-side web application
│   ├── admin/                # Admin portal pages (users, verifications, consultations)
│   ├── doctor/               # Doctor portal pages (appointments, patients, schedule)
│   ├── parent/               # Parent portal pages (dashboard, child profiles, booking)
│   ├── auth/                 # Sign in, sign up, and password reset pages
│   ├── pages/                # Public landing, doctor directory, and informational pages
│   ├── assets/               # CSS styles, JavaScript modules, and images
│   └── index.html            # Landing page
│
│
│
└── supabase/                 # Supabase configuration and database scripts
    ├── migrations/           # SQL migration files defining schema and RLS policies
    └── seeds/                # Initial seed data for development and testing
```

---

## 5. Setup Instructions

### Prerequisites
- Python 3.10 or higher
- A modern web browser
- A simple local static server (e.g., Python `http.server` or VS Code Live Server)

---

### Backend Setup

1. **Navigate to the backend directory:**
   ```bash
   cd backend
   ```

2. **Create and activate a virtual environment:**
   ```bash
   # Windows (PowerShell)
   python -m venv venv
   .\venv\Scripts\activate

   # macOS / Linux
   python3 -m venv venv
   source venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set up environment variables:**
   - Copy `.env.example` to `.env`:
     ```bash
     cp .env.example .env
     ```
   - Fill in your local configuration and Supabase credentials.

5. **Start the backend server:**
   ```bash
   python run.py
   ```
   The backend API will start at `http://127.0.0.1:3000/api/v1`.

---

### Frontend Setup

1. **Navigate to the frontend directory:**
   ```bash
   cd frontend
   ```

2. **Configure API connection (if needed):**
   - Check `assets/js/portal/config.js` to ensure `API_BASE` points to your backend (`http://127.0.0.1:3000/api/v1` for local development or the live Render URL).

3. **Serve the frontend:**
   - Run a lightweight HTTP server:
     ```bash
     python -m http.server 3000
     ```
   - Open your browser at `http://127.0.0.1:3000`.

---

## 6. Environment Variables

Create a `.env` file in the `backend/` directory using the variables described below.

| Variable | Description |
| :--- | :--- |
| `FLASK_APP` | Entry point script for the Flask application (e.g., `run.py`). |
| `FLASK_ENV` | Application runtime environment (`development`, `production`, or `testing`). |
| `FLASK_DEBUG` | Enables hot reloading and debug logs (`1` for enabled, `0` for disabled). |
| `PORT` | Port number on which the backend server runs (default: `5000`). |
| `FRONTEND_URL` | Allowed client origin for CORS requests (e.g., `http://localhost:5173`). |
| `SECRET_KEY` | Secret key used by Flask for cryptographic operations and sessions. |
| `SUPABASE_URL` | The HTTPS URL of your Supabase project instance. |
| `SUPABASE_ANON_KEY` | Supabase public anonymous API key for public requests. |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase private administrative key (used for backend admin tasks). |
| `SUPABASE_JWT_SECRET` | Secret key used by backend middleware to verify user JWT tokens. |
| `DATABASE_URL` | Direct PostgreSQL connection string for Supabase database access. |
| `GEMINI_API_KEY` | Google Gemini API key powering the pediatric AI assistant. |
| `EMERGENCY_HOTLINE_NUMBER` | Contact phone number returned during emergency AI triage. |

> **Security Note:** Never commit your `.env` file or expose private keys and database passwords in version control.

---

## 7. Deployment

- **Frontend:** Deployed as a static website on **Vercel** (`https://littlecare-frontend.vercel.app`).
- **Backend API:** Deployed as a web service on **Render** (`https://littlecare-7mnn.onrender.com/api/v1`).
- **Database & Authentication:** Hosted remotely on **Supabase** (PostgreSQL database with Row Level Security and managed Supabase Auth).

## 8. LittleCare Developers
## Project Team

LittleCare is developed and maintained by a team of three members.

| Name | Role | GitHub Username |
|---|---|---|
| Andal, Juan Miguel P.          | Backend Developer / Deployment & Repository Manager | (https://github.githubassets.com/images/modules/logos_page/GitHub-Mark.png)[@JuanMiguelAndal](https://github.com/JuanMiguelAndal) |
| Bernardo, Xiamara              | UI/UX Designer     | (https://github.githubassets.com/images/modules/logos_page/GitHub-Mark.png)[@Xiamara23](https://github.com/Xiamara23) |
| Rioflorido, Juliana Cecille P. | Frontend Developer | (https://github.githubassets.com/images/modules/logos_page/GitHub-Mark.png)[@Riossium](https://github.com/Riossium) |

### Team Responsibilities

- **Backend Developer:**  Backend development, Supabase database management, API development, Render and Vercel deployment, and GitHub repository management.
- **UI/UX Designer:** User interface and user experience design, wireframes, prototypes, and Figma designs.
- **Frontend Developer:** Frontend development, website implementation, responsive layouts, and integration with backend APIs..

All team members contribute to project planning, testing, and improvements.
