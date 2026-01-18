from .imports import *
from .general_controllers import *
from ..api_exceptions import *

# ------------------------------------------
#           User Registration
# ------------------------------------------

@app.route('/api/user/register', methods=['POST'])
def register_user():
    data = request.get_json()

    # Validate required fields
    required_fields = ['user_f_name', 'user_l_name', 'user_email', 'user_password', 'username']
    for field in required_fields:
        if field not in data:
            raise userException(2, 401)

    # Check for existing user by email or username
    if User.query.filter_by(email=data['user_email']).first():
        raise userException(1, 409)
    if User.query.filter_by(username=data['username']).first():
        raise userException(3, 409)

    # Create new user
    user = User(
        username=data['username'],
        email=data['user_email'],
        first_name=data['user_f_name'],
        last_name=data['user_l_name']
    )
    send_verification_email(user)
    user.set_password(data['user_password'])

    db.session.add(user)
    db.session.commit()

    # Add welcome alerts
    now = datetime.now(timezone.utc)
    formatted = now.strftime("%d-%B-%Y, %I:%M %p")
    alert1 = Alerts(user_id=user.id, message=f"You have successfully registered on: {formatted}")
    alert2 = Alerts(
        user_id=user.id,
        message="To begin: Go to the Templates section from the menu, select one, and start editing!"
    )

    db.session.add_all([alert1, alert2])
    db.session.commit()

    return jsonify(message="Registration successful"), 201

# ------------------------------------------
#           Email Verification
# ------------------------------------------

@app.route('/verify-email/<token>')
def verify_email_token(token):
    user = User.query.filter_by(verification_token=token).first()

    if not user or user.verification_expiry < datetime.utcnow():
        return jsonify({'message': 'Invalid or expired token'}), 400

    user.verified = True
    user.verification_token = None
    user.verification_expiry = None
    db.session.commit()

    return redirect(f'{LDC.FRONT_END_BASE}/login?verified=1')

@app.route('/api/resend-verification', methods=['POST'])
@login_required
def resend_verification():
    real_id =get_real_user_id()
    user = User.query.get(real_id)

    if user.verified:
        return jsonify({'message': 'Already verified'}), 200

    send_verification_email(user)
    return jsonify({'message': 'Verification email sent again.'}), 200

# ------------------------------------------
#       Get Dashboard Data (Logged In)
# ------------------------------------------

@app.route('/api/user/me')
@user_login_required
def get_user_dashboard_data():
    real_id = get_real_user_id()
    user = User.query.get(real_id)

    templates = EditedTemplate.query.filter_by(user_id=real_id).all()
    tec = len(templates)
    tpc = PublishedTemplate.query.filter_by(user_id=real_id).count()
    visitors_count = PageVisit.query.filter_by(user_id=real_id).count()

    total_spent = db.session.query(
        func.coalesce(func.sum(PublishedTemplate.totalprice), 0)
    ).filter_by(user_id=real_id).scalar()

    return jsonify({
        "user": {
            "id": user.id,
            "username": user.username,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "email": user.email,
            "registered_on": user.registered_on.strftime('%Y-%m-%d'),
            "templates_edit_count": tec,
            "templates_published_count": tpc,
            "total_spent": total_spent,
            "visitors_count": visitors_count,
            "is_oauth": user.is_oauth,
            "verified": user.verified
        },
        "templates": [{
            "id": t.id,
            "template_id": t.id,
            "name": t.Template.name,
            "template_body": t.template_body,
            "image_url": t.Template.image_url,
        } for t in templates]
    }), 200

# ------------------------------------------
#           Get Published Pages
# ------------------------------------------

@app.route('/api/page', methods=['GET'])
@login_required
def get_user_pages():
    user_id = get_real_user_id()
    pages = PublishedTemplate.query.filter_by(user_id=user_id).all()

    return jsonify([{
        "id": page.id,
        "name": page.name
    } for page in pages]), 200

# ------------------------------------------
#     Visit Analytics (Day/Month/Year)
# ------------------------------------------

