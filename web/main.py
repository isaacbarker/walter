import os
import time
from datetime import datetime
from functools import wraps

from dotenv import load_dotenv, find_dotenv
from flask import Flask, render_template, jsonify, request, url_for, session, redirect
from authlib.integrations.flask_client import OAuth

from web_helpers.auth_helper import is_authenticated
from web_helpers.database_helper import get_readings, add_reading, get_last_watered, add_water, setup_database, \
    get_setting
from web_helpers.email_helper import send_success_email, send_error_email
from web_helpers.watering_helper import set_water_enabled, is_water_enabled

# serves web server for WALTER

# environment variables
load_dotenv(find_dotenv(".env"))

INITIAL_WATER_ENABLED = os.getenv("WATER_ENABLED").lower() in ("true", "1", "yes", "on")

SECRET_KEY = os.environ["SECRET_KEY"]
OIDC_NAME = "authentik"
OIDC_CLIENT_ID = os.environ["OIDC_CLIENT_ID"]
OIDC_CLIENT_SECRET = os.environ["OIDC_CLIENT_SECRET"]
OIDC_DISCOVERY_URL = os.environ["OIDC_DISCOVERY_URL"]

GITHUB_URL = os.getenv("GITHUB_URL", "https://github.com/isaacbarker/walter")

# initialise the value if it is not already present


# initialise flask app and auth
app = Flask(__name__)
app.secret_key = os.environ["SECRET_KEY"]

oauth = OAuth(app)

oauth.register(
    name=OIDC_NAME,
    client_id=OIDC_CLIENT_ID,
    client_secret=OIDC_CLIENT_SECRET,
    server_metadata_url=OIDC_DISCOVERY_URL,
    client_kwargs={"scope": "openid profile email"},
)

# initialise db
setup_database()

# add default water setting
if not get_setting("water_enabled"):
    set_water_enabled(INITIAL_WATER_ENABLED)

# auth wrappers
def probe_auth_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        # check if client has permission
        if not is_authenticated(request.headers.get("Authorization")):
            return jsonify(error="Authorization invalid"), 401
        return view(*args, **kwargs) 
    return wrapped 

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped

# robots.txt serve on root
@app.route("/robots.txt")
def static_from_root():
    return app.send_static_file("robots.txt")

# index route
@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")

# authentication
@app.route("/login")
def login():
    callback = url_for("auth_callback", _external=True)
    return oauth.authentik.authorize_redirect(callback)

@app.route("/auth/callback")
def auth_callback():
    token = oauth.authentik.authorize_access_token()
    session["user"] = dict(token["userinfo"])
    session["id_token"] = token["id_token"]
    return redirect(url_for("index"))

@app.route("/logout")
def logout():
    id_token = session.get("id_token")
    session.clear()
    metadata = oauth.authentik.load_server_metadata()
    url = metadata["end_session_endpoint"]
    if id_token:
        url += f"?id_token_hint={id_token}"
    return redirect(url)

# github route
@app.route("/github")
def github():
    return redirect(GITHUB_URL)

# readings, logging and polling methods

# fetch readings for plotting
@app.route("/reading", methods=["GET"])
def get_reading():
    # read input to get time frame required
    try:
        since_time = int(request.args.get("since", time.time()))
    except ValueError:
        return jsonify(error="Time frame since variable must be an integer in seconds")

    # get readings
    readings = get_readings(since_time)

    # return json data
    return jsonify(readings)

# add readings from probe
@app.route("/reading", methods=["POST"])
@probe_auth_required
def post_reading():
    # check the body is of valid format
    try:
        data = request.get_json()

        if not (isinstance(data.get("soil_moisture"), (int, float)) and isinstance(data.get("temperature"), (int, float)) and isinstance(data.get("humidity"), (int, float))):
            return jsonify(error="Reading incorrectly formatted"), 400

    except Exception as e:
        print(e)
        return jsonify(error="Invalid data format"), 400

    # extract information from body and add reading to database
    time_stamp    = time.time()
    soil_moisture = data.get("soil_moisture")
    temperature   = data.get("temperature")
    humidity      = data.get("humidity")

    add_reading(time_stamp, soil_moisture, temperature, humidity)

    return jsonify(status="ok"), 200

# watering, logging and polling methods

# fetch most recent watering times
@app.route("/water", methods=["GET"])
def get_water():
    last_watered = get_last_watered()

    # check that there is an event to publish
    if not last_watered:
        return jsonify(error="No water events"), 400
    else:
        return jsonify(last_watered)

# log water event
@app.route("/water", methods=["POST"])
@probe_auth_required
def post_water():
    # extract information from body and add event to database
    time_stamp = time.time()

    add_water(time_stamp)

    # send success email to users
    send_success_email(time_stamp)

    return jsonify(status="ok"), 200

# control routes for syncing with bot (timezones) and control (enabling/disabling water)

# water enabled or disabled routes
@app.route("/water/allowed", methods=["GET"])
def water_allowed():
    return jsonify(enabled=is_water_enabled()), 200

@app.route("/water/off", methods=["POST"])
@login_required
def water_off():
    set_water_enabled(False)
    return "", 204

@app.route("/water/on", methods=["POST"])
@login_required
def water_on():
    set_water_enabled(True)
    return "", 204

# error alerting route to send to mail list
@app.route("/alert", methods=["POST"])
@probe_auth_required
def alert():
    # get log from body
    try:
        data = request.get_json()

        if not isinstance(data.get("error"), (str)):
            return jsonify(error="Event incorrectly formatted"), 400

    except Exception:
        return jsonify(error="Invalid data format"), 400

    # extract error message and send email
    time_stamp = time.time()
    error_msg  = data.get("error")

    send_error_email(time_stamp, error_msg)

    return jsonify(status="ok"), 200

# time keeping routes
@app.route("/timezone", methods=["GET"])
def get_time_zone():
    dt_tz = datetime.now().astimezone()
    return jsonify(local_offset=dt_tz.utcoffset().total_seconds())

@app.route("/time", methods=["GET"])
def get_time():
    seconds = time.time()
    return jsonify(time=seconds)

# run server
if __name__ == "__main__":
    app.run(host="0.0.0.0", debug=True)
