# ================================
# Application Initialization
# ================================

from .imports import *
from .general_controllers import *

# Create root admin if not present
if not Admin.query.first():
    password = 'Admin@123'
    admin = Admin(
        username='Admin',
        email='admin@forever.com',
        first_name='Admin_first_name',
        last_name='Admin_last_name',
        is_root_admin=True
    )
    admin.set_password(password)
    db.session.add(admin)
    db.session.commit()


# ================================
# Template Management Functions
# ================================

def is_external_url(url):
    """Check if the URL is an external resource or a data URI."""
    parsed = urlparse(url)
    return parsed.scheme in ('http', 'https', 'data') or bool(parsed.netloc)


def generate_template_with_updated_links(
    template_path,
    template_name,
    thumbnail_path,
    description,
    page_type,
    category,
    swatchColor,
    collection,
    price,
    category_id,
    collection_id
):
    """
    Processes a new uploaded template:
    - Updates asset links
    - Wraps content in editor div
    - Saves metadata to DB
    """
    index_file = os.path.join(template_path, template_name, 'index.html')
    try:
        with open(index_file, 'r', encoding='utf-8') as f:
            soup = BeautifulSoup(f, 'html.parser')

        # Update asset paths for all relevant static tags
        static_tags = ['link', 'script', 'img', 'video', 'audio', 'source', 'track']
        for tag in soup.find_all(static_tags):
            for attr in ['href', 'src', 'srcset', 'poster']:
                if tag.has_attr(attr):
                    if attr == 'srcset':
                        new_srcset = []
                        for part in tag[attr].split(','):
                            part = part.strip()
                            if not part:
                                continue
                            url = part.split()[0]
                            if not is_external_url(url):
                                new_url = f"/static/wedding_templates/{template_name}/{template_name}/{url}"
                                part = part.replace(url, new_url)
                            new_srcset.append(part)
                        tag[attr] = ', '.join(new_srcset)
                    else:
                        if not is_external_url(tag[attr]):
                            tag[attr] = f"/static/wedding_templates/{template_name}/{template_name}/{tag[attr]}"

        # Wrap body content in an editable div
        body = soup.body
        if body and not soup.find(id='editor'):
            editor_div = soup.new_tag('div', id='editor')
            for child in list(body.contents):
                editor_div.append(child.extract())
            body.append(editor_div)

        # Save updated HTML
        with open(index_file, 'w', encoding='utf-8') as f:
            f.write(soup.prettify(formatter="html"))

        # Store metadata in database
        with open(index_file, 'r', encoding='utf-8') as f:
            html_content = f.read()
            soup = BeautifulSoup(html_content, 'html.parser')
            template_head = str(soup.head)
            admin_id = current_user.id
            admin_id = get_real_user_id()

            template_metadata = Template(
                name=template_name,
                image_url=thumbnail_path,
                description=description,
                folder_path=template_path,
                template_head=template_head,
                template_full_html=html_content,
                page_type=page_type,
                category=category,
                swatchColor=swatchColor,
                collection=collection,
                admin_id=admin_id,
                price=price,
                category_id=category_id,
                collection_id=collection_id
            )
            db.session.add(template_metadata)
            db.session.commit()

    except Exception as e:
        raise RuntimeError(f"Template processing failed: {str(e)}")


# ================================
# API: Upload New Wedding Template
# ================================

