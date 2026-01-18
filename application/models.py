from .database import db
from sqlalchemy.dialects.mysql import LONGTEXT
from flask import current_app as app
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timezone,date

class Admin(db.Model):
    __tablename__ = 'Admin'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(300)) # Increased length for hash
    email = db.Column(db.String(150),unique=True,nullable=False)
    first_name = db.Column(db.String(150))
    last_name = db.Column(db.String(150))
    role = db.Column(db.String(50),default='admin')
    is_root_admin = db.Column(db.Boolean, default=False)
    

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    templates = db.relationship('Template', backref='Admin', lazy=True, cascade="all, delete-orphan")
    


class User(db.Model):
    __tablename__ = 'User'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    email = db.Column(db.String(150), unique=True, nullable=False)
    username = db.Column(db.String(150), unique=True, nullable=False)
    first_name = db.Column(db.String(150))
    last_name = db.Column(db.String(150))
    password_hash = db.Column(db.String(255))
    is_oauth = db.Column(db.Boolean, default=False)
    role = db.Column(db.String(50),default='customer')
    status = db.Column(db.String(50),default='active')
    registered_on = db.Column(db.DateTime,default=lambda: datetime.now(timezone.utc))
    verified = db.Column(db.Boolean, default=False)


    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    password_change_code = db.Column(db.String(36), nullable=True)
    password_change_code_expiry = db.Column(db.DateTime, nullable=True)
    verification_token = db.Column(db.String(100), nullable=True)
    verification_expiry = db.Column(db.DateTime, nullable=True)


    edited_templates = db.relationship('EditedTemplate', backref='User', lazy=True, cascade="all, delete-orphan")
    published_templates = db.relationship('PublishedTemplate', backref='User', lazy=True, cascade="all, delete-orphan")
    orders = db.relationship('Order', backref='User', lazy=True, cascade="all, delete-orphan")
    alerts = db.relationship('Alerts', backref='User', lazy=True, cascade="all, delete-orphan")
    page_visits = db.relationship('PageVisit', backref='User', lazy=True, cascade="all, delete-orphan")
    reports = db.relationship('Report', backref='User', lazy=True, cascade="all, delete-orphan")
    images = db.relationship('Images', backref='User', lazy=True, cascade="all, delete-orphan")

    # contacts = db.relationship('Contact', backref='user', lazy=True, cascade="all, delete-orphan")


class Template(db.Model):
    __tablename__ = 'Template'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(150), nullable=False)
    image_url = db.Column(db.String(255))
    description = db.Column(db.Text)
    folder_path = db.Column(db.String(200))
    template_head = db.Column(db.Text)
    # template_full_html = db.Column(LONGTEXT, nullable=True)
    template_full_html = db.Column(db.Text, nullable=True)
    page_type = db.Column(db.String(200))
    category = db.Column(db.String(200))
    swatchColor = db.Column(db.String(200))
    collection = db.Column(db.String(200))
    price = db.Column(db.Integer, nullable=False)
    admin_id = db.Column(db.Integer, db.ForeignKey('Admin.id'),nullable=False)
    uploaded_on = db.Column(db.DateTime(timezone=True), default=datetime.now(timezone.utc))

    # tag = db.Column(db.Text)

    category_id = db.Column(db.Integer, db.ForeignKey('Template_Category.id'), nullable=True)
    collection_id = db.Column(db.Integer, db.ForeignKey('Template_Collection.id'), nullable=True)

    edited_versions = db.relationship('EditedTemplate', backref='Template', lazy=True, cascade="all, delete-orphan")
    orders = db.relationship('Order', backref='Template', lazy=True, cascade="all, delete-orphan")
    published_templates = db.relationship('PublishedTemplate', backref='Template', lazy=True, cascade="all, delete-orphan")


class EditedTemplate(db.Model):
    __tablename__ = 'edited_Template'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('User.id'), nullable=False)
    template_id = db.Column(db.Integer, db.ForeignKey('Template.id'), nullable=False)

    # template_body = db.Column(LONGTEXT)
    template_body = db.Column(db.Text)



