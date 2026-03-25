# 🚀 Deployment Guide

## Table of Contents
- [Requirements](#requirements)
- [cPanel Shared Hosting](#cpanel-shared-hosting)
- [New Client Setup](#new-client-setup)
- [Environment Variables](#environment-variables)
- [Google Sheets Setup](#google-sheets-setup)
- [Gmail App Password](#gmail-app-password)
- [Troubleshooting](#troubleshooting)

---

## Requirements

- Python 3.11+
- cPanel with Passenger WSGI support
- SSL certificate (HTTPS required for secure cookies)
- (Optional) Google Cloud account for Sheets sync + OCR

---

## cPanel Shared Hosting

### Step 1 — Create subdomain
1. Login to cPanel
2. Go to **Domains** → **Subdomains**
3. Create: `client1.yourplatform.ro`
4. Note the document root path

### Step 2 — Upload files
```bash
# Via SFTP (FileZilla or similar):
Host: yourplatform.ro
Username: your-cpanel-user
Password: your-cpanel-password
Port: 21 (FTP) or 22 (SFTP)

# Upload all files to:
/home/username/client1.yourplatform.ro/
```

### Step 3 — Create virtual environment
```bash
# SSH into your server:
ssh username@yourplatform.ro

cd /home/username/client1.yourplatform.ro

# Create virtualenv (cPanel usually has this):
virtualenv -p python3.11 venv
# OR use cPanel Python Selector
```

### Step 4 — Install dependencies
```bash
source venv/bin/activate
pip install -r requirements.txt
```

### Step 5 — Configure environment
```bash
cp .env.example .env
nano .env
# Fill in all required values
```

### Step 6 — Create required folders
```bash
mkdir -p data backups credentials assets temp_uploads tmp
chmod 700 data backups credentials
echo "Deny from all" > data/.htaccess
echo "Deny from all" > backups/.htaccess
echo "Deny from all" > credentials/.htaccess
```

### Step 7 — Add company logo
```bash
# Upload client logo as:
assets/logo.png
# Recommended: 300x100px, transparent background PNG
```

### Step 8 — Configure Passenger
Make sure `passenger_wsgi.py` loads your `.env`:
```python
import sys, os
from pathlib import Path

env_file = Path(os.path.dirname(__file__)) / '.env'
if env_file.exists():
    with open(env_file) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, _, value = line.partition('=')
                os.environ.setdefault(key.strip(), value.strip())

sys.path.insert(0, os.path.dirname(__file__))
from app import app as application
```

### Step 9 — Restart & verify
```bash
mkdir -p tmp
touch tmp/restart.txt

# Check logs:
tail -f debug.log
```

---

## New Client Setup

Use this checklist for every new client (≈15 minutes):

```bash
# 1. Copy files from existing deployment
cp -r /home/user/existing-client.ro/* /home/user/new-client.ro/

# 2. Clear client-specific data
rm -f data/orders.csv
rm -f data/users.json
rm -f debug.log
rm -rf backups/*
rm -f assets/logo.png

# 3. Create fresh .env
cp .env.example .env
nano .env   # Fill in new client data

# 4. Upload client logo
# → assets/logo.png

# 5. Upload Google credentials (if using Sheets)
# → credentials/service_account.json

# 6. Generate unique SECRET_KEY
python3 -c "import secrets; print(secrets.token_hex(32))"
# → Paste into .env SECRET_KEY

# 7. Set correct permissions
chmod 700 data backups credentials
echo "Deny from all" > data/.htaccess
echo "Deny from all" > backups/.htaccess
echo "Deny from all" > credentials/.htaccess

# 8. Restart
touch tmp/restart.txt

# 9. Verify
tail -f debug.log
# → Should see: "✅ Admin user created: admin@client.ro"
```

---

## Google Sheets Setup

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a new project
3. Enable **Google Sheets API** and **Google Drive API**
4. Go to **Credentials** → **Create Service Account**
5. Download JSON key → save as `credentials/service_account.json`
6. Create a Google Sheet → copy the ID from URL
7. Share the sheet with the service account email
8. Set `GOOGLE_SHEETS_SPREADSHEET_ID` in `.env`

---

## Gmail App Password

Required for password reset emails:

1. Go to [myaccount.google.com](https://myaccount.google.com)
2. **Security** → **2-Step Verification** (enable if not already)
3. **Security** → **App Passwords**
4. Select **Mail** → **Generate**
5. Copy the 16-character password
6. Set `MAIL_PASSWORD=xxxx xxxx xxxx xxxx` in `.env`

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| 500 error on startup | Check `debug.log`, verify all pip packages installed |
| Login not working | Check `ADMIN_EMAIL` and `ADMIN_PASSWORD` in `.env` |
| PDF not generating | Verify `reportlab` is installed |
| Sheets not syncing | Check `credentials/service_account.json` exists |
| Email not sending | Verify Gmail App Password, not regular password |
| Static files 404 | Check `assets/` folder exists |