@app.route('/api/templates/upload', methods=['POST'])
@admin_required
def upload_template():
    """
    Uploads and processes a new wedding template zip file.
    Saves thumbnail, extracts and modifies content,
    and stores template metadata in the database.
    """
    try:
        if 'file' not in request.files:
            return jsonify(error="No file uploaded"), 400

        file = request.files['file']
        thumbnail = request.files['thumbnail']
        description = request.form.get('description')
        page_type = request.form.get('pageType')
        category = request.form.get('category')
        swatchColor = request.form.get('swatchColor')
        collection = request.form.get('collection')
        price = request.form.get('price')

        # Validate file type
        if not allowed_file(file.filename):
            return jsonify(error="Invalid file type. Only .zip files are allowed"), 400

        template_name = os.path.splitext(file.filename)[0]

        # Prevent duplicate templates
        if Template.query.filter_by(name=template_name).first():
            return jsonify(error="A template with same name already exists!!"), 400

        # Create template folder
        template_dir = os.path.join(LDC.TEMPLATE_UPLOAD_FOLDER, template_name)
        os.makedirs(template_dir, exist_ok=True)

        # Save ZIP and thumbnail files
        zip_path = os.path.join(template_dir, file.filename)
        file.save(zip_path)
        thumbnail_path = os.path.join(template_dir, thumbnail.filename)
        thumbnail.save(thumbnail_path)

        # Fetch foreign keys for category and collection
        collection_id = TemplateCollection.query.filter_by(collection=collection).first().id
        category_id = TemplateCategory.query.filter_by(category=category).first().id

        # Extract and process template contents
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(template_dir)
            generate_template_with_updated_links(
                template_path=template_dir,
                template_name=template_name,
                thumbnail_path=thumbnail_path,
                description=description,
                page_type=page_type,
                category=category,
                swatchColor=swatchColor,
                collection=collection,
                price=price,
                category_id=category_id,
                collection_id=collection_id
            )

        return jsonify(
            success=True,
            template_name=template_name,
            preview_url=f"/preview/{template_name}",
            edit_url=f"/customize/{template_name}"
        )

    except Exception as e:
        app.logger.error(f"Error processing template upload: {str(e)}")
        return jsonify(error=f"An error occurred while processing the template: {str(e)}"), 500







# ================================
# API: Admin Dashboard Data
# ================================
@app.route('/api/admin/dashboard-data', methods=['GET'])
def get_admin_dashboard_data():
    """
    Fetch analytics and statistics for the admin dashboard.
    Includes user count, template stats, reports, visits, and recent activity.
    """
    try:
        total_users = User.query.count()
        total_templates = Template.query.count()
        total_published = PublishedTemplate.query.count()
        total_feedback = Report.query.count()
        total_visits = SiteVisit.query.count()
        contact_count = Contact.query.filter_by(status='contacted').count()
        report_count = Report.query.filter_by(status='reported').count()

        # Latest entries
        latest_template = Template.query.order_by(Template.id.desc()).first()
        latest_user = User.query.order_by(User.id.desc()).first()
        latest_report = Report.query.order_by(Report.id.desc()).first()

        # Handle empty DB gracefully
        if not latest_template:
            class NoTemplate:
                class NoAdmin:
                    username = "No Templates Registered yet"
                Admin = NoAdmin
                uploaded_on = datetime.now(timezone.utc)
            latest_template = NoTemplate

        if not latest_user:
            class AnonymousUser:
                email = "No user registered"
                registered_on = datetime.now(timezone.utc)
            latest_user = AnonymousUser()

        if not latest_report:
            class NoReport:
                submitted_at = datetime.now(timezone.utc)
                class User:
                    first_name = "No Reports"
                    last_name = "Recently"
                    id = "--"
            latest_report = NoReport

        now = datetime.now(timezone.utc)

        # Ensure datetimes are timezone-aware
        uploaded_on = getattr(latest_template, 'uploaded_on', now).replace(tzinfo=timezone.utc)
        registered_on = getattr(latest_user, 'registered_on', now).replace(tzinfo=timezone.utc)
        submitted_at = getattr(latest_report, 'submitted_at', now).replace(tzinfo=timezone.utc)

        recent_activities = [
            f"📄 New template uploaded by {latest_template.Admin.username} | {humanize_timedelta(now - uploaded_on)} ago",
            f"👤 New user registered: {latest_user.email} | {humanize_timedelta(now - registered_on)} ago",
            f"📝 Feedback received from {latest_report.User.first_name} {latest_report.User.last_name} | UserId: {latest_report.User.id} | {humanize_timedelta(now - submitted_at)} ago"
        ]

        # Published stats - Monthly
        this_year = datetime.now().year
        monthly_data = [0] * 12
        monthly_query = db.session.query(
            db.extract('month', PublishedTemplate.startdate).label('month'),
            db.func.count(PublishedTemplate.id)
        ).filter(db.extract('year', PublishedTemplate.startdate) == this_year) \
         .group_by('month').order_by('month').all()
        for month, count in monthly_query:
            monthly_data[int(month) - 1] = count

        # Yearly stats (last 5 years)
        current_year = datetime.now().year
        yearly_data = [0] * 5
        yearly_query = db.session.query(
            db.extract('year', PublishedTemplate.startdate).label('year'),
            db.func.count(PublishedTemplate.id)
        ).filter(PublishedTemplate.startdate >= datetime(current_year - 4, 1, 1)) \
         .group_by('year').order_by('year').all()
        for year, count in yearly_query:
            yearly_data[int(year) - (current_year - 4)] = count

        # Weekly stats (last 7 days)
        today = datetime.now().date()
        one_week_ago = today - timedelta(days=6)
        weekly_data = [0] * 7
        date_index = {one_week_ago + timedelta(days=i): i for i in range(7)}

        weekly_query = db.session.query(
            db.func.date(PublishedTemplate.startdate).label('day'),
            db.func.count(PublishedTemplate.id)
        ).filter(PublishedTemplate.startdate >= one_week_ago) \
         .group_by('day').order_by('day').all()

        for day, count in weekly_query:
            if isinstance(day, datetime):
                day = day.date()
            if day in date_index:
                weekly_data[date_index[day]] = count

        return jsonify({
            "total_users": total_users,
            "total_templates": total_templates,
            "total_visits": total_visits,
            "total_feedback": total_feedback,
            "recent_activity": recent_activities,
            "published_stats": {
                "monthly": monthly_data,
                "yearly": yearly_data,
                "weekly": weekly_data,
                "lifetime": total_published
            },
            'contact_count': contact_count,
            "report_count": report_count
        })

    except Exception as e:
        print("Dashboard data error:", e)
        return jsonify({"error": "Failed to fetch dashboard data"}), 500


