# auth.py
# -*- coding: utf-8 -*-
"""
FluxCRM - Authentication Module
--------------------------------
Handles all authentication flows:
- Email + password login (werkzeug bcrypt hashing)
- Password reset via email (itsdangerous timed tokens)
- Google OAuth login (authlib)
- login_required decorator for route protection

User accounts are stored in data/users.json (local file).
Admin account is auto-created on first run from config.py values.
"""

import json
import secrets
from datetime import datetime
from functools import wraps
from pathlib import Path

from flask import (
    Blueprint, render_template, redirect, url_for,
    request, flash, session
)

auth_bp = Blueprint('auth', __name__)

# ── User storage ──────────────────────────────────────────────────────────
USERS_FILE = Path('data/users.json')


def _load_users():
    """Load all users from the JSON file. Returns empty dict if file missing."""
    USERS_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not USERS_FILE.exists():
        return {}
    try:
        with open(USERS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}


def _save_users(users):
    """Persist users dict to the JSON file."""
    USERS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(USERS_FILE, 'w', encoding='utf-8') as f:
        json.dump(users, f, indent=2, ensure_ascii=False)


def _init_admin():
    """
    Create the default admin account on first run.
    Uses ADMIN_EMAIL and ADMIN_PASSWORD from config.py.
    Does nothing if any users already exist.
    """
    from werkzeug.security import generate_password_hash
    users = _load_users()
    if not users:
        from config import Config
        users[Config.ADMIN_EMAIL] = {
            'email':      Config.ADMIN_EMAIL,
            'password':   generate_password_hash(Config.ADMIN_PASSWORD),
            'name':       'Admin',
            'role':       'admin',
            'created_at': datetime.now().isoformat()
        }
        _save_users(users)
        print(f"✅ Admin user created: {Config.ADMIN_EMAIL}")
    return users


def get_user(email):
    """Get a user by email address. Returns None if not found."""
    return _load_users().get(email.lower().strip())


# ── Password reset tokens ─────────────────────────────────────────────────

def _get_serializer():
    from itsdangerous import URLSafeTimedSerializer
    from config import Config
    return URLSafeTimedSerializer(Config.SECRET_KEY)


def generate_reset_token(email):
    """Generate a signed, time-limited token for password reset."""
    return _get_serializer().dumps(email.lower(), salt='reset-password-salt')


def verify_reset_token(token, max_age=3600):
    """
    Verify a password reset token.

    Returns:
        email (str) if valid, None if expired or invalid
    """
    from itsdangerous import SignatureExpired, BadSignature
    try:
        return _get_serializer().loads(token, salt='reset-password-salt', max_age=max_age)
    except (SignatureExpired, BadSignature):
        return None


# ── Route protection ──────────────────────────────────────────────────────

def login_required(f):
    """
    Decorator to protect routes that require authentication.
    Redirects to login page if session has no active user.
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user' not in session:
            flash('Please login to continue.', 'warning')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


# ══════════════════════════════════════════════════════════════════════════
# ROUTES
# ══════════════════════════════════════════════════════════════════════════

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Handle email/password login."""
    if 'user' in session:
        return redirect(url_for('dashboard'))

    _init_admin()  # Create admin on first run

    if request.method == 'POST':
        from werkzeug.security import check_password_hash

        email    = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        remember = request.form.get('remember')
        user     = get_user(email)

        if user and user.get('password') and check_password_hash(user['password'], password):
            session.permanent   = bool(remember)
            session['user']       = user['email']
            session['user_email'] = user['email']
            session['user_name']  = user.get('name', 'Admin')
            session['user_role']  = user.get('role', 'admin')
            flash(f"Welcome back, {user.get('name', 'Admin')}! 👋", 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password.', 'danger')

    return render_template('auth/login.html')


@auth_bp.route('/logout')
def logout():
    """Clear session and redirect to login."""
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('auth.login'))


