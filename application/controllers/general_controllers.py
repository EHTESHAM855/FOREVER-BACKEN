from .imports import *




# ------------------------------------------------------------------
# Required App Resources & Functions
# ------------------------------------------------------------------

# ------------------ Google OAuth Setup ----------------------------
oauth = OAuth(app)
google = oauth.register(
    name='google',
    client_id=LDC.GOOGLE_CLIENT_ID,
    client_secret=LDC.GOOGLE_CLIENT_SECRET,
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
    client_kwargs={
        'scope': 'openid email profile'
    }
)

# ------------------ CSRF Protection -------------------------------
csrf = CSRFProtect(app)
# ------------------ Mail Sender -------------------------------
mail = Mail(app)

@app.route('/api/csrf-token', methods=['GET'])
def get_csrf_token():
    """Returns a CSRF token and sets it as a secure cookie."""
    token = generate_csrf()
    response = jsonify({'csrfToken': token})
    response.set_cookie('X-CSRFToken', token, samesite='Lax', secure=True)
    return response


# ------------------ Login Manager Setup ---------------------------
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'


class UnifiedUser(UserMixin):
    """Unified user object for both User and Admin."""

    def __init__(self, user_id, email, first_name, role):
        self.id = user_id
        self.email = email
        self.first_name = first_name
        self.role = role

# ------------------ Custom Role-Based Decorators ------------------


def admin_required(f):
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if current_user.role != 'admin':
            return jsonify({'error': 'Admin access required', 'redirect': '/admin/login'}), 403
        return f(*args, **kwargs)
    return decorated_function


def user_login_required(f):
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if current_user.role != 'user':
            return jsonify({'error': 'User access required', 'redirect': '/login'}), 403
        return f(*args, **kwargs)
    return decorated_function

# ------------------ User Loader ------------------


@login_manager.user_loader
def load_user(user_id):
    """Loads a user from session ID."""
    try:
        prefix, real_id = user_id.split("-")
        real_id = int(real_id)
        if prefix == "user":
            user = User.query.get(real_id)
            if user:
                return UnifiedUser(user_id=user_id, email=user.email,
                                   first_name=user.first_name, role='user')
        elif prefix == "admin":
            admin = Admin.query.get(real_id)
            if admin:
                return UnifiedUser(user_id=user_id, email=admin.email,
                                   first_name=admin.first_name, role='admin')
    except Exception:
        return None
    return None

def get_real_user_id():
    """Helper to extract real integer user id from current_user.id string."""
    if isinstance(current_user.id, str) and "-" in current_user.id:
        return int(current_user.id.split("-")[1])
    return int(current_user.id)

# ------------------ Unauthorized Access Handler ------------------


@login_manager.unauthorized_handler
def unauthorized():
    return jsonify({"error": "Unauthorized"}), 401

# ------------------ Logout Route ------------------


@app.route('/api/logout', methods=['GET'])
@login_required
def logout():
    """Logs out the current user."""
    logout_user()
    return jsonify({"message": "Logged out"})

# ------------------ Session Check Route ------------------
# ----------User Session Check----------------


@app.route('/api/check-session', methods=['GET'])
def check_session():
    """Verifies active session."""
    if current_user.is_authenticated and current_user.role == 'user':
        return jsonify({'logged_in': True, 'username': current_user.first_name}), 200
    return jsonify({'logged_in': False}), 401

# ----------Admin Session Check----------------


@app.route('/api/check-admin-session', methods=['GET'])
def check_admin_session():
    if current_user.is_authenticated and current_user.role == 'admin':
        admin_id = get_real_user_id()
        admin = Admin.query.get(admin_id)
        return jsonify({'logged_in': True, 'username': admin.username, 'isRootAdmin': admin.is_root_admin}), 200
    return jsonify({'logged_in': False}), 401

# ------------------ Static File Route ------------------


@app.route('/static/wedding_templates/<path:filename>')
def custom_static(filename):
    """Serves uploaded wedding template files."""
    return send_from_directory(LDC.TEMPLATE_UPLOAD_FOLDER, filename)

# ------------------ File Upload Utilities ------------------


def allowed_file(filename):
    """Checks if uploaded file has an allowed extension."""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in LDC.ALLOWED_EXTENSIONS


def sanitize_name(name):
    """Sanitizes a string by removing special characters and spaces."""
    return ''.join(c if c.isalnum() else '_' for c in name).strip('_')


# --------------------Time Humaniser -------------------------
def humanize_timedelta(td):
    days = td.days
    seconds = td.seconds
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    seconds = seconds % 60

    parts = []
    if days: parts.append(f"{days}d")
    if hours: parts.append(f"{hours}h")
    if minutes: parts.append(f"{minutes}m")
    if seconds : parts.append(f"{seconds}s")
    return ' '.join(parts)


# ------------------------------------------
# Razorpay Integration
# ------------------------------------------

# razorpay_client = razorpay.Client(
#     auth=(LDC.RAZORPAY_KEY_ID, LDC.RAZORPAY_KEY_SECRET)
# )