@app.route('/api/visit-analytics', methods=['GET'])
def get_user_template_analytics():
    user_id = get_real_user_id()
    template_id = request.args.get('template_id')
    range_type = request.args.get('range', 'day')

    if not template_id:
        return jsonify({'error': 'Template ID is required'}), 400

    base_query = db.session.query(PageVisit).filter(
        PageVisit.page_id == template_id,
        PageVisit.user_id == user_id
    )

    data = []

    if range_type == 'day':
        today = datetime.now(timezone.utc).date()
        last_7_days = [(today - timedelta(days=i)) for i in range(6, -1, -1)]

        results = db.session.query(
            func.date(PageVisit.visit_time).label('period'),
            func.count().label('count')
        ).filter(
            PageVisit.page_id == template_id,
            PageVisit.user_id == user_id,
            func.date(PageVisit.visit_time) >= last_7_days[0]
        ).group_by(func.date(PageVisit.visit_time)).all()

        visit_dict = {row.period: row.count for row in results}
        data = [{'period': day.strftime('%Y-%m-%d'), 'count': visit_dict.get(day, 0)} for day in last_7_days]

    elif range_type == 'month':
        today = datetime.now(timezone.utc)
        first_day = today.replace(day=1)
        days_in_month = (today - first_day).days + 1
        days = [(first_day + timedelta(days=i)).strftime('%Y-%m-%d') for i in range(days_in_month)]

        results = db.session.query(
            func.date_format(PageVisit.visit_time, '%Y-%m-%d').label('period'),
            func.count().label('count')
        ).filter(
            PageVisit.page_id == template_id,
            PageVisit.user_id == user_id,
            PageVisit.visit_time >= first_day,
            PageVisit.visit_time <= today
        ).group_by(func.date_format(PageVisit.visit_time, '%Y-%m-%d')).all()

        visit_dict = {row.period: row.count for row in results}
        data = [{'period': day, 'count': visit_dict.get(day, 0)} for day in days]

    elif range_type == 'year':
        today = datetime.now(timezone.utc)
        months = [(today - relativedelta(months=i)).strftime('%Y-%m') for i in reversed(range(12))]

        results = db.session.query(
            func.date_format(PageVisit.visit_time, '%Y-%m').label('period'),
            func.count().label('count')
        ).filter(
            PageVisit.page_id == template_id,
            PageVisit.user_id == user_id,
            func.date_format(PageVisit.visit_time, '%Y-%m').in_(months)
        ).group_by(func.date_format(PageVisit.visit_time, '%Y-%m')).all()

        visit_dict = {row.period: row.count for row in results}
        data = [{'period': month, 'count': visit_dict.get(month, 0)} for month in months]

    return jsonify({"data": data}), 200







@app.route('/api/edited_template_data/<int:edited_template_id>', methods=['GET'])
@user_login_required
def get_edited_template_data(edited_template_id):
    edited_template = EditedTemplate.query.get_or_404(edited_template_id)
    return jsonify({
        'id': edited_template.id,
        'user_id': edited_template.user_id,
        'username': edited_template.User.username,
        'template_name': edited_template.Template.name,
        'image': edited_template.Template.image_url,
        'price': edited_template.Template.price
    })


@app.route('/api/editedTemplates/<int:template_id>', methods=['GET'])
@user_login_required
def get_edited_template(template_id):
    real_id = get_real_user_id()
    edited_template = EditedTemplate.query.filter_by(id=template_id, user_id=real_id).first()
    if not edited_template:
        return jsonify({'error': 'Template not found'}), 404
    return jsonify({'html_content': edited_template.template_body})


@app.route("/api/templates/<int:template_id>/delete", methods=["DELETE"])
@user_login_required
def delete_edited_template(template_id):
    edited_template = EditedTemplate.query.get(template_id)
    if edited_template:
        db.session.delete(edited_template)
        db.session.commit()
        return jsonify({"message": "The template was deleted Successfully"}), 200
    return jsonify({"message": "Template not Found!!"}), 404