# ==================================
# API: Admin Site-Visits Graph Data
# ==================================

@app.route('/api/admin/site-visits', methods=['GET'])
def get_site_visits():
    """
    Endpoint: /api/admin/site-visits
    Description: Returns site visit data for different time ranges - weekly, monthly, yearly, lifetime.
    Query Param: range = weekly | monthly | yearly | lifetime (default: weekly)
    Response: JSON with labels (dates) and data (visit counts)
    """
    try:
        range_type = request.args.get('range', 'weekly').lower()
        now = datetime.now(timezone.utc)
        visits_data = []

        if range_type == 'weekly':
            # Last 7 days (including today)
            start_date = now - timedelta(days=6)
            visits = db.session.query(
                db.func.date(SiteVisit.visit_time),
                db.func.count()
            ).filter(SiteVisit.visit_time >= start_date) \
             .group_by(db.func.date(SiteVisit.visit_time)).all()

            visit_map = {str(date): count for date, count in visits}
            for i in range(7):
                day = start_date + timedelta(days=i)
                date_str = day.strftime('%Y-%m-%d')
                visits_data.append({
                    "date": date_str,
                    "count": visit_map.get(date_str, 0)
                })

        elif range_type == 'monthly':
            # Last 30 days
            start_date = now - timedelta(days=29)
            visits = db.session.query(
                db.func.date(SiteVisit.visit_time),
                db.func.count()
            ).filter(SiteVisit.visit_time >= start_date) \
             .group_by(db.func.date(SiteVisit.visit_time)).all()

            visit_map = {str(date): count for date, count in visits}
            for i in range(30):
                day = now - timedelta(days=29 - i)
                date_str = day.strftime('%Y-%m-%d')
                visits_data.append({
                    "date": date_str,
                    "count": visit_map.get(date_str, 0)
                })

        elif range_type == 'yearly':
            # Last 12 months
            visits = db.session.query(
                db.func.extract('month', SiteVisit.visit_time).label('month'),
                db.func.count()
            ).filter(SiteVisit.visit_time >= now - timedelta(days=365)) \
             .group_by('month').all()

            visit_map = {int(month): count for month, count in visits}
            for i in range(1, 13):
                visits_data.append({
                    "date": f"{i:02d}",
                    "count": visit_map.get(i, 0)
                })

        elif range_type == 'lifetime':
            # Group by year since site launch
            visits = db.session.query(
                db.func.extract('year', SiteVisit.visit_time).label('year'),
                db.func.count()
            ).group_by('year').all()

            visit_map = {int(year): count for year, count in visits}
            for year in sorted(visit_map.keys()):
                visits_data.append({
                    "date": str(year),
                    "count": visit_map[year]
                })

        # Return dates as labels and counts as data for frontend chart rendering
        labels = [entry['date'] for entry in visits_data]
        data = [entry['count'] for entry in visits_data]

        return jsonify({"labels": labels, "data": data})

    except Exception as e:
        print("Error in site visits API:", e)
        return jsonify({"error": "Failed to fetch site visit data"}), 500


