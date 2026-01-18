# ================================
# Standard Library Imports
# ================================
import os
import csv
import uuid
import shutil
import zipfile
import secrets
import random
import string
from io import StringIO
from datetime import datetime, timedelta, timezone
from dateutil.relativedelta import relativedelta
from functools import wraps
from urllib.parse import urlparse

# ================================
# Flask & Extensions
# ================================
from flask import (
    current_app as app,
    current_app,
    url_for,
    redirect,
    jsonify,
    request,
    send_from_directory,
    Response,
    session,
    make_response
)
from flask_login import (
    LoginManager,
    login_required,
    logout_user,
    current_user,
    UserMixin,
    login_user
)
from flask_mail import Mail, Message
from flask_wtf import CSRFProtect
from flask_wtf.csrf import generate_csrf

# ================================
# Third-Party Libraries
# ================================
from authlib.integrations.flask_client import OAuth
from sqlalchemy import func, and_, text, or_
from werkzeug.utils import secure_filename
from werkzeug.exceptions import HTTPException
from bs4 import BeautifulSoup, Tag
# import razorpay

# ================================
# Application-Specific Imports
# ================================
from application.config import LocalDevelopmentConfig as LDC
from application.api_exceptions import *
from application.database import db
from application.models import *