@app.route('/api/published-templates', methods=['GET'])
@user_login_required
def get_published_templates():
    real_id = get_real_user_id()
    published_templates = PublishedTemplate.query.filter_by(user_id=real_id).all()
    if not published_templates:
        return jsonify({'error': 'No published templates found'}), 404

    result = []
    for template in published_templates:
        visitors_count = db.session.query(PageVisit).filter(
            and_(
                PageVisit.page_id == template.id,
                PageVisit.user_id == real_id
            )
        ).count()

        result.append({
            'user': template.User.username,
            'id': template.id,
            'name': template.name,
            'startdate': template.startdate.isoformat(),
            'enddate': template.enddate.isoformat(),
            'price': template.totalprice,
            'status': template.status if template.enddate >= date.today() else 'expired',
            'image': template.Template.image_url if template.Template else None,
            'visitors_count': visitors_count
        })
    return jsonify(result), 200


@app.route('/api/published-templates/<int:publishedtemplate_id>', methods=['GET'])
@user_login_required
def get_published_template(publishedtemplate_id):
    published_template = PublishedTemplate.query.get_or_404(publishedtemplate_id)
    return jsonify({
        'user': published_template.User.first_name,
        'id': published_template.id,
        'name': published_template.name,
        'startdate': published_template.startdate.isoformat(),
        'enddate': published_template.enddate.isoformat(),
        'form_startdate': (published_template.enddate + timedelta(days=1)).isoformat(),
        'price': published_template.Template.price,
        'image': published_template.Template.image_url
    })


@app.route('/api/published-templates/<int:page_id>/<string:new_status>', methods=["PUT"])
def pause_page(page_id, new_status):
    page = PublishedTemplate.query.get(page_id)
    if page:
        page.status = new_status
        db.session.commit()
        return jsonify({"message": "Status Updated Successfully"}), 200
    return jsonify({"message": "Page Not Found"}), 404


@app.route("/api/published-templates/<string:page_id>", methods=["DELETE"])
def delete_page(page_id):
    page = PublishedTemplate.query.get(page_id)
    if page:
        relative_path = page.path.lstrip('/')
        basedir = os.path.abspath(os.path.dirname(__file__))
        file_full_path = os.path.join(basedir, relative_path)
        if os.path.exists(file_full_path):
            os.remove(file_full_path)
        db.session.delete(page)
        db.session.commit()

        return jsonify({"message": "Page Deleted Successfully"}), 200

    return jsonify({"message": "Page Not Found"}), 404



@app.route('/api/publish', methods=['POST'])
@user_login_required
def publish_page():
    try:
        data = request.get_json()
        user_id = get_real_user_id()

        # Required fields
        name = data.get('name')
        startdate_str = data.get('startDate')
        enddate_str = data.get('endDate')
        totalprice = int(data.get('totalPrice', 0))
        edited_template_id = int(data.get('templateId'))
        days = int(data.get('days', 0))

        if not all([name, startdate_str, enddate_str, edited_template_id, days]):
            return jsonify({'error': 'Missing required fields'}), 400

        # Duplicate name check
        if PublishedTemplate.query.filter_by(user_id=user_id, name=name).first():
            raise subscriptionException(1, 409)

        # Parse dates
        startdate = datetime.strptime(startdate_str, "%Y-%m-%d").date()
        enddate = datetime.strptime(enddate_str, "%Y-%m-%d").date()

        # Fetch the edited template
        template_body = EditedTemplate.query.get(edited_template_id)
        if not template_body:
            return jsonify({'error': 'Edited template not found'}), 404

        temp_body = template_body.template_body
        original_template_id = template_body.template_id 

        # Save PublishedTemplate
        new_published = PublishedTemplate(
            user_id=user_id,
            template_id=original_template_id,
            name=name,
            startdate=startdate,
            enddate=enddate,
            totalprice=totalprice,
            temp_body=temp_body
        )
        db.session.add(new_published)
        db.session.commit()  # to get new_published.id

        # Save HTML file
        publish_id = new_published.id
        filename = f"{user_id}_{name}_{publish_id}.html"
        safe_filename = filename.replace(" ", "_").replace("/", "_")
        folder_path = os.path.join(current_app.root_path, 'static', 'published_templates')
        os.makedirs(folder_path, exist_ok=True)
        full_path = os.path.join(folder_path, safe_filename)

        with open(full_path, 'w', encoding='utf-8') as f:
            f.write(temp_body)

        new_published.path = f"/static/published_templates/{safe_filename}"
        db.session.commit()

        # Create Order entry
        new_order = Order(
            name=name,
            start_date=startdate,
            end_date=enddate,
            days=days,
            total_price=totalprice,
            user_id=user_id,
            template_id=original_template_id,
            published_template_id=publish_id
        )
        db.session.add(new_order)
        db.session.commit()

        alert_msg = (
            f"Page Successfully Published!! Name: {name}, Start Date: {startdate}, "
            f"Unpublishing on: {enddate}, Total Cost: {totalprice}. "
            "You can check more details on 'Published Pages' Section"
        )
        alert = Alerts(user_id=user_id, message=alert_msg)
        db.session.add(alert)
        db.session.commit()

        return jsonify({'message': 'Template published and order created successfully!'}), 201

    except Exception as e:
        db.session.rollback()
        print("Error in /api/publish:", str(e))
        return jsonify({'error': str(e)}), 400