# -------------------------------
# Admin User Management Endpoints
# -------------------------------

@app.route("/api/admin/users", methods=["GET"])
def get_all_users():
    """
    Endpoint: /api/admin/users
    Description: Returns a list of all registered users
    """
    users = User.query.all()
    user_list = [{
        "id": user.id,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "username": user.username,
        "email": user.email,
        "role": user.role,
        "status": user.status
    } for user in users]
    return jsonify(user_list), 200


@app.route("/api/admin/users/<int:user_id>", methods=["GET"])
def get_user(user_id):
    """
    Endpoint: /api/admin/users/<user_id>
    Description: Returns details of a single user
    """
    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404

    return jsonify({
        "id": user.id,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "username": user.username,
        "email": user.email,
        "role": user.role,
        "status": user.status
    }), 200


@app.route("/api/admin/users/<int:user_id>", methods=["PUT"])
def update_user_(user_id):
    """
    Endpoint: /api/admin/users/<user_id>
    Description: Updates a user's information and sends an alert to the user
    """
    data = request.json
    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404

    user.first_name = data.get("first_name", user.first_name)
    user.last_name = data.get("last_name", user.last_name)
    user.status = data.get("status", user.status)

    db.session.commit()

    alert_message = Alerts(
        user_id=user_id,
        message=f"Your account was updated by {current_user.first_name}. Check your profile and report if there's any dispute.",
        sender=current_user.first_name
    )
    db.session.add(alert_message)
    db.session.commit()

    return jsonify({"message": "User updated successfully"}), 200


@app.route("/api/admin/users/<int:user_id>", methods=["DELETE"])
def delete_user(user_id):
    """
    Endpoint: /api/admin/users/<user_id>
    Description: Deletes a user account
    """
    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404

    db.session.delete(user)
    db.session.commit()
    return jsonify({"message": "User deleted successfully"}), 200


# -------------------------------
# Template & Category Management
# -------------------------------

# Get all templates
@app.route('/api/admin/templates', methods=['GET'])
def get_all_templates():
    """
    Endpoint: /api/admin/templates
    Method: GET
    Description: Retrieve all templates
    """
    templates = Template.query.all()
    result = [{
        "id": t.id,
        "name": t.name,
        "price": t.price,
        "page_type": t.page_type or "Unknown",
        "category": t.category,
        "collection": t.collection
    } for t in templates]
    return jsonify(result), 200


# Get all template categories
@app.route('/api/template-categories', methods=['GET'])
def get_categories():
    """
    Endpoint: /api/template-categories
    Method: GET
    Description: Retrieve all template categories
    """
    categories = TemplateCategory.query.all()
    return jsonify(categories=[{"id": c.id, "category": c.category} for c in categories]), 200


# Add a new template category
@app.route('/api/template-categories', methods=['POST'])
def add_category():
    """
    Endpoint: /api/template-categories
    Method: POST
    Description: Add a new template category
    """
    data = request.get_json()
    if not data or 'category' not in data:
        return jsonify({"error": "Category field required"}), 400

    new_cat = TemplateCategory(category=data['category'])
    db.session.add(new_cat)
    db.session.commit()
    return jsonify(success=True), 200


# Get all template collections
@app.route('/api/template-collections', methods=['GET'])
def get_collections():
    """
    Endpoint: /api/template-collections
    Method: GET
    Description: Retrieve all template collections
    """
    collections = TemplateCollection.query.all()
    return jsonify(collections=[{"id": c.id, "collection": c.collection} for c in collections]), 200


# Add a new template collection
@app.route('/api/template-collections', methods=['POST'])
def add_collection():
    """
    Endpoint: /api/template-collections
    Method: POST
    Description: Add a new template collection
    """
    data = request.get_json()
    if not data or 'collection' not in data:
        return jsonify({"error": "Collection field required"}), 400

    new_col = TemplateCollection(collection=data['collection'])
    db.session.add(new_col)
    db.session.commit()
    return jsonify(success=True), 200