# @app.route('/api/create-order', methods=['POST'])
# def create_order():
#     data = request.get_json()
#     amount = data.get('amount')
#     name = data.get('name')
#     type_ = data.get('type')
#     user_id = get_real_user_id()

#     if not amount:
#         return jsonify({'error': 'Amount required'}), 400
#     if type_ != 'Extension':
#         if  PublishedTemplate.query.filter_by(user_id=user_id, name=name).first():
#             raise subscriptionException(1, 409)

#     try:
#         receipt_id = ''.join(random.choices(
#             string.ascii_uppercase + string.digits, k=10))
#         order = razorpay_client.order.create({
#             "amount": int(amount),
#             "currency": "INR",
#             "receipt": receipt_id,
#             "payment_capture": 1
#         })

#         return jsonify({
#             "order_id": order["id"],
#             "amount": order["amount"],
#             "currency": order["currency"]
#         }), 200

#     except Exception as e:
#         return jsonify({"error": str(e)}), 500


# @app.route('/api/verify-payments', methods=['POST'])
# def verify_payment():
#     data = request.get_json()
#     required_fields = ['razorpay_order_id',
#                        'razorpay_payment_id', 'razorpay_signature']

#     if not all(field in data for field in required_fields):
#         return jsonify({'error': 'Missing required Razorpay payment data'}), 400

#     try:
#         razorpay_client.utility.verify_payment_signature({
#             "razorpay_order_id": data["razorpay_order_id"],
#             "razorpay_payment_id": data["razorpay_payment_id"],
#             "razorpay_signature": data["razorpay_signature"]
#         })

#         return jsonify({"status": "Payment verified"}), 200

#     except razorpay.errors.SignatureVerificationError:
#         return jsonify({"error": "Payment verification failed"}), 400


# ------------------------------------------
# Google Login Integration
# ------------------------------------------

@app.route('/google-login')
def google_login():
    redirect_uri = url_for('google_callback', _external=True)
    return google.authorize_redirect(redirect_uri)


@app.route('/google/callback')
def google_callback():
    try:
        token = google.authorize_access_token()
        user_info = google.get(
            'https://openidconnect.googleapis.com/v1/userinfo').json()
    except Exception as e:
        return f"Google login failed: {str(e)}", 400

    email = user_info.get('email')
    username = user_info.get('email')
    first_name = user_info.get('given_name', '')
    last_name = user_info.get('family_name', '')

    if not email:
        return "Email not available from Google", 400

    user = User.query.filter_by(email=email).first()

    if not user:
        user = User(
            first_name=first_name,
            last_name=last_name,
            email=email,
            username=username,
            password_hash='',
            is_oauth=True,
            verified=True
        )
        db.session.add(user)
        db.session.commit()
        now = datetime.now(timezone.utc)
        formatted = now.strftime("%d-%B-%Y, %I:%M %p")
        alert1 = Alerts(user_id=user.id, message=f"You have successfully registered on: {formatted}")
        alert2 = Alerts(
            user_id=user.id,
            message="To begin: Go to the Templates section from the menu, select one, and start editing!"
        )

        db.session.add_all([alert1, alert2])
        db.session.commit()

    user_ = UnifiedUser(
        user_id=f"user-{user.id}",
        email=user.email,
        first_name=user.first_name,
        role='user'
    )
    if user.status!='active':
        return redirect(f"{LDC.FRONT_END_BASE}/login?error=Your%20account%20is%20blocked,%20Contact%20us%20if%20you%20think%20something's%20wrong..")
    login_user(user_)

    return redirect(f"{LDC.FRONT_END_BASE}/dashboard")







# ============================ PUBLIC ENDPOINTS ============================

# Page Feed (User Page Visit Tracking)
@app.route('/api/page_feed/<string:username>/<string:name>', methods=['GET'])
def page_feed(username, name):
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'error': 'User not found'}), 404

    page = PublishedTemplate.query.filter_by(user_id=user.id, name=name).first()
    if not page or not page.path:
        return jsonify({'error': 'Page not found'}), 404

    # Track page visit
    visit = PageVisit(
        page_id=page.id,
        user_id=user.id,
        user_agent=request.headers.get('User-Agent'),
        ip_address=request.remote_addr
    )
    db.session.add(visit)
    db.session.commit()

    # Check expiration
    if page.enddate and datetime.now(timezone.utc).date() > page.enddate:
        return jsonify({'error': 'Page has expired'}), 400

    return jsonify({'path': page.path, 'status': page.status}), 200


# Template Preview (HTML Serving)
@app.route('/preview/<template_name>')
def preview_template(template_name):
    template_path = os.path.join(LDC.TEMPLATE_UPLOAD_FOLDER, template_name, template_name)
    return send_from_directory(template_path, 'index.html')


# Get All Templates
@app.route('/template_data')
def template_data():
    try:
        templates = Template.query.all()
        return jsonify([
            {
                "id": t.id,
                "name": t.name,
                "image_url": t.image_url,
                "description": t.description,
                "page_type": t.page_type,
                "category": t.category,
                "collection": t.collection,
                "swatchColor": t.swatchColor,
                "price": t.price
            } for t in templates
        ]), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# Get Single Template by ID
