# MediTrack — Smart Healthcare Management System

A full-stack Flask + Socket.IO healthcare management system with real-time features, health analytics, and secure data persistence.

---

## 🏗 Architecture Justification (MVC Pattern)

This project follows the **Model-View-Controller (MVC)** architecture pattern:

*   **Model (`models.py`):** Handles data logic and database schema using SQLAlchemy ORM.
*   **View (`templates/`):** Manages the presentation layer using Jinja2 templates and Chart.js for visualization.
*   **Controller (`app.py`):** Orchestrates the flow between models and views, handles HTTP requests, and manages WebSocket events via Socket.IO.

This separation ensures maintainability, scalability, and clean code organization, fitting the requirements of a multi-module healthcare system.

---

## 🚀 Quick Start (SQLite — zero config)

```bash
pip install -r requirements.txt
python app.py
```

Then open http://localhost:5000

**Demo login:** `demo@meditrack.com` / `password`

---

## 🛠 Features Implemented (Complete Iteration 3)

| Module | Feature | Status |
|---|---|---|
| **Auth** | Secure login/signup with bcrypt & session management | ✅ |
| **Auth** | Account lockout after 5 failed attempts (BVA verified) | ✅ |
| **Appts** | specialty-based doctor filtering & slot booking | ✅ |
| **Records** | Multi-format file uploads (PDF/Image) & download | ✅ |
| **Meds** | Daily medication checklist & refill tracking | ✅ |
| **Presc** | Doctor issued digital prescriptions | ✅ |
| **Chat** | Real-time messaging using **WebSockets (Socket.IO)** | ✅ |
| **Analytics**| Visual health trends & adherence metrics with **Chart.js**| ✅ |
| **Safety** | High-visibility **Emergency Health Card** | ✅ |

---

## 🧪 Testing Summary

The project includes a comprehensive test suite in `test_app.py` covering:
*   **Unit & Integration Tests:** 16 cases passing.
*   **Boundary Value Analysis (BVA):** Verified exactly 5 attempts for account lockout.
*   **Functional Testing:** Full coverage of all core modules.

Run tests: `python -m pytest test_app.py`

---

## 📂 Project Structure

```
meditrack/
├── app.py                        # Controller: Routes & WebSocket events
├── models.py                     # Models: Database schema
├── test_app.py                   # Testing suite (Unit, Integration, BVA)
├── requirements.txt              # Dependencies (Flask, SocketIO, etc.)
├── instance/
│   └── meditrack.db              # SQLite DB (auto-seeded)
├── static/
│   ├── css/                      # Global styles
│   └── uploads/                  # Secure file storage
└── templates/
    ├── screen1_landing.html      # Landing Page
    ├── screen2_dashboard.html    # Patient/Doctor Dashboard
    ├── screen3_appointments.html # Booking Management
    ├── screen4_records.html      # Health Record Timeline
    ├── screen5_emergency.html    # Emergency Health Card
    ├── screen6_messages.html     # Real-time Chat UI
    ├── screen7_prescriptions.html# Prescription Management
    └── screen8_analytics.html    # Health Analytics
```