# Get a specific template by ID
@app.route('/api/admin/templates/<int:template_id>', methods=['GET'])
def get_specific_template(template_id):
    """
    Endpoint: /api/admin/templates/<template_id>
    Method: GET
    Description: Retrieve a specific template by ID
    """
    template = Template.query.get_or_404(template_id)
    return jsonify({
        "id": template.id,
        "name": template.name,
        "price": template.price,
        "swatchColor": template.swatchColor,
        "page_type": template.page_type or "Unknown",
        "category": template.category,
        "collection": template.collection,
        "description": template.description
    }), 200


# Update an existing template
@app.route('/api/admin/templates/<int:template_id>', methods=['PUT'])
def update_template(template_id):
    """
    Endpoint: /api/admin/templates/<template_id>
    Method: PUT
    Description: Update an existing template
    """
    data = request.form.to_dict()
    template = Template.query.get_or_404(template_id)

    # Required fields
    required = ['name', 'price', 'pageType', 'category', 'collection', 'description', 'swatchColor']
    if not all(data.get(f) for f in required):
        return jsonify({"error": "Required Data Missing"}), 400

    name = data['name']
    file = request.files.get('file')
    thumbnail = request.files.get('thumbnail')

    # Validate category and collection
    category = TemplateCategory.query.filter_by(category=data['category']).first()
    collection = TemplateCollection.query.filter_by(collection=data['collection']).first()
    if not category:
        return jsonify({'error': "Invalid category"}), 400
    if not collection:
        return jsonify({'error': "Invalid collection"}), 400

    # Handle uploaded .zip file
    if file:
        if not allowed_file(file.filename):
            return jsonify({'error': "Invalid file type. Only .zip allowed"}), 400

        zip_filename = secure_filename(file.filename)
        zip_basename = os.path.splitext(zip_filename)[0]

        if zip_basename != name:
            return jsonify({'error': "ZIP filename must match the template name"}), 400

        template_dir = os.path.join(LDC.TEMPLATE_UPLOAD_FOLDER, name)
        os.makedirs(template_dir, exist_ok=True)
        zip_path = os.path.join(template_dir, zip_filename)
        file.save(zip_path)

        try:
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(template_dir)
        except Exception as e:
            return jsonify({'error': f"Failed to unzip template: {str(e)}"}), 500

        # Save thumbnail
        if thumbnail:
            thumb_path = os.path.join(template_dir, secure_filename(thumbnail.filename))
            thumbnail.save(thumb_path)
            template.image_url = thumb_path

        index_path = os.path.join(template_dir, name, 'index.html')
        if not os.path.isfile(index_path):
            return jsonify({'error': "index.html not found in template"}), 400

        # Parse and update index.html
        try:
            with open(index_path, 'r', encoding='utf-8') as f:
                soup = BeautifulSoup(f, 'html.parser')

            static_tags = ['link', 'script', 'img', 'video', 'audio', 'source', 'track']
            for tag in soup.find_all(static_tags):
                for attr in ['href', 'src', 'srcset', 'poster']:
                    if tag.has_attr(attr):
                        if attr == 'srcset':
                            tag[attr] = ', '.join(
                                part.replace(url, f"/static/wedding_templates/{name}/{name}/{url}")
                                if not is_external_url(url := part.strip().split()[0]) else part
                                for part in tag[attr].split(',')
                            )
                        elif not is_external_url(tag[attr]):
                            tag[attr] = f"/static/wedding_templates/{name}/{name}/{tag[attr]}"

            # Wrap body content in editor div
            if soup.body and not soup.find(id='editor'):
                wrapper = soup.new_tag('div', id='editor')
                for child in list(soup.body.contents):
                    wrapper.append(child.extract())
                soup.body.append(wrapper)

            with open(index_path, 'w', encoding='utf-8') as f:
                f.write(soup.prettify(formatter="html"))

            with open(index_path, 'r', encoding='utf-8') as f:
                template.template_head = str(BeautifulSoup(f, 'html.parser').head)

        except Exception as e:
            return jsonify({'error': f"Template processing failed: {str(e)}"}), 500

    # Final field updates
    template.name = name
    template.price = data['price']
    template.page_type = data['pageType']
    template.category = data['category']
    template.collection = data['collection']
    template.description = data['description']
    template.swatchColor = data['swatchColor']
    template.category_id = category.id
    template.collection_id = collection.id

    db.session.commit()
    return jsonify({"message": "Template updated"}), 200