@app.route('/api/extend_timeline', methods=['POST'])
@user_login_required
def extend_timeline():
    """
    Extends the timeline of a published template and creates an extension order.
    Expects JSON payload with 'endDate', 'totalPrice', and 'templateId'.
    """
    try:
        data = request.get_json()

        enddate_str = data.get('endDate')  # New end date string (YYYY-MM-DD)
        additional_price = int(data.get('totalPrice', 0))  # Additional price for extension
        published_template_id = int(data.get('templateId'))  # ID of the published template

        # Validate required fields
        if not all([enddate_str, published_template_id]):
            return jsonify({'error': 'Missing required fields'}), 400

        # Convert string date to datetime.date object
        new_end_date = datetime.strptime(enddate_str, "%Y-%m-%d").date()

        # Retrieve the published template by ID
        template = PublishedTemplate.query.get(published_template_id)
        if not template:
            return jsonify({'error': 'Published template not found'}), 404

        # Update the published template's end date and total price
        template.enddate = new_end_date
        template.totalprice += additional_price

        # Find the existing order related to this published template
        order = Order.query.filter_by(published_template_id=published_template_id).first()
        if order:
            # Create a new order entry for the timeline extension
            new_order = Order(
                name=order.name,
                start_date=order.start_date,
                end_date=new_end_date,
                days=(new_end_date - order.end_date).days,
                total_price=additional_price,
                user_id=order.user_id,
                template_id=order.template_id,
                published_template_id=order.published_template_id,
                order_type='Extension'  # Mark as an extension order
            )
            db.session.add(new_order)
            db.session.commit()
        else:
            # Log a warning if no order found for the template
            print("Warning: No corresponding order found for published_template_id =", published_template_id)

        db.session.commit()

        # Create an alert for the user about the successful timeline extension
        Alert = Alerts(
            user_id=order.user_id,
            message=(
                f"Page Timeline Successfully Extended!! Name: {order.name}, "
                f"Start Date: {order.start_date}, Unpublishing on: {new_end_date}, "
                f"Total Cost: {additional_price}. You can check more details on 'Published Pages' Section"
            )
        )
        db.session.add(Alert)
        db.session.commit()

        return jsonify({'message': 'Timeline extended and order updated successfully'}), 200

    except Exception as e:
        # Rollback in case of errors to prevent partial commits
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@app.route('/api/alerts')
@login_required
def get_user_alerts():
    """
    Retrieves all alerts for the currently logged-in user, ordered by most recent.
    """
    real_id = get_real_user_id()
    user_alerts = Alerts.query.filter_by(user_id=real_id).order_by(Alerts.id.desc()).all()

    # Format alerts as a list of dictionaries
    alerts = [{
        "id": alert.id,
        "message": alert.message,
        "sender": alert.sender,
        "status": alert.status
    } for alert in user_alerts]

    return jsonify({"alerts": alerts})


