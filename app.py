from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from scanner import scan_website
import asyncio
import os
from authlib.integrations.flask_client import OAuth

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "super_secret_dev_key") # Change in prod

# --- Google OAuth Configuration ---
app.config['GOOGLE_CLIENT_ID'] = os.environ.get("GOOGLE_CLIENT_ID")
app.config['GOOGLE_CLIENT_SECRET'] = os.environ.get("GOOGLE_CLIENT_SECRET")

oauth = OAuth(app)
google = oauth.register(
    name='google',
    client_id=app.config['GOOGLE_CLIENT_ID'],
    client_secret=app.config['GOOGLE_CLIENT_SECRET'],
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
    client_kwargs={'scope': 'openid email profile'}
)

@app.route('/')
def index():
    user = session.get('user')
    return render_template('index.html', user=user)

@app.route('/login')
def login():
    # Check if Google Auth is configured
    if not app.config['GOOGLE_CLIENT_ID'] or not app.config['GOOGLE_CLIENT_SECRET']:
        # FALLBACK: For QA/Demo purposes, log in as a mock user if credentials are missing
        # This ensures the user can see the "Full Interface" without setting up GCP immediately.
        session['user'] = {
            'name': 'QA Tester',
            'email': 'qa@example.com',
            'picture': 'https://ui-avatars.com/api/?name=QA+Tester&background=0D8ABC&color=fff'
        }
        return redirect(url_for('index'))
    
    redirect_uri = url_for('auth_callback', _external=True)
    return google.authorize_redirect(redirect_uri)

@app.route('/auth/callback')
def auth_callback():
    token = google.authorize_access_token()
    user_info = token.get('userinfo')
    # If using openid, userinfo is inside 'userinfo' key or ID token parsing
    # Authlib usually handles this validation if 'openid' scope is used.
    # Let's try fetching user info from endpoint if token doesn't have it directly parsed
    if not user_info:
        user_info = google.userinfo()
        
    session['user'] = user_info
    return redirect(url_for('index'))

@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('index'))

@app.route('/scan', methods=['POST'])
def scan():
    data = request.json
    url = data.get('url')
    region = data.get('region', 'US')
    action = data.get('action', 'accept_all')
    
    if not url:
        return jsonify({"error": "URL is required"}), 400

    # Run the async scanner
    try:
        result = asyncio.run(scan_website(url, region, action))
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)