# Delete a template
@app.route('/api/admin/templates/<int:template_id>', methods=['DELETE'])
def delete_template(template_id):
    """
    Endpoint: /api/admin/templates/<int:template_id>
    Method: DELETE
    Description: Delete an existing template
    """
    template = Template.query.get_or_404(template_id)
    if template:
        shutil.rmtree(template.folder_path)
        db.session.delete(template)
        db.session.commit()
        return jsonify({"message": "Template deleted"}), 200
    else:
        return jsonify({"message": "Template delete Unsuccessful"}), 406





# --- Route: Get all published templates ---
@app.route('/api/admin/published-templates', methods=['GET'])
def get_all_published_templates():
    """
    Fetch all published templates with basic details.
    """
    templates = PublishedTemplate.query.all()
    result = [{
        "id": t.id,
        "user_id": t.user_id,
        "name": t.name,
        "startdate": t.startdate.strftime('%Y-%m-%d'),
        "enddate": t.enddate.strftime('%Y-%m-%d'),
        "totalprice": t.totalprice,
        "status": t.status,
        "url": f"/p/{t.User.username}/{t.name}"
    } for t in templates]
    
    return jsonify(result), 200

# --- Route: Get specific published template details with visitor count ---
@app.route('/api/admin/published-templates/<int:user_id>/<int:published_template_id>', methods=['GET'])
def get_specific_published_templates(published_template_id, user_id):
    """
    Fetch details of a specific published template by user and template ID, including visitor count.
    """
    template = PublishedTemplate.query.get(published_template_id)
    visitors_count = db.session.query(PageVisit).filter(
        and_(PageVisit.page_id == template.id, PageVisit.user_id == user_id)
    ).count()

    result = {
        "id": template.id,
        "user_id": template.user_id,
        "name": template.name,
        "startdate": template.startdate.strftime('%Y-%m-%d'),
        "enddate": template.enddate.strftime('%Y-%m-%d'),
        "totalprice": template.totalprice,
        "visitors_count": visitors_count,
        "status": template.status,
        "url": f"/p/{template.User.username}/{template.name}"
    }
    return jsonify(result), 200

# --- Route: Delete a published template ---
@app.route('/api/admin/published-templates/<int:template_id>', methods=['DELETE'])
@admin_required
def delete_published_template(template_id):
    """
    Delete a published template by ID.
    """
    template = PublishedTemplate.query.get(template_id)
    if not template:
        return jsonify({'error': 'Template not found'}), 404
    file_relative_path = os.path.join(template.path)
    file_full_path = os.path.join(current_app.root_path, file_relative_path)
    os.remove(file_full_path)
    db.session.delete(template)
    db.session.commit()
    return jsonify({'message': 'Template deleted'}), 200

# --- Route: Get single template by ID ---
@app.route('/api/admin/published-templates/<int:template_id>', methods=['GET'])
@admin_required
def get_single_template(template_id):
    """
    Fetch a single published template's basic details.
    """
    template = PublishedTemplate.query.get(template_id)
    if not template:
        return jsonify({'error': 'Template not found'}), 404

    result = {
        "id": template.id,
        "user_id": template.user_id,
        "name": template.name,
        "startdate": template.startdate.strftime('%Y-%m-%d'),
        "enddate": template.enddate.strftime('%Y-%m-%d'),
        "totalprice": template.totalprice
    }
    return jsonify(result), 200

# --- Route: Update template status (by admin) ---
@app.route('/api/admin/published-templates/update/<int:template_id>', methods=['PUT'])
def update_page(template_id):
    """
    Update status of a published template and notify the user.
    """
    data = request.get_json()
    status = data.get('status')
    reason = data.get('reason')

    if not status:
        return jsonify({"error": "Status was not sent"}), 400

    page = PublishedTemplate.query.get(template_id)
    page.status = status
    db.session.commit()

    alert_message = f"Your Page: {page.name} status has been changed to '{status}' by Admin {current_user.first_name} given the reason: {reason}"
    alert = Alerts(user_id=page.user_id, message=alert_message)
    db.session.add(alert)
    db.session.commit()

    return jsonify({"success": "Page status was successfully updated"}), 200