@auth_bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    """
    Send a password reset email.
    Always shows the same message regardless of whether the email exists
    (prevents user enumeration attacks).
    """
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        user  = get_user(email)

        if user:
            token     = generate_reset_token(email)
            reset_url = url_for('auth.reset_password', token=token, _external=True)
            try:
                from app import mail
                from flask_mail import Message
                msg = Message(
                    subject='🔐 Password Reset Request',
                    recipients=[email],
                    html=render_template('auth/email_reset.html',
                                          reset_url=reset_url,
                                          user_name=user.get('name', 'User'))
                )
                mail.send(msg)
                print(f"✅ Reset email sent to {email}")
            except Exception as e:
                print(f"⚠️ Failed to send reset email: {e}")

        # Same message whether user exists or not (security)
        flash('If that email exists, a reset link has been sent. Check your inbox!', 'info')
        return redirect(url_for('auth.login'))

    return render_template('auth/forgot_password.html')


@auth_bp.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    """Validate reset token and allow the user to set a new password."""
    email = verify_reset_token(token)

    if not email:
        flash('Reset link is invalid or has expired (1 hour limit).', 'danger')
        return redirect(url_for('auth.forgot_password'))

    if request.method == 'POST':
        from werkzeug.security import generate_password_hash

        password  = request.form.get('password', '')
        password2 = request.form.get('password2', '')

        if len(password) < 8:
            flash('Password must be at least 8 characters.', 'danger')
            return render_template('auth/reset_password.html', token=token)

        if password != password2:
            flash('Passwords do not match!', 'danger')
            return render_template('auth/reset_password.html', token=token)

        users = _load_users()
        if email in users:
            users[email]['password'] = generate_password_hash(password)
            _save_users(users)
            flash('✅ Password updated! You can now login.', 'success')
            return redirect(url_for('auth.login'))

        flash('User not found.', 'danger')
        return redirect(url_for('auth.login'))

    return render_template('auth/reset_password.html', token=token)


# ══════════════════════════════════════════════════════════════════════════
# GOOGLE OAUTH
# ══════════════════════════════════════════════════════════════════════════

def init_oauth(app):
    """
    Initialize Google OAuth using Authlib.
    Returns (oauth, google) tuple.
    Returns (None, None) if authlib is not installed or credentials are missing.
    """
    try:
        from authlib.integrations.flask_client import OAuth
        oauth  = OAuth(app)
        google = oauth.register(
            name='google',
            client_id=app.config.get('GOOGLE_CLIENT_ID', ''),
            client_secret=app.config.get('GOOGLE_CLIENT_SECRET', ''),
            server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
            client_kwargs={'scope': 'openid email profile'}
        )
        return oauth, google
    except ImportError:
        print("⚠️ authlib not installed — Google OAuth disabled")
        return None, None


@auth_bp.route('/login/google')
def login_google():
    """Redirect to Google OAuth consent screen."""
    try:
        from app import google_oauth
        if google_oauth is None:
            flash('Google login is not configured.', 'warning')
            return redirect(url_for('auth.login'))
        redirect_uri = url_for('auth.google_callback', _external=True)
        return google_oauth.authorize_redirect(redirect_uri)
    except Exception as e:
        flash(f'Google login error: {e}', 'danger')
        return redirect(url_for('auth.login'))


@auth_bp.route('/login/google/callback')
def google_callback():
    """Handle the OAuth callback from Google. Creates user if first login."""
    try:
        from app import google_oauth
        from werkzeug.security import generate_password_hash

        token    = google_oauth.authorize_access_token()
        userinfo = token.get('userinfo')
        email    = userinfo['email'].lower()
        name     = userinfo.get('name', email)

        users = _load_users()
        if email not in users:
            users[email] = {
                'email':      email,
                'password':   generate_password_hash(secrets.token_hex(32)),
                'name':       name,
                'role':       'user',
                'oauth':      'google',
                'created_at': datetime.now().isoformat()
            }
            _save_users(users)

        session['user']       = email
        session['user_email'] = email
        session['user_name']  = name
        session['user_role']  = users[email].get('role', 'user')
        flash(f'Welcome, {name}! 👋', 'success')
        return redirect(url_for('dashboard'))

    except Exception as e:
        flash(f'Google login failed: {e}', 'danger')
        return redirect(url_for('auth.login'))
