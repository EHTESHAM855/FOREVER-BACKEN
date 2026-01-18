from flask import Flask
import os
from flask_restful import Api
from application.config import LocalDevelopmentConfig as LDC
from application.database import db
from flask_migrate import Migrate
from flask_cors import CORS
from dotenv import load_dotenv
load_dotenv()
def create_app():
    """
    Application factory function to create and configure the Flask app instance.
    
    This function sets up:
    - Flask app with template folder
    - Environment-based configuration (currently only development)
    - Database initialization with SQLAlchemy
    - Flask-RESTful API
    - Database migrations with Flask-Migrate
    - Secret key generation for sessions
    - Cross-Origin Resource Sharing (CORS) setup with allowed origins
    """
    app = Flask(__name__, template_folder="templates")

    # Load config based on environment variable ENV
    if os.getenv('ENV', "development") == "production":
        # Raise error if production config not set up
        raise Exception("Currently no production config is setup")
    else:
        print("Starting Local Development")
        # Load local development config
        app.config.from_object(LDC)

    # Initialize database with app context
    db.init_app(app)

    # Initialize Flask-RESTful API for this app
    api = Api(app)

    # Setup Flask-Migrate for handling database migrations
    migrate = Migrate(app, db)

    # Push the app context to allow usage of current_app and other context-bound features
    app.app_context().push()

    # Set a random secret key for secure sessions and cookies
    app.secret_key = os.urandom(50)

    # Enable CORS for specific frontend origins, allowing credentials (cookies, auth headers)
    CORS(app,
         supports_credentials=True,
         origins= LDC.ORIGINS)

    return app, api

# Create app and API instances by calling the factory function
app, api = create_app()

# Import controllers (routes) after app creation to avoid circular imports
from application.controllers.general_controllers import *
from application.controllers.admin_controllers import *
from application.controllers.user_controllers import *

# Run the Flask development server when the script is executed directly
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5050)
