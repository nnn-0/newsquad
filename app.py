from flask import Flask
from flask_cors import CORS
from flask_login import LoginManager
import os
import stripe

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SESSION_SECRET', 'dev-secret-key-change-in-production')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///ptsquad.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

CORS(app)

from database import db
db.init_app(app)

from models import User

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'admin_login'

stripe.api_key = os.environ.get('STRIPE_SECRET_KEY', 'sk_test_dummy')

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

import routes

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        routes.create_default_admin()
        routes.seed_sample_products()
    app.run(host='0.0.0.0', port=5000, debug=True)