@app.route('/api/alerts/<int:alert_id>/mark_read', methods=['POST'])
@login_required
def mark_alert_read(alert_id):
    """
    Marks a specific alert as read for the logged-in user.
    """
    real_id = get_real_user_id()
    alert = Alerts.query.filter_by(id=alert_id, user_id=real_id).first_or_404()

    alert.status = 'read'
    db.session.commit()

    return jsonify({'message': 'Marked as read'})


@app.route('/api/user/update', methods=['PUT'])
@user_login_required
def update_User():
    """
    Updates the current user's profile details.
    Expects JSON with 'username', 'first_name', 'last_name', and 'email'.
    Checks for username conflicts before updating.
    """
    data = request.get_json()
    user_id = get_real_user_id()
    user = User.query.get(user_id)

    if not user:
        response = jsonify(message="User Not Found")
        response.status_code = 404
        return response

    # Check if username is changed and if it already exists
    if not user.username == data['username']:
        if User.query.filter_by(username=data['username']).first():
            raise userException(3, 409)  # Username conflict

    # Update user fields if provided, else keep existing
    user.first_name = data.get('first_name', user.first_name)
    user.last_name = data.get('last_name', user.last_name)
    user.username = data.get('username', user.username)
    user.email = data.get('email', user.email)

    db.session.commit()

    # Add alert for successful update
    Alert = Alerts(user_id=user_id, message="User Details Successfully Updated.")
    db.session.add(Alert)
    db.session.commit()

    response = jsonify(success='User Updated')
    response.status_code = 201
    return response


@app.route('/api/user/change-password/<string:email>', methods=['POST'])
def update_password(email):
    """
    Updates the password for the user identified by email.
    Requires new password, confirmation, and verification code in JSON.
    Validates verification code and expiry before updating password.
    """
    data = request.get_json()

    new_password = data.get('new_password')
    confirm_password = data.get('confirm_password')
    verification_code = data.get('verification_code')

    # Validate required fields
    if not new_password or not confirm_password or not verification_code:
        return jsonify({"error": "All fields including verification code are required."}), 402

    # Check if passwords match
    if new_password != confirm_password:
        return jsonify({"error": "New passwords do not match."}), 405

    user = User.query.filter_by(email=email).first()

    # Validate verification code
    if user.password_change_code != verification_code:
        return jsonify({"error": "Invalid verification code."}), 401

    # Check if verification code is expired
    if user.password_change_code_expiry is None or user.password_change_code_expiry < datetime.utcnow():
        return jsonify({"error": "Verification code expired."}), 401

    # Update the password and clear verification code data
    user.set_password(new_password)
    user.password_change_code = None
    user.password_change_code_expiry = None
    db.session.commit()

    # Alert user about successful password change
    Alert = Alerts(user_id=user.id, message="Password Change Successful.")
    db.session.add(Alert)
    db.session.commit()

    return jsonify({"message": "Password updated successfully."}), 200


@app.route('/api/user/request-password-change-code/<string:email>', methods=['POST'])
def request_password_change_code(email):
    """
    Generates and emails a verification code to the user for password reset.
    The code is valid for 15 minutes.
    """
    # Generate random 8-digit code
    code = str(random.randint(10000000, 99999999))
    expiry = datetime.now(timezone.utc) + timedelta(minutes=15)

    user = User.query.filter_by(email=email).first()
    if not user:
        return jsonify({"message": "No Account Found with this email."}), 404

    # Prevent password reset for OAuth users
    if user.is_oauth:
        return jsonify({"message": "Your account is Google Login enabled, Login using your google account."}), 404

    # Save code and expiry to user record
    user.password_change_code = code
    user.password_change_code_expiry = expiry
    db.session.commit()

    # Send verification code email
    msg = Message(
        subject="Verification Code",
        recipients=[email],
        body=f"This is a test email sent from a Flask app. Your Verification Code is {code}"
    )
    mail.send(msg)

    return jsonify({"message": "Verification code sent to your email."}), 200