@app.route('/template/<int:template_id>')
def get_template(template_id):
    template = Template.query.get_or_404(template_id)
    return jsonify({
        'id': template.id,
        'name': template.name,
        'image_url': template.image_url,
        'description': template.description,
        'page_type': template.page_type,
        'category': template.category,
        'collection': template.collection,
        'swatchColor': template.swatchColor,
        'price': template.price,
        'category_id': template.category_id,
        'collection_id': template.collection_id,
    })


# Filter Templates by Collection
@app.route('/templates/collection/<int:collection_id>')
def get_by_collection(collection_id):
    templates = Template.query.filter_by(collection_id=collection_id).all()
    return jsonify([
        {
            'id': t.id,
            'name': t.name,
            'image_url': t.image_url,
            'description': t.description
        } for t in templates
    ])


# Filter Templates by Category
@app.route('/templates/category/<int:category_id>')
def get_by_category(category_id):
    templates = Template.query.filter_by(category_id=category_id).all()
    return jsonify([
        {
            'id': t.id,
            'name': t.name,
            'image_url': t.image_url,
            'description': t.description
        } for t in templates
    ])


# Visit Tracking (General Site Pages)
@app.route('/api/track-visit', methods=['POST'])
def track_visit():
    data = request.get_json()
    visit = SiteVisit(
        page=data.get('page', 'unknown'),
        visit_time=datetime.now(timezone.utc),
        user_agent=request.headers.get('User-Agent'),
        ip_address=request.remote_addr
    )
    db.session.add(visit)
    db.session.commit()
    return jsonify({'status': 'success'}), 200


# Submit a Report
@app.route('/api/report', methods=['POST'])
def submit_report():
    data = request.json
    subject, description = data.get('subject'), data.get('description')

    if not subject or not description:
        return jsonify({"error": "Subject and description are required."}), 400

    report = Report(
        subject=subject,
        description=description,
        user_id=get_real_user_id() if current_user.is_authenticated else None
    )
    db.session.add(report)
    db.session.commit()
    return jsonify({"message": "Report submitted successfully."}), 201


# Contact Form Submission
@app.route('/api/contact', methods=['POST'])
def contact():
    data = request.json
    name, email, message = data.get('name'), data.get('email'), data.get('message')

    if not name or not email or not message:
        return jsonify({"error": "Name, email, and message are required."}), 400

    contact = Contact(name=name, email=email, message=message)
    db.session.add(contact)
    db.session.commit()
    return jsonify({"message": "Contact form submitted successfully."}), 201


# Get Categories, Collections, Colors for Filters
@app.route('/api/filter-list', methods=['GET'])
def get_filter_items():
    categories = TemplateCategory.query.all()
    collections = TemplateCollection.query.all()
    templates = Template.query.all()

    return jsonify({
        "category": [c.category for c in categories],
        "collection": [col.collection for col in collections],
        "color": list({t.swatchColor for t in templates})
    }), 200


# ============================ AUTH ROUTES ============================

@app.route("/api/login", methods=["POST"])
def user_login():
    data = request.get_json()
    if not data or 'user_email' not in data or 'user_password' not in data:
        raise loginException(2, 401)

    email = data['user_email']
    password = data['user_password']

    user = User.query.filter_by(email=email).first() or User.query.filter_by(username=email).first()
    if not user:
        raise loginException(3, 404)
    if user.is_oauth:
        raise loginException(4, 403)
    if not user.check_password(password):
        raise loginException(5, 401)
    if user.status != 'active':
        raise loginException(6, 403)

    login_user(UnifiedUser(user_id=f"user-{user.id}", email=user.email, first_name=user.first_name, role='user'))
    session.permanent = False

    return jsonify({
        'message': 'Logged in',
        'user_id': current_user.id,
        'email': current_user.email
    }), 200


@app.route('/api/admin/login', methods=['POST'])
def admin_login():
    data = request.json
    email, password = data.get('email'), data.get('password')

    if not email or not password:
        return jsonify({"message": "Username and password required"}), 400

    admin = Admin.query.filter_by(email=email).first()
    if admin and admin.check_password(password):
        login_user(UnifiedUser(user_id=f"admin-{admin.id}", email=admin.email, first_name=admin.first_name, role='admin'))
        session.permanent = False
        return jsonify({"message": "Admin login successful", "user": {"username": admin.username}}), 200

    return jsonify({"message": "Invalid admin credentials"}), 401


# ============================ EMAIL UTIL ============================

def send_verification_email(user):
    token = secrets.token_urlsafe(32)
    user.verification_token = token
    user.verification_expiry = datetime.now(timezone.utc) + timedelta(hours=24)
    db.session.commit()

    verify_url = url_for('verify_email_token', token=token, _external=True)
    subject = "Verify your email"
    body = f"Hi {user.first_name},\n\nClick the link below to verify your email:\n{verify_url}\n\nThis link will expire in 24 hours."

    mail.send(Message(subject=subject, recipients=[user.email], body=body))