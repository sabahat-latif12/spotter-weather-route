import os
import sys
from pathlib import Path

# Hosts that start this file from the repo root (Vercel) need backend/ on the path.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
application = get_wsgi_application()