@app.route('/api/orders/me', methods=['GET'])
@login_required
def get_my_orders():
    """
    Retrieves all orders associated with the currently logged-in user,
    ordered by creation date descending.
    """
    user_id = get_real_user_id()
    user_orders = Order.query.filter_by(user_id=user_id).order_by(Order.created_at.desc()).all()
    return jsonify([order.to_dict() for order in user_orders]), 200


@app.route("/api/upload-image", methods=["POST"])
@user_login_required
def upload_image():
    """
    Handles image upload for the logged-in user.
    Limits total uploads to 50 images per user.
    Saves image with a unique filename and stores its path in the database.
    """
    user_id = get_real_user_id()

    # Check user's upload limit
    limit = Images.query.filter_by(user_id=user_id).count()
    if limit >= 50:
        return jsonify({"message": "You have uploaded maximum Images allowed, Delete previous images to upload more."}), 400

    # Check if image part is present
    if "Image" not in request.files:
        return jsonify({"message": "No image part"}), 400

    file = request.files["Image"]

    # Check if file is selected
    if file.filename == "":
        return jsonify({"message": "No selected file"}), 400

    # Validate file extension
    if not allowed_file(file.filename):
        return jsonify({"message": "File type not allowed"}), 400

    if file and allowed_file(file.filename):
        # Secure and create unique filename
        original_name = secure_filename(file.filename)
        name, ext = os.path.splitext(original_name)
        timestamp = datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')
        filename = f"{name}_{user_id}_{timestamp}{ext}"

        # Ensure upload folder exists and save file
        filepath = os.path.join(LDC.UPLOAD_FOLDER, filename)
        os.makedirs(LDC.UPLOAD_FOLDER, exist_ok=True)
        file.save(filepath)

        # Store relative URL in DB
        image_url = f"/static/uploads/{filename}"
        Image = Images(user_id=user_id, path=image_url)
        db.session.add(Image)
        db.session.commit()

        return jsonify({"url": image_url}), 200

    return jsonify({"message": "Some Error Occurred"}), 400


@app.route("/api/user/images", methods=["GET"])
@login_required
def get_user_images():
    """
    Retrieves all images uploaded by the logged-in user.
    Returns 404 if no images found.
    """
    user_id = get_real_user_id()
    images = Images.query.filter_by(user_id=user_id).all()

    if images:
        return jsonify([{"id": img.id, "path": img.path} for img in images]), 200
    else:
        return jsonify({"message": "No Images Uploaded Yet!!"}), 404


@app.route("/api/images/<int:image_id>", methods=["DELETE"])
@login_required
def delete_image(image_id):
    """
    Deletes an image by its ID if it belongs to the logged-in user.
    Removes file from the server and deletes DB record.
    """
    image = Images.query.get_or_404(image_id, description="Image not found")
    user_id = get_real_user_id()

    # Verify ownership before deletion
    if image.user_id != user_id:
        return jsonify({"error": "Unauthorized"}), 403

    # Get absolute path of the image file on the server
    absolute_path = os.path.join(current_app.root_path, image.path.lstrip("/"))

    # Delete file if exists
    if os.path.exists(absolute_path):
        os.remove(absolute_path)
    else:
        return jsonify({"message": "File not found on server"}), 404

    # Delete DB record
    db.session.delete(image)
    db.session.commit()

    return jsonify({"message": "Image deleted successfully"}), 200





# ================================
# API: Save Edited Template From Base Template
# ================================

