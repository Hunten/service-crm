# config.py
# -*- coding: utf-8 -*-
"""
FluxCRM Configuration
---------------------
All settings are loaded from environment variables.
For local development, copy .env.example to .env and fill in your values.
Never hardcode sensitive values directly in this file.
"""

import os
from datetime import timedelta


class Config:
    # ── Security ──────────────────────────────────────────────────────────
    # Generate with: python -c "import secrets; print(secrets.token_hex(32))"
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'change-this-insecure-default-key!'

    # ── Session ───────────────────────────────────────────────────────────
    PERMANENT_SESSION_LIFETIME = timedelta(hours=24)
    SESSION_COOKIE_HTTPONLY    = True
    SESSION_COOKIE_SAMESITE    = 'Lax'
    SESSION_COOKIE_SECURE      = True  # Set to False for local HTTP development

    # ── Admin Account ─────────────────────────────────────────────────────
    ADMIN_USERNAME = os.environ.get('ADMIN_USERNAME') or 'admin'
    ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD') or 'ChangeMe123!'
    ADMIN_EMAIL    = os.environ.get('ADMIN_EMAIL')    or 'admin@yourdomain.com'

    # ── Branding & App Identity ───────────────────────────────────────────
    APP_NAME      = os.environ.get('APP_NAME',      'FluxCRM')
    BRAND_COLOR   = os.environ.get('BRAND_COLOR',   '#4361ee')
    BRAND_COLOR2  = os.environ.get('BRAND_COLOR2',  '#06d6a0')

    # ── Industry Type ─────────────────────────────────────────────────────
    # Controls field labels and PDF templates
    # Options: service_printers, service_gsm, service_auto, salon, generic
    INDUSTRY_TYPE = os.environ.get('INDUSTRY_TYPE', 'service_printers')

    # ── Company Information ───────────────────────────────────────────────
    # Appears on PDF receipts and email templates
    COMPANY_INFO = {
        'company_name':    os.environ.get('COMPANY_NAME')    or 'Your Company Name',
        'company_address': os.environ.get('COMPANY_ADDRESS') or 'Street, City, Country',
        'cui':             os.environ.get('COMPANY_CUI')     or 'RO00000000',
        'reg_com':         os.environ.get('COMPANY_REGCOM')  or 'J00/0000/0000',
        'phone':           os.environ.get('COMPANY_PHONE')   or '+40700000000',
        'email':           os.environ.get('COMPANY_EMAIL')   or 'contact@yourdomain.com',
        'website':         os.environ.get('COMPANY_WEBSITE') or 'www.yourdomain.com',
    }

    # ── Google Sheets Backup ──────────────────────────────────────────────
    # Optional: syncs orders to Google Sheets as a cloud backup
    GOOGLE_SHEETS_ENABLED        = os.environ.get('GOOGLE_SHEETS_ENABLED', 'false').lower() == 'true'
    SERVICE_ACCOUNT_FILE         = os.environ.get('SERVICE_ACCOUNT_FILE', 'credentials/service_account.json')
    GOOGLE_SHEETS_SPREADSHEET_ID = os.environ.get('GOOGLE_SHEETS_SPREADSHEET_ID', '')
    GOOGLE_SHEETS_WORKSHEET      = os.environ.get('GOOGLE_SHEETS_WORKSHEET', 'Orders')
    GOOGLE_SHEETS_CREDENTIALS    = os.environ.get('GOOGLE_SHEETS_CREDENTIALS')

    # ── Flask-Mail (password reset emails) ───────────────────────────────
    # Requires a Gmail App Password — NOT your regular Gmail password
    MAIL_SERVER         = 'smtp.gmail.com'
    MAIL_PORT           = 587
    MAIL_USE_TLS        = True
    MAIL_USERNAME       = os.environ.get('MAIL_USERNAME', '')
    MAIL_PASSWORD       = os.environ.get('MAIL_PASSWORD', '')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_USERNAME', '')

    # ── Google OAuth (optional login with Google) ─────────────────────────
    # Get credentials at: console.cloud.google.com
    GOOGLE_CLIENT_ID     = os.environ.get('GOOGLE_CLIENT_ID', '')
    GOOGLE_CLIENT_SECRET = os.environ.get('GOOGLE_CLIENT_SECRET', '')

    # ── File Upload ───────────────────────────────────────────────────────
    UPLOAD_FOLDER      = 'assets'
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max upload size

    # ── Backup ────────────────────────────────────────────────────────────
    BACKUP_ENABLED   = os.environ.get('BACKUP_ENABLED', 'true').lower() == 'true'
    BACKUP_KEEP_DAYS = int(os.environ.get('BACKUP_KEEP_DAYS', '30'))
