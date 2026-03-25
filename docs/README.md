# 🛠️ FluxCRM - Service Management Platform

> A lightweight, flexible CRM built with Flask for small service businesses.
> Manage orders, clients, repairs, and generate PDF receipts — all in one place.

![Python](https://img.shields.io/badge/Python-3.11+-blue?logo=python)
![Flask](https://img.shields.io/badge/Flask-3.1-green?logo=flask)
![License](https://img.shields.io/badge/License-MIT-yellow)
![Status](https://img.shields.io/badge/Status-Active-brightgreen)

---

## ✨ Features

- 📋 **Order Management** — Create, update, and track service orders
- 👥 **Client Management** — Auto-complete for returning clients
- 🔐 **Authentication** — Email/password login + Google OAuth + password reset
- 📄 **PDF Receipts** — Auto-generate intake & completion receipts
- 📊 **Reports** — Monthly revenue, order stats, payment tracking
- 📷 **OCR Label Scan** — Scan printer labels via camera (Google Vision API)
- ☁️ **Google Sheets Sync** — Background sync as cloud backup
- 💾 **Auto Backup** — Local CSV backups every 6 hours
- 📱 **Mobile Ready** — Responsive Bootstrap 5 UI

---

## 🖥️ Screenshots

> Add screenshots here after deployment.

---

## 🚀 Quick Start

### 1. Clone the repository
```bash
git clone https://github.com/yourusername/fluxcrm.git
cd fluxcrm
```

### 2. Create virtual environment
```bash
python -m venv venv
source venv/bin/activate        # Linux/macOS
venv\Scripts\activate           # Windows
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure environment
```bash
cp .env.example .env
nano .env   # Fill in your values
```

### 5. Run the application
```bash
python app.py
```

Visit `http://localhost:5000` — default login: `admin@yourdomain.com` / password from `.env`

---

## ⚙️ Configuration

All configuration is done via environment variables. See `.env.example` for full reference.

| Variable | Description | Required |
|----------|-------------|:--------:|
| `SECRET_KEY` | Flask session secret (generate random!) | ✅ |
| `ADMIN_EMAIL` | Default admin email | ✅ |
| `ADMIN_PASSWORD` | Default admin password | ✅ |
| `COMPANY_NAME` | Your client's company name | ✅ |
| `GOOGLE_SHEETS_SPREADSHEET_ID` | Google Sheets ID for backup | ⚠️ Optional |
| `MAIL_USERNAME` | Gmail address for password reset | ⚠️ Optional |
| `MAIL_PASSWORD` | Gmail App Password | ⚠️ Optional |
| `GOOGLE_CLIENT_ID` | Google OAuth Client ID | ⚠️ Optional |
| `BRAND_COLOR` | Primary brand color (hex) | ⚠️ Optional |

---

## 📁 Project Structure

```
fluxcrm/
├── app.py                  # Flask routes & application entry point
├── crm.py                  # Core CRM logic (CSV + Google Sheets)
├── auth.py                 # Authentication (login, OAuth, password reset)
├── config.py               # Configuration from environment variables
├── pdf_generator.py        # PDF receipt generation (ReportLab)
├── ocr_service.py          # OCR label scanning (Google Vision)
├── backup_manager.py       # Automatic CSV backup system
├── passenger_wsgi.py       # cPanel/Passenger deployment entry
├── requirements.txt        # Python dependencies
├── .env.example            # Environment variables template
│
├── templates/
│   ├── base.html           # Base layout
│   ├── dashboard.html      # Orders list + search + pagination
│   ├── new_order.html      # Create order form
│   ├── edit_order.html     # Edit order form
│   ├── view_order.html     # Order detail + PDF download
│   ├── reports.html        # Analytics & statistics
│   └── auth/
│       ├── login.html      # Login page
│       ├── forgot_password.html
│       ├── reset_password.html
│       └── email_reset.html
│
├── assets/
│   └── logo.png            # Company logo (replace per client)
│
├── credentials/
│   └── service_account.json  # Google API credentials (NOT committed)
│
├── data/                   # Auto-created, NOT committed
│   ├── orders.csv          # Main database
│   └── users.json          # User accounts
│
└── backups/                # Auto-created, NOT committed
```

---

## 🔧 Deployment (cPanel / Shared Hosting)

See [DEPLOYMENT.md](DEPLOYMENT.md) for full step-by-step guide.

**Quick summary:**
```bash
# 1. Upload files via SFTP
# 2. Create virtualenv in cPanel
# 3. pip install -r requirements.txt
# 4. Set up .env file
# 5. Configure passenger_wsgi.py
# 6. touch tmp/restart.txt
```

---

## 🏭 Multi-Client Setup

This app is designed for **multi-tenant deployment** — one instance per client subdomain.

```
client1.yourplatform.ro   ← Client 1 (own data, own config)
client2.yourplatform.ro   ← Client 2 (own data, own config)
```

Each client gets:
- ✅ Separate `.env` configuration
- ✅ Separate `data/orders.csv`
- ✅ Separate `data/users.json`
- ✅ Custom logo in `assets/logo.png`
- ✅ Custom brand color via `BRAND_COLOR`

See [DEPLOYMENT.md](DEPLOYMENT.md#new-client-setup) for the new client checklist.

---

## 🛡️ Security

- Passwords hashed with **Werkzeug/bcrypt**
- Session cookies: `HttpOnly`, `SameSite=Lax`, `Secure` (HTTPS)
- Password reset tokens expire after **1 hour** (itsdangerous)
- Sensitive folders protected with `.htaccess`
- Never commit `.env`, `credentials/`, `data/`, `backups/`

---

## 📦 Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.11, Flask 3.1 |
| Database | CSV (local) + Google Sheets (backup) |
| Auth | Werkzeug + itsdangerous + Authlib (OAuth) |
| PDF | ReportLab |
| OCR | Google Cloud Vision API |
| Frontend | Bootstrap 5, Bootstrap Icons |
| Hosting | cPanel + Passenger WSGI |

---

## 🤝 Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md)

---

## 📄 License

MIT License — see [LICENSE](LICENSE)

---

## 👤 Author

Built with ❤️ for small service businesses in Romania.