class PublishedTemplate(db.Model):
    __tablename__ = 'Published_Template'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('User.id'), nullable=False)
    template_id = db.Column(db.Integer, db.ForeignKey('Template.id'), nullable=False)
    path = db.Column(db.String(200),nullable=True)
    name = db.Column(db.String(255), nullable=False)
    startdate = db.Column(db.Date, nullable=False)
    enddate = db.Column(db.Date, nullable=False)
    totalprice = db.Column(db.Integer, nullable=False)
    # temp_body = db.Column(LONGTEXT, nullable=False)
    temp_body = db.Column(db.Text)

    status = db.Column(db.String(100),default='active')

    order = db.relationship('Order', backref='published_template', uselist=False)
    page_visit = db.relationship('PageVisit',backref='Published_Template',lazy=True, cascade="all, delete-orphan")
    


class Order(db.Model):
    __tablename__ = 'orders'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(50), nullable=False,)  # public page name
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    days = db.Column(db.Integer, nullable=False)
    total_price = db.Column(db.Integer, nullable=False)

    user_id = db.Column(db.Integer, db.ForeignKey('User.id'), nullable=False)
    template_id = db.Column(db.Integer, db.ForeignKey('Template.id'), nullable=False)
    published_template_id = db.Column(db.Integer, db.ForeignKey('Published_Template.id'), nullable=True)
    created_at = db.Column(db.DateTime,default=lambda: datetime.now(timezone.utc))
    order_type = db.Column(db.String(30),default='Publish')


    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'start_date': self.start_date.isoformat(),
            'end_date': self.end_date.isoformat(),
            'days': self.days,
            'total_price': self.total_price,
            'user_id': self.user_id,
            'template_id': self.template_id,
            'published_template_id': self.published_template_id,
            'created_at': self.created_at.isoformat(),
            'order_type': self.order_type,
        }


class SiteVisit(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    page = db.Column(db.String(255), nullable=False)
    visit_time = db.Column(db.DateTime, default=datetime.now(timezone.utc))
    user_agent = db.Column(db.String(300))
    ip_address = db.Column(db.String(100))

class PageVisit(db.Model):
    __tablename__ = 'page_visit'
    id = db.Column(db.Integer, primary_key=True)
    page_id = db.Column(db.Integer, db.ForeignKey('Published_Template.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('User.id'), nullable=True)  # Nullable for anonymous
    visit_time = db.Column(db.DateTime, default=datetime.now(timezone.utc))
    ip_address = db.Column(db.String(100))
    user_agent = db.Column(db.String(300))


class Report(db.Model):
    __tablename__ = 'report'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('User.id'), nullable=True)  # Nullable for anonymous
    subject = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False)
    submitted_at = db.Column(db.DateTime, default=datetime.now(timezone.utc))
    status = db.Column(db.String(200), nullable=False, default='reported')


    def to_dict(self):
        return {
            "id": self.id,
            "user_email": self.User.email if self.User else "Anonymous",
            "subject": self.subject,
            "description": self.description,
            "submitted_at": self.submitted_at.isoformat()
        }
    
class Contact(db.Model):
    __tablename__ = 'contact'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    email = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(200), nullable=False, default='toContact')
    submitted_at = db.Column(db.DateTime, default=datetime.now(timezone.utc))


class TemplateCategory(db.Model):
    __tablename__ = 'Template_Category'
    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(200), nullable=False)

class TemplateCollection(db.Model):
    __tablename__ = 'Template_Collection'
    id = db.Column(db.Integer, primary_key=True)
    collection = db.Column(db.String(200), nullable=False)

class Alerts(db.Model):
    __tablename__ = 'Alerts'
    id = db.Column(db.Integer, primary_key=True)
    message = db.Column(db.Text, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('User.id'), nullable=True)  # Nullable for anonymous
    sender = db.Column(db.String(80),default="System")
    status = db.Column(db.String(200), nullable=False, default='unread')

class Images(db.Model):
    __tablename__ = "Images"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('User.id'), nullable=False)  # Nullable for anonymous
    path = db.Column(db.Text, nullable=False, default='unread')




with app.app_context():
    db.create_all()