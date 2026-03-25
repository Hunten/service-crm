# passenger_wsgi.py
"""
Passenger WSGI Entry Point
--------------------------
Used by cPanel/Passenger to serve the Flask application.
Automatically loads environment variables from .env file.
"""

import sys
import os
from pathlib import Path

# Load environment variables from .env file if it exists
_env_file = Path(os.path.dirname(__file__)) / '.env'
if _env_file.exists():
    with open(_env_file, encoding='utf-8') as _f:
        for _line in _f:
            _line = _line.strip()
            if _line and not _line.startswith('#') and '=' in _line:
                _key, _, _value = _line.partition('=')
                os.environ.setdefault(_key.strip(), _value.strip())

# Add the app directory to Python path
sys.path.insert(0, os.path.dirname(__file__))

# Import Flask app as WSGI application
from app import app as application
