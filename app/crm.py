# crm.py
# -*- coding: utf-8 -*-
"""
FluxCRM - Core CRM Logic
------------------------
Handles all data operations:
- Primary storage: local CSV file (fast, instant)
- Backup storage: Google Sheets (background sync, cloud backup)
- Auto-backup: timestamped CSV backups every 6 hours

Architecture:
    Write → CSV (instant) → Google Sheets (background thread)
    Read  → CSV only (fast)
"""

import json
import threading
import time
import traceback
from datetime import datetime
from pathlib import Path

import pandas as pd
from config import Config


class PrinterServiceCRM:
    """
    Core CRM class for managing service orders.

    Uses a local CSV file as the primary database for speed,
    with optional Google Sheets sync running in a background thread.
    """

    # CSV column definitions — order matters for new sheets
    COLUMNS = [
        'order_id', 'client_name', 'client_phone', 'client_email',
        'printers_json', 'issue_description', 'accessories', 'notes',
        'status', 'payment_status', 'technician',
        'repair_details', 'parts_used',
        'labor_cost', 'parts_cost', 'total_cost',
        'date_received', 'date_pickup_scheduled',
        'date_completed', 'date_picked_up',
        'created_at', 'updated_at',
    ]

    def __init__(self):
        # Primary data store — local CSV
        self.csv_file = Path('data/orders.csv')
        self.csv_file.parent.mkdir(parents=True, exist_ok=True)

        # Google Sheets backup (optional)
        self.use_sheets = Config.GOOGLE_SHEETS_ENABLED
        self.sheet      = None
        self.gc         = None
        self.sync_lock  = threading.Lock()

        # Start auto-backup every 6 hours
        self._start_auto_backup()

        # Connect to Google Sheets if enabled
        if self.use_sheets:
            self._connect_sheets()

    def _connect_sheets(self):
        """Attempt to connect to Google Sheets. Silently disables if unavailable."""
        try:
            from oauth2client.service_account import ServiceAccountCredentials
            import gspread

            scope = [
                'https://spreadsheets.google.com/feeds',
                'https://www.googleapis.com/auth/drive'
            ]
            creds = ServiceAccountCredentials.from_json_keyfile_name(
                Config.SERVICE_ACCOUNT_FILE, scope
            )
            self.gc    = gspread.authorize(creds)
            self.sheet = self.gc.open_by_key(
                Config.GOOGLE_SHEETS_SPREADSHEET_ID
            ).worksheet(Config.GOOGLE_SHEETS_WORKSHEET)
            print("✅ Google Sheets connected (background backup mode)")

        except Exception as e:
            print(f"⚠️ Google Sheets not available: {e}")
            self.use_sheets = False

    # ══════════════════════════════════════════════════════════════════════
    # DATA READ / WRITE
    # ══════════════════════════════════════════════════════════════════════

    def _read_df(self):
        """
        Read all orders from the local CSV file.
        Returns an empty DataFrame with correct columns if file doesn't exist.
        """
        if not self.csv_file.exists():
            print("📝 No CSV file found — starting fresh")
            return pd.DataFrame(columns=self.COLUMNS)

        try:
            df = pd.read_csv(self.csv_file, encoding='utf-8-sig')
            df = df.fillna('')

            # Ensure payment_status column exists (backwards compatibility)
            if 'payment_status' not in df.columns:
                df['payment_status'] = 'Unpaid'

            print(f"⚡ Read {len(df)} orders from CSV")
            return df

        except Exception as e:
            print(f"❌ Error reading CSV: {e}")
            traceback.print_exc()
            return pd.DataFrame(columns=self.COLUMNS)

    def _write_df(self, df):
        """
        Write DataFrame to CSV instantly, then sync to Google Sheets
        in a background thread (non-blocking).

        Safety check: refuses to write an empty DataFrame to prevent data loss.
        """
        if df is None or df.empty:
            print("⚠️ Refusing to write empty DataFrame — possible data loss prevented")
            return False

        try:
            df.to_csv(self.csv_file, index=False, encoding='utf-8-sig')
            print(f"⚡ Saved {len(df)} orders to CSV")

            # Background sync to Google Sheets
            if self.use_sheets:
                thread = threading.Thread(
                    target=self._sync_to_sheets_background,
                    args=(df.copy(),),
                    daemon=True
                )
                thread.start()

            return True

        except Exception as e:
            print(f"❌ Error writing CSV: {e}")
            traceback.print_exc()
            return False

    def _sync_to_sheets_background(self, df):
        """
        Sync the full DataFrame to Google Sheets.
        Runs in a background thread — does not block the main app.
        """
        try:
            with self.sync_lock:
                df_clean = df.fillna('').copy()
                for col in df_clean.columns:
                    df_clean[col] = df_clean[col].astype(str)

                headers     = df_clean.columns.tolist()
                values      = df_clean.values.tolist()
                data_to_write = [headers] + values

                if len(data_to_write) <= 1:
                    return

                self.sheet.clear()
                self.sheet.update(data_to_write)
                print(f"✅ Synced {len(values)} orders to Google Sheets")

        except Exception as e:
            print(f"⚠️ Google Sheets sync failed (non-critical): {e}")

    # ══════════════════════════════════════════════════════════════════════
    # AUTO BACKUP
    # ══════════════════════════════════════════════════════════════════════

    def _start_auto_backup(self, interval_hours=6):
        """Start a background thread that creates CSV backups every 6 hours."""
        try:
            from backup_manager import BackupManager
            self.backup = BackupManager()
            self.backup.start_auto_backup(interval_hours)
        except ImportError:
            print("⚠️ BackupManager not found — auto-backup disabled")
            self.backup = None

    # ══════════════════════════════════════════════════════════════════════
    # ORDER ID GENERATION
    # ══════════════════════════════════════════════════════════════════════

    def _generate_order_id(self):
        """
        Generate the next sequential order ID in format SRV-00001.
        Fills gaps in the sequence if orders have been deleted.
        """
        df = self._read_df()

        if df.empty or 'order_id' not in df.columns:
            return "SRV-00001"

        numbers = []
        for oid in df['order_id']:
            if isinstance(oid, str) and '-' in oid:
                try:
                    numbers.append(int(oid.split('-')[1]))
                except (ValueError, IndexError):
                    continue

        next_num = max(numbers) + 1 if numbers else 1
        return f"SRV-{next_num:05d}"

    # ══════════════════════════════════════════════════════════════════════
    # CRUD OPERATIONS
    # ══════════════════════════════════════════════════════════════════════

    def create_service_order(self, client_name, client_phone, client_email,
                              printers_list, issue_description, accessories,
                              notes, date_received, date_pickup_scheduled):
        """
        Create a new service order and save it to CSV.

        Args:
            client_name: Customer full name
            client_phone: Customer phone number
            client_email: Customer email (optional)
            printers_list: List of dicts [{brand, model, serial, warranty}]
            issue_description: Problem reported by the customer
            accessories: Items left with the device
            notes: Internal notes
            date_received: Date device was received (YYYY-MM-DD)
            date_pickup_scheduled: Estimated pickup date

        Returns:
            order_id (str) on success, None on failure
        """
        try:
            df       = self._read_df()
            order_id = self._generate_order_id()

            order_data = {
                'order_id':              order_id,
                'client_name':           client_name,
                'client_phone':          client_phone,
                'client_email':          client_email or '',
                'printers_json':         json.dumps(printers_list, ensure_ascii=False),
                'issue_description':     issue_description,
                'accessories':           accessories or '',
                'notes':                 notes or '',
                'status':                'Pending',
                'payment_status':        'Unpaid',
                'technician':            '',
                'repair_details':        '',
                'parts_used':            '',
                'labor_cost':            0,
                'parts_cost':            0,
                'total_cost':            0,
                'date_received':         date_received,
                'date_pickup_scheduled': date_pickup_scheduled or '',
                'date_completed':        '',
                'date_picked_up':        '',
                'created_at':            datetime.now().isoformat(),
                'updated_at':            datetime.now().isoformat(),
            }

            # Create DataFrame if empty, otherwise append
            if df.empty:
                df = pd.DataFrame(columns=list(order_data.keys()))

            df = pd.concat([df, pd.DataFrame([order_data])], ignore_index=True)
            print(f"✅ Created order {order_id}. Total: {len(df)}")

            return order_id if self._write_df(df) else None

        except Exception as e:
            print(f"❌ Error creating order: {e}")
            traceback.print_exc()
            return None

    def list_orders_df(self):
        """Return all orders as a DataFrame."""
        return self._read_df()

    def get_order(self, order_id):
        """
        Get a single order by ID.

        Returns:
            dict with order data, or None if not found
        """
        df    = self._read_df()
        order = df[df['order_id'] == order_id] if not df.empty else pd.DataFrame()
        return order.iloc[0].to_dict() if not order.empty else None

    def update_order(self, order_id, **kwargs):
        """
        Update one or more fields on an existing order.
        Automatically recalculates total_cost from labor_cost + parts_cost.

        Args:
            order_id: The order ID to update
            **kwargs: Field names and new values

        Returns:
            True on success, False on failure
        """
        df = self._read_df()

        if df.empty or 'order_id' not in df.columns:
            return False

        mask = df['order_id'] == order_id
        if not mask.any():
            return False

        kwargs['updated_at'] = datetime.now().isoformat()

        for key, value in kwargs.items():
            if key not in df.columns:
                df[key] = ''
            df.loc[mask, key] = value

        # Recalculate total cost
        if 'labor_cost' in df.columns and 'parts_cost' in df.columns:
            labor = pd.to_numeric(df.loc[mask, 'labor_cost'], errors='coerce').fillna(0)
            parts = pd.to_numeric(df.loc[mask, 'parts_cost'], errors='coerce').fillna(0)
            df.loc[mask, 'total_cost'] = labor + parts

        print(f"✅ Updated order {order_id}")
        return self._write_df(df)

    def delete_order(self, order_id):
        """
        Delete an order by ID.
        Safety check: refuses to delete if it would result in an empty database
        (protects against accidental mass deletion).

        Returns:
            True on success, False on failure
        """
        df = self._read_df()

        if df.empty or 'order_id' not in df.columns:
            return False

        initial_count = len(df)
        df = df[df['order_id'] != order_id]

        # Safety: don't wipe entire database
        if len(df) == 0 and initial_count > 1:
            print("⚠️ Refusing to delete all orders — safety check triggered")
            return False

        print(f"🗑️ Deleted {order_id}. Orders: {initial_count} → {len(df)}")
        return self._write_df(df)

    # ══════════════════════════════════════════════════════════════════════
    # HELPERS
    # ══════════════════════════════════════════════════════════════════════

    def load_printers_from_order(self, order_data):
        """
        Parse the printers_json field from an order dict.

        Returns:
            list of dicts [{brand, model, serial, warranty}]
        """
        printers_json = order_data.get('printers_json', '[]')
        if isinstance(printers_json, str):
            try:
                return json.loads(printers_json)
            except (json.JSONDecodeError, TypeError):
                return []
        return printers_json if isinstance(printers_json, list) else []

    def get_statistics(self):
        """
        Get high-level order statistics.

        Returns:
            dict with total_orders, pending, in_progress, completed, total_revenue
        """
        df = self._read_df()

        if df.empty:
            return {
                'total_orders': 0, 'pending': 0,
                'in_progress': 0, 'completed': 0,
                'total_revenue': 0
            }

        return {
            'total_orders':  len(df),
            'pending':       int((df['status'] == 'Pending').sum())     if 'status' in df.columns else 0,
            'in_progress':   int((df['status'] == 'In Progress').sum()) if 'status' in df.columns else 0,
            'completed':     int((df['status'] == 'Completed').sum())   if 'status' in df.columns else 0,
            'total_revenue': pd.to_numeric(df['total_cost'], errors='coerce').sum() if 'total_cost' in df.columns else 0,
        }

    def force_sync_to_sheets(self):
        """Force an immediate synchronization to Google Sheets (for manual use)."""
        if not self.use_sheets:
            print("⚠️ Google Sheets not enabled")
            return False
        df = self._read_df()
        if df.empty:
            return False
        self._sync_to_sheets_background(df)
        return True
