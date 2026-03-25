# app.py
# -*- coding: utf-8 -*-
"""
FluxCRM - Main Application
--------------------------
Flask routes and application entry point.
All sensitive configuration is loaded from environment variables via config.py
"""

import sys
import os
import json
import tempfile
import traceback
import logging
from datetime import datetime, date
from functools import wraps
from pathlib import Path

import pandas as pd
from flask import (
    Flask, render_template, request, redirect,
    url_for, session, send_file, flash, jsonify
)
from flask_mail import Mail
from werkzeug.utils import secure_filename

from crm import PrinterServiceCRM
from pdf_generator import generate_initial_receipt_pdf, generate_completion_receipt_pdf
from config import Config
from auth import auth_bp, login_required, init_oauth

# ── Logging ───────────────────────────────────────────────────────────────
logging.basicConfig(
    filename='debug.log',
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

# ── App Initialization ────────────────────────────────────────────────────
app = Flask(__name__)
app.config.from_object(Config)

# ── Extensions ────────────────────────────────────────────────────────────
mail         = Mail(app)
oauth, google_oauth = init_oauth(app)

# ── Blueprints ────────────────────────────────────────────────────────────
app.register_blueprint(auth_bp)

# ── CRM Instance ──────────────────────────────────────────────────────────
crm = PrinterServiceCRM()


# ══════════════════════════════════════════════════════════════════════════
# JINJA2 FILTERS
# ══════════════════════════════════════════════════════════════════════════

@app.template_filter('from_json')
def from_json_filter(s):
    """Parse a JSON string to a Python object in templates."""
    try:
        return json.loads(s) if s else []
    except Exception:
        return []


# ══════════════════════════════════════════════════════════════════════════
# ROUTES — PUBLIC
# ══════════════════════════════════════════════════════════════════════════

@app.route('/')
def index():
    """Redirect to dashboard if logged in, otherwise to login."""
    if 'user' not in session:
        return redirect(url_for('auth.login'))
    return redirect(url_for('dashboard'))


# ══════════════════════════════════════════════════════════════════════════
# ROUTES — DASHBOARD
# ══════════════════════════════════════════════════════════════════════════

@app.route('/dashboard')
@login_required
def dashboard():
    """
    Main dashboard with order list, search, pagination, and monthly stats.
    Supports search by order ID, client name, phone, and device info.
    """
    search_query = request.args.get('search', '')
    page         = request.args.get('page', 1, type=int)
    per_page     = 20

    df = crm.list_orders_df()

    if df.empty:
        return render_template('dashboard.html',
            orders=[], search_query=search_query,
            total_orders_month=0, revenue_month=0,
            pending_orders=0, unpaid_orders=0,
            total_pages=0, current_page=1, total_orders=0)

    # Determine date column for statistics
    today           = datetime.now()
    first_day_month = today.replace(day=1)
    date_col        = None

    if 'date_received' in df.columns:
        df['_date_calc'] = pd.to_datetime(df['date_received'], errors='coerce')
        date_col = '_date_calc'
    elif 'created_at' in df.columns:
        df['_date_calc'] = pd.to_datetime(df['created_at'], errors='coerce')
        date_col = '_date_calc'

    # Orders received this month
    total_orders_month = 0
    if date_col:
        total_orders_month = int((df[date_col] >= first_day_month).sum())

    # Revenue this month (completed + paid orders only)
    revenue_month = 0
    if all(c in df.columns for c in ['total_cost', 'status', 'payment_status']) and date_col:
        mask_rev = (
            (df[date_col] >= first_day_month) &
            (df['status'] == 'Completed') &
            (df['payment_status'] == 'Paid')
        )
        revenue_month = pd.to_numeric(df.loc[mask_rev, 'total_cost'], errors='coerce').sum()

    # Pending and unpaid counts
    pending_orders = int((df['status'] == 'Pending').sum()) if 'status' in df.columns else 0
    unpaid_orders  = int((df['payment_status'] == 'Unpaid').sum()) if 'payment_status' in df.columns else 0

    # Search filter
    if search_query:
        pattern = search_query.lower()
        mask    = pd.Series([False] * len(df))
        for col in ['order_id', 'client_name', 'client_phone', 'printers_json']:
            if col in df.columns:
                mask = mask | df[col].astype(str).str.lower().str.contains(pattern, na=False)
        df = df[mask]

    # Sort newest first
    if 'order_id' in df.columns:
        df['_order_num'] = df['order_id'].str.extract(r'(\d+)').astype(int)
        df = df.sort_values('_order_num', ascending=False).drop(columns=['_order_num'])
    elif date_col:
        df = df.sort_values(date_col, ascending=False)

    # Pagination
    total_orders = len(df)
    total_pages  = max(1, (total_orders + per_page - 1) // per_page)
    start_idx    = (page - 1) * per_page
    orders_page  = df.iloc[start_idx:start_idx + per_page].to_dict('records')

    return render_template('dashboard.html',
        orders=orders_page,
        search_query=search_query,
        total_orders_month=total_orders_month,
        revenue_month=int(revenue_month) if revenue_month else 0,
        pending_orders=pending_orders,
        unpaid_orders=unpaid_orders,
        total_pages=total_pages,
        current_page=page,
        total_orders=total_orders)


# ══════════════════════════════════════════════════════════════════════════
# ROUTES — ORDERS
# ══════════════════════════════════════════════════════════════════════════

@app.route('/orders/new', methods=['GET', 'POST'])
@login_required
def new_order():
    """Create a new service order with one or more devices."""
    if request.method == 'POST':
        try:
            # Collect client info
            client_name       = request.form.get('client_name')
            client_phone      = request.form.get('client_phone')
            client_email      = request.form.get('client_email', '')
            issue_description = request.form.get('issue_description')
            accessories       = request.form.get('accessories', '')
            notes             = request.form.get('notes', '')
            date_received     = request.form.get('date_received')
            date_pickup       = request.form.get('date_pickup')

            # Collect devices (supports multiple devices per order)
            printers_list = []
            printer_count = int(request.form.get('printer_count', 1))

            for i in range(printer_count):
                brand   = request.form.get(f'printer_brand_{i}', '').strip()
                model   = request.form.get(f'printer_model_{i}', '').strip()
                serial  = request.form.get(f'printer_serial_{i}', '').strip()
                warranty= request.form.get(f'printer_warranty_{i}') == 'on'
                if brand or model:
                    printers_list.append({
                        'brand': brand, 'model': model,
                        'serial': serial, 'warranty': warranty
                    })

            if not printers_list:
                flash('Please add at least one device!', 'error')
                return render_template('new_order.html',
                    company=app.config['COMPANY_INFO'],
                    today=date.today().strftime('%Y-%m-%d'))

            order_id = crm.create_service_order(
                client_name, client_phone, client_email,
                printers_list, issue_description, accessories,
                notes, date_received, date_pickup
            )

            if order_id:
                session['last_order_id'] = order_id
                flash(f'Order {order_id} created successfully!', 'success')
                return redirect(url_for('view_order', order_id=order_id))
            else:
                flash('Error creating order!', 'error')

        except Exception as e:
            logging.error(f"ERROR in new_order: {e}
{traceback.format_exc()}")
            flash(f'Error: {str(e)}', 'error')

    return render_template('new_order.html',
        company=app.config['COMPANY_INFO'],
        today=date.today().strftime('%Y-%m-%d'))


@app.route('/orders/<order_id>')
@login_required
def view_order(order_id):
    """View a single order with all details and PDF download options."""
    df    = crm.list_orders_df()
    order = df[df['order_id'] == order_id]

    if order.empty:
        flash('Order not found!', 'error')
        return redirect(url_for('dashboard'))

    order_data = order.iloc[0].to_dict()
    printers   = crm.load_printers_from_order(order_data)
    return render_template('view_order.html',
        order=order_data, printers=printers,
        company=app.config['COMPANY_INFO'])


@app.route('/orders/<order_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_order(order_id):
    """Edit an existing order — status, repair details, costs, devices."""
    df    = crm.list_orders_df()
    order = df[df['order_id'] == order_id]

    if order.empty:
        flash('Order not found!', 'error')
        return redirect(url_for('dashboard'))

    order_data = order.iloc[0].to_dict()

    if request.method == 'POST':
        updates = {
            'client_name':    request.form.get('client_name'),
            'client_phone':   request.form.get('client_phone'),
            'client_email':   request.form.get('client_email', ''),
            'status':         request.form.get('status'),
            'payment_status': request.form.get('payment_status'),
            'technician':     request.form.get('technician', ''),
            'repair_details': request.form.get('repair_details', ''),
            'parts_used':     request.form.get('parts_used', ''),
            'labor_cost':     float(request.form.get('labor_cost', 0)),
            'parts_cost':     float(request.form.get('parts_cost', 0)),
            'date_completed': request.form.get('date_completed', ''),
            'date_picked_up': request.form.get('date_picked_up', ''),
            'notes':          request.form.get('notes', ''),
        }

        # Update device list
        printer_count = int(request.form.get('printer_count', 1))
        printers_list = []
        for i in range(printer_count):
            brand   = request.form.get(f'printer_brand_{i}', '').strip()
            model   = request.form.get(f'printer_model_{i}', '').strip()
            serial  = request.form.get(f'printer_serial_{i}', '').strip()
            warranty= request.form.get(f'printer_warranty_{i}') == 'on'
            if brand or model:
                printers_list.append({
                    'brand': brand, 'model': model,
                    'serial': serial, 'warranty': warranty
                })

        if printers_list:
            updates['printers_json'] = json.dumps(printers_list, ensure_ascii=False)

        if crm.update_order(order_id, **updates):
            flash('Order updated successfully!', 'success')
            return redirect(url_for('view_order', order_id=order_id))
        else:
            flash('Error updating order!', 'error')

    printers = crm.load_printers_from_order(order_data)
    return render_template('edit_order.html',
        order=order_data, printers=printers,
        company=app.config['COMPANY_INFO'])


@app.route('/orders/<order_id>/delete', methods=['POST'])
@login_required
def delete_order(order_id):
    """Permanently delete an order."""
    if crm.delete_order(order_id):
        flash(f'Order {order_id} deleted successfully!', 'success')
    else:
        flash('Error deleting order!', 'error')
    return redirect(url_for('dashboard'))


# ══════════════════════════════════════════════════════════════════════════
# ROUTES — PDF RECEIPTS
# ══════════════════════════════════════════════════════════════════════════

def _load_logo():
    """Load company logo from assets folder. Returns bytes or None."""
    logo_path = Path('assets/logo.png')
    if logo_path.exists():
        with open(logo_path, 'rb') as f:
            return f.read()
    return None


@app.route('/orders/<order_id>/receipt/initial')
@login_required
def download_receipt(order_id):
    """Download the intake receipt PDF for a service order."""
    try:
        df    = crm.list_orders_df()
        order = df[df['order_id'] == order_id]
        if order.empty:
            flash('Order not found!', 'error')
            return redirect(url_for('dashboard'))

        order_data = order.iloc[0].to_dict()
        pdf_buffer = generate_initial_receipt_pdf(
            order_data, app.config['COMPANY_INFO'], _load_logo()
        )
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.pdf', dir='/tmp')
        temp_file.write(pdf_buffer.getvalue())
        temp_file.close()
        return send_file(temp_file.name, mimetype='application/pdf',
                         as_attachment=True, download_name=f'Intake_{order_id}.pdf')

    except Exception as e:
        logging.error(f"PDF error: {e}
{traceback.format_exc()}")
        flash(f'Error generating PDF: {str(e)}', 'error')
        return redirect(url_for('view_order', order_id=order_id))


@app.route('/orders/<order_id>/receipt/completion')
@login_required
def download_completion_receipt(order_id):
    """Download the completion receipt PDF for a finished service order."""
    try:
        df    = crm.list_orders_df()
        order = df[df['order_id'] == order_id]
        if order.empty:
            flash('Order not found!', 'error')
            return redirect(url_for('dashboard'))

        order_data = order.iloc[0].to_dict()
        pdf_buffer = generate_completion_receipt_pdf(
            order_data, app.config['COMPANY_INFO'], _load_logo()
        )
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.pdf', dir='/tmp')
        temp_file.write(pdf_buffer.getvalue())
        temp_file.close()
        return send_file(temp_file.name, mimetype='application/pdf',
                         as_attachment=True, download_name=f'Completion_{order_id}.pdf')

    except Exception as e:
        logging.error(f"PDF error: {e}
{traceback.format_exc()}")
        flash(f'Error generating PDF: {str(e)}', 'error')
        return redirect(url_for('view_order', order_id=order_id))


# ══════════════════════════════════════════════════════════════════════════
# ROUTES — REPORTS
# ══════════════════════════════════════════════════════════════════════════

@app.route('/reports')
@login_required
def reports():
    """
    Analytics page with monthly revenue, order counts,
    status breakdown, and payment tracking.
    """
    df = crm.list_orders_df()

    if df.empty:
        return render_template('reports.html',
            data={}, monthly_data=[], company=app.config['COMPANY_INFO'])

    # Date column detection
    date_col = None
    if 'date_received' in df.columns:
        df['_date'] = pd.to_datetime(df['date_received'], errors='coerce')
        date_col = '_date'
    elif 'created_at' in df.columns:
        df['_date'] = pd.to_datetime(df['created_at'], errors='coerce')
        date_col = '_date'

    # Overall statistics
    total_revenue  = pd.to_numeric(df['total_cost'], errors='coerce').sum() if 'total_cost' in df.columns else 0
    avg_cost       = pd.to_numeric(df['total_cost'], errors='coerce').mean() if 'total_cost' in df.columns else 0
    status_counts  = df['status'].value_counts().to_dict() if 'status' in df.columns else {}
    payment_counts = df['payment_status'].value_counts().to_dict() if 'payment_status' in df.columns else {}

    # Monthly breakdown — last 12 months
    monthly_data = []
    if date_col and not df[date_col].isna().all():
        df_d = df[df[date_col].notna()].copy()
        df_d['year_month'] = df_d[date_col].dt.to_period('M')
        monthly_stats = df_d.groupby('year_month').agg(
            {'order_id': 'count',
             'total_cost': lambda x: pd.to_numeric(x, errors='coerce').sum()}
        ).reset_index()
        monthly_stats.columns    = ['month', 'orders', 'revenue']
        monthly_stats['month_name'] = monthly_stats['month'].apply(lambda x: x.strftime('%B %Y'))
        monthly_stats = monthly_stats.sort_values('month', ascending=False).head(12)
        monthly_data  = monthly_stats.to_dict('records')

    data = {
        'total_orders':   len(df),
        'total_revenue':  total_revenue,
        'avg_cost':       avg_cost,
        'status_counts':  status_counts,
        'payment_counts': payment_counts,
    }

    return render_template('reports.html',
        data=data, monthly_data=monthly_data,
        company=app.config['COMPANY_INFO'])


# ══════════════════════════════════════════════════════════════════════════
# API — CLIENT AUTOCOMPLETE
# ══════════════════════════════════════════════════════════════════════════

@app.route('/api/clients/search', methods=['GET'])
@login_required
def search_clients():
    """
    Search existing clients by name for autocomplete in new order form.
    Returns top 10 matches with name, phone, and email.
    """
    try:
        query = request.args.get('q', '').strip().lower()
        if not query or len(query) < 2:
            return jsonify([])

        df = crm.list_orders_df()
        if df.empty or 'client_name' not in df.columns:
            return jsonify([])

        clients     = []
        seen_phones = set()

        for _, row in df.iterrows():
            name  = str(row.get('client_name', '')).strip()
            phone = str(row.get('client_phone', '')).strip()
            email = str(row.get('client_email', '')).strip()

            if not name or phone in seen_phones:
                continue
            if query in name.lower():
                clients.append({'name': name, 'phone': phone, 'email': email})
                seen_phones.add(phone)

        return jsonify(sorted(clients, key=lambda x: x['name'])[:10])

    except Exception as e:
        logging.error(f"search_clients error: {e}")
        return jsonify([])


# ══════════════════════════════════════════════════════════════════════════
# API — OCR LABEL SCANNER
# ══════════════════════════════════════════════════════════════════════════

UPLOAD_FOLDER      = 'temp_uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'heic', 'webp'}
Path(UPLOAD_FOLDER).mkdir(parents=True, exist_ok=True)

def _allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Try to load OCR service (requires Google Cloud Vision credentials)
try:
    from ocr_service import PrinterLabelOCR
    ocr_service   = PrinterLabelOCR()
    OCR_AVAILABLE = True
except ImportError:
    ocr_service   = None
    OCR_AVAILABLE = False
    logging.warning("OCR service not available — google-cloud-vision may not be installed")


@app.route('/api/scan-label', methods=['POST'])
@login_required
def scan_label():
    """
    OCR endpoint: accepts an image of a device label,
    returns extracted brand, model, and serial number.
    Requires Google Cloud Vision API credentials.
    """
    try:
        if not OCR_AVAILABLE or ocr_service is None:
            return jsonify({'success': False, 'error': 'OCR service not available'}), 500

        if 'image' not in request.files:
            return jsonify({'success': False, 'error': 'No image file provided'}), 400

        file = request.files['image']
        if not file.filename or not _allowed_file(file.filename):
            return jsonify({'success': False, 'error': 'Invalid file type'}), 400

        filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{secure_filename(file.filename)}"
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        file.save(filepath)

        result = ocr_service.process_image(filepath)

        try:
            os.remove(filepath)
        except Exception:
            pass

        return jsonify(result)

    except Exception as e:
        logging.error(f"scan_label error: {e}
{traceback.format_exc()}")
        return jsonify({'success': False, 'error': str(e)}), 500


# ══════════════════════════════════════════════════════════════════════════
# ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════

if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0')