# --- Route: Get logged-in admin details ---
@app.route('/api/admin-details', methods=['GET'])
def get_admin_details():
    """
    Get details of the currently logged-in admin.
    """
    admin_id = get_real_user_id()
    admin = Admin.query.get(admin_id)

    return jsonify({
        'username': admin.username,
        'email': admin.email,
        'first_name': admin.first_name,
        'last_name': admin.last_name
    })

# --- Route: Update admin profile ---
@app.route('/api/update-admin-details', methods=['PUT'])
def update_admin_details():
    """
    Update profile details for the logged-in admin.
    """
    admin_id = int(current_user.id.split("-")[1])
    data = request.get_json()

    admin = Admin.query.get(admin_id)
    admin.username = data.get('username')
    admin.email = data.get('email')
    admin.first_name = data.get('first_name')
    admin.last_name = data.get('last_name')

    if data.get('password'):
        admin.password_hash = generate_password_hash(data['password'])

    db.session.commit()
    return jsonify({'message': 'Details updated successfully'}), 200

# --- Route: Create a new admin (by root admin only) ---
@app.route('/api/create-admin', methods=['POST'])
def create_admin():
    """
    Create a new admin account (allowed for root admin only).
    """
    try:
        admin_id = get_real_user_id()
        current_admin = Admin.query.get(admin_id)

        if not current_admin.is_root_admin:
            return jsonify({'error': 'Forbidden'}), 403

        data = request.get_json()
        new_admin = Admin(
            username=data['username'],
            email=data['email'],
            first_name=data['first_name'],
            last_name=data['last_name'],
            is_root_admin=False
        )
        new_admin.set_password(data['password'])

        db.session.add(new_admin)
        db.session.commit()

        return jsonify({'message': 'Admin created successfully'}), 201
    except Exception as e:
        print('Error creating admin:', e)
        return jsonify({'error': 'Internal server error'}), 500

# --- Route: Get all contact messages ---
@app.route('/api/admin/contacts', methods=['GET'])
@admin_required
def get_contacts():
    """
    Get all user-submitted contact messages.
    """
    try:
        contacts = Contact.query.order_by(Contact.id.desc()).all()
        return jsonify([
            {
                'id': c.id,
                'name': c.name,
                'email': c.email,
                'message': c.message,
                'status': c.status,
                "contacted_at": c.submitted_at
            } for c in contacts
        ])
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# --- Route: Mark a contact message as responded ---
@app.route('/api/admin/contacts/<int:id>/mark', methods=['PUT'])
def mark_contacted(id):
    """
    Update the status of a contact entry (e.g., mark as contacted).
    """
    data = request.get_json()
    contact = Contact.query.get(id)

    if not contact:
        return jsonify({'message': 'Contact not found'}), 404

    if not data or 'status' not in data:
        return jsonify({'message': 'Invalid request'}), 400

    contact.status = data['status']
    db.session.commit()
    return jsonify({'message': 'Status updated'}), 200

# --- Route: Get all reports submitted by users ---
@app.route("/api/admin/reports", methods=["GET"])
@admin_required
def get_reports():
    """
    Fetch all user-submitted reports.
    """
    reports = Report.query.order_by(Report.submitted_at.desc()).all()
    return jsonify([r.to_dict() | {"status": r.status} for r in reports])

# --- Route: Mark a report as resolved ---
@app.route("/api/admin/reports/<int:report_id>/resolve", methods=["PUT"])
@admin_required
def resolve_report(report_id):
    """
    Resolve a user report and notify the user.
    """
    data = request.get_json()
    remarks = data.get('remarks', '')

    report = Report.query.get_or_404(report_id)
    report.status = 'resolved'
    db.session.commit()

    alert_message = f"Your report with ID {report.id} has been resolved by Admin {current_user.first_name}; {remarks}"
    alert = Alerts(user_id=report.user_id, message=alert_message)
    db.session.add(alert)
    db.session.commit()

    return jsonify({"message": "Report marked as resolved"}), 200

# --- Route: Get all template orders ---
@app.route('/api/admin/orders', methods=['GET'])
def get_orders():
    """
    Fetch all template purchase orders.
    """
    orders = Order.query.order_by(Order.created_at.desc()).all()
    return jsonify([order.to_dict() for order in orders])