@app.route('/api/templates/save', methods=['POST'])
@user_login_required
def save_template():
    """
    Save a new edited template instance based on an original template's structure,
    replacing editable sections with user-modified content.
    """
    try:
        data = request.json
        template_name = data.get('name')
        user_html = data.get('content')

        if not template_name or not user_html:
            return jsonify(error="Missing template name or content"), 400

        # Extract and validate user ID
        try:
            user_id = get_real_user_id()
        except Exception:
            return jsonify(error="Invalid user ID"), 400

        # Load original template
        template = Template.query.filter_by(name=template_name).first_or_404()
        original_soup = BeautifulSoup(template.template_full_html, 'html.parser')
        user_soup = BeautifulSoup(user_html, 'html.parser')

        # Helper to generate a consistent identifier for matching HTML tags
        def get_signature(tag):
            if not isinstance(tag, Tag):
                return None
            tag_id = tag.get('id', '')
            classes = "|".join(sorted(tag.get('class', [])))
            return f"{tag.name}|{tag_id}|{classes}"

        # Map of user edits for text and images
        user_editable_text = {
            get_signature(tag): tag.get_text()
            for tag in user_soup.find_all(attrs={"data-editable": "true"})
        }
        user_editable_images = {
            get_signature(tag): tag.get('src')
            for tag in user_soup.find_all(attrs={"data-editable-image": "true"})
        }

        # Apply text changes
        for tag in original_soup.find_all(attrs={"data-editable": "true"}):
            sig = get_signature(tag)
            if sig in user_editable_text:
                tag.string = user_editable_text[sig]

        # Apply image changes
        for tag in original_soup.find_all(attrs={"data-editable-image": "true"}):
            sig = get_signature(tag)
            if sig in user_editable_images:
                tag['src'] = user_editable_images[sig]

        # Save updated HTML to database
        edited = EditedTemplate(
            user_id=user_id,
            template_id=template.id,
            template_body=str(original_soup)
        )
        db.session.add(edited)

        # Notify user with an alert
        db.session.add(Alerts(
            user_id=user_id,
            message=f"You successfully edited and saved the template: {template_name}. You can publish it from My Edits."
        ))

        db.session.commit()
        return jsonify(success=True)

    except Exception as e:
        return jsonify(error=f"Unexpected error: {str(e)}"), 500





# ================================
# API: Save Changes to Existing Edited Templates
# ================================
@app.route('/api/edited_templates/save', methods=['POST'])
@user_login_required
def save_edited_template():
    """
    Update an existing EditedTemplate entry with new content while maintaining
    the original template structure.
    """
    try:
        data = request.json
        if not data or 'edited_template_id' not in data or 'content' not in data:
            return jsonify({"message": "Missing 'edited_template_id' or 'content'"}), 400

        template_id = data['edited_template_id']
        user_html = data['content']

        # Validate user ID
        try:
            user_id = get_real_user_id()
        except Exception:
            return jsonify({"message": "Invalid user ID format"}), 400

        template = EditedTemplate.query.get(template_id)
        if not template:
            return jsonify({"message": f"EditedTemplate with id {template_id} not found"}), 404
        if not template.Template or not template.Template.template_full_html:
            return jsonify({"message": "Original Template configuration missing"}), 500

        original_soup = BeautifulSoup(template.Template.template_full_html, 'html.parser')
        user_soup = BeautifulSoup(user_html, 'html.parser')

        # Signature generator
        def get_signature(tag):
            if not isinstance(tag, Tag):
                return None
            tag_id = tag.get('id', '')
            classes = "|".join(sorted(tag.get('class', [])))
            return f"{tag.name}|{tag_id}|{classes}"

        user_editable_text = {
            get_signature(tag): tag.get_text()
            for tag in user_soup.find_all(attrs={"data-editable": "true"})
        }
        user_editable_images = {
            get_signature(tag): tag.get('src')
            for tag in user_soup.find_all(attrs={"data-editable-image": "true"})
        }

        # Update content
        for tag in original_soup.find_all(attrs={"data-editable": "true"}):
            sig = get_signature(tag)
            if sig in user_editable_text:
                tag.string = user_editable_text[sig]

        for tag in original_soup.find_all(attrs={"data-editable-image": "true"}):
            sig = get_signature(tag)
            if sig in user_editable_images:
                tag['src'] = user_editable_images[sig]

        template.template_body = str(original_soup)
        db.session.commit()

        return jsonify(success=True)

    except Exception as e:
        return jsonify(success=False, error=str(e)), 500