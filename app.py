"""
TravelGo — Flask + AWS DynamoDB + SNS
=======================================
Original cloud backend restored with improvements:
  - DynamoDB for users & bookings (ap-south-1)
  - SNS email/SMS notification on booking confirmation
  - Password hashing (werkzeug) — auto-upgrades legacy plain-text passwords
  - All new beautiful templates & travel data

Setup:
    pip install flask boto3 werkzeug

AWS Resources Required:
    DynamoDB Table  : Travel_user   (PK: email)
    DynamoDB Table  : bookings      (PK: booking_id, GSI: email-index on email)
    SNS Topic       : arn:aws:sns:ap-south-1:977099000730:Travelgo_topic

AWS Credentials (choose one):
    Option A — EC2 IAM Role (recommended, no config needed)
    Option B — Environment variables:
        export AWS_ACCESS_KEY_ID=YOUR_KEY
        export AWS_SECRET_ACCESS_KEY=YOUR_SECRET
        export AWS_REGION=ap-south-1

Run:
    export FLASK_SECRET_KEY="your-long-random-secret"
    python app.py
"""

import os
import uuid
import datetime
from decimal import Decimal
from functools import wraps

from flask import (Flask, render_template, request,
                   redirect, session, url_for)
import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError
from werkzeug.security import generate_password_hash, check_password_hash

# ─────────────────────────────────────────────────────────────
# APP CONFIG
# ─────────────────────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "travelgo-dev-secret-change-in-prod")

REGION        = os.environ.get("AWS_REGION", "ap-south-1")
SNS_TOPIC_ARN = os.environ.get(
    "SNS_TOPIC_ARN",
    "arn:aws:sns:ap-south-1:977099000730:Travelgo_topic"
)

# ─────────────────────────────────────────────────────────────
# AWS CLIENTS
# ─────────────────────────────────────────────────────────────
dynamodb       = boto3.resource("dynamodb", region_name=REGION)
sns            = boto3.client("sns",        region_name=REGION)
users_table    = dynamodb.Table("Travel_user")
bookings_table = dynamodb.Table("bookings")

# ─────────────────────────────────────────────────────────────
# STATIC TRAVEL CATALOGUE
# ─────────────────────────────────────────────────────────────
BUS_DATA = [
    {"id":"B1","name":"Super Luxury Volvo",  "operator":"Orange Travels", "source":"Hyderabad","dest":"Bangalore","dep":"10:00 PM","arr":"06:30 AM","duration":"8h 30m","price":850, "total_seats":32,"booked":[3,7,14,20],    "type":"AC Sleeper",    "badge":"popular","amenities":["WiFi","AC","Charging","Meals"]},
    {"id":"B2","name":"Express Sleeper",      "operator":"VRL Travels",   "source":"Chennai",  "dest":"Hyderabad","dep":"09:00 PM","arr":"05:30 AM","duration":"8h 30m","price":700, "total_seats":32,"booked":[1,5,10,18,22],"type":"Non-AC Sleeper","badge":"deal",   "amenities":["AC","Charging"]},
    {"id":"B3","name":"Night Rider AC",       "operator":"SRS Travels",   "source":"Hyderabad","dest":"Chennai",  "dep":"08:30 PM","arr":"05:00 AM","duration":"8h 30m","price":780, "total_seats":40,"booked":[2,8,15],      "type":"AC Seater",     "badge":"fast",   "amenities":["AC","WiFi","Meals"]},
    {"id":"B4","name":"Platinum Sleeper",     "operator":"Parveen Travels","source":"Mumbai",  "dest":"Hyderabad","dep":"07:00 PM","arr":"07:00 AM","duration":"12h",   "price":1200,"total_seats":28,"booked":[4,9,16,23],  "type":"AC Sleeper",    "badge":"popular","amenities":["WiFi","AC","Charging","Meals","Blanket"]},
]
TRAIN_DATA = [
    {"id":"T1","name":"Rajdhani Express", "number":"12051","source":"Hyderabad","dest":"Delhi",    "dep":"06:15 AM","arr":"10:50 AM+1","duration":"28h 35m","price":1550,"total_seats":64,"booked":[2,6,13,28,44],    "classes":["1A","2A","3A"],"badge":"fast",   "amenities":["Meals","Bedroll","WiFi","Charging"]},
    {"id":"T2","name":"Shatabdi Express", "number":"12001","source":"Chennai",  "dest":"Bangalore","dep":"07:00 AM","arr":"11:55 AM",  "duration":"4h 55m", "price":950, "total_seats":78,"booked":[4,9,15,19,33,56],"classes":["CC","EC"],    "badge":"fast",   "amenities":["Meals","WiFi"]},
    {"id":"T3","name":"Duronto Express",  "number":"12285","source":"Mumbai",   "dest":"Delhi",    "dep":"11:00 PM","arr":"10:10 AM+1","duration":"11h 10m","price":1800,"total_seats":50,"booked":[1,7,22,38],       "classes":["1A","2A","3A"],"badge":"popular","amenities":["Meals","Bedroll","Charging","WiFi"]},
    {"id":"T4","name":"Garib Rath Express","number":"12909","source":"Delhi",   "dest":"Hyderabad","dep":"04:00 PM","arr":"08:30 AM+1","duration":"16h 30m","price":650, "total_seats":90,"booked":[3,11,25,40,68],   "classes":["3A","SL"],    "badge":"deal",   "amenities":["Charging"]},
]
FLIGHT_DATA = [
    {"id":"F1","name":"IndiGo 6E 203",   "airline":"IndiGo",   "source":"Hyderabad","src_code":"HYD","dest":"Dubai",    "dst_code":"DXB","dep":"02:00 AM","arr":"04:30 AM",  "duration":"3h 30m","price":8500, "total_seats":180,"booked":[1,8,12,44,77,100],"stop":"Non-Stop","badge":"fast",   "amenities":["USB","Snacks"]},
    {"id":"F2","name":"Air India AI 102","airline":"Air India","source":"Delhi",    "src_code":"DEL","dest":"Singapore","dst_code":"SIN","dep":"11:30 PM","arr":"07:15 AM+1","duration":"5h 45m","price":9500, "total_seats":200,"booked":[3,11,16,20,88,144],"stop":"Non-Stop","badge":"popular","amenities":["Meals","WiFi","Blanket","USB"]},
    {"id":"F3","name":"Emirates EK 510", "airline":"Emirates", "source":"Mumbai",   "src_code":"BOM","dest":"London",   "dst_code":"LHR","dep":"03:15 AM","arr":"08:55 AM",  "duration":"9h 40m","price":42000,"total_seats":350,"booked":[5,22,66,110,200],  "stop":"Non-Stop","badge":"popular","amenities":["Meals","WiFi","Blanket","Lounge"]},
    {"id":"F4","name":"SpiceJet SG 8765","airline":"SpiceJet", "source":"Chennai",  "src_code":"MAA","dest":"Bangkok",  "dst_code":"BKK","dep":"09:45 AM","arr":"02:30 PM",  "duration":"3h 45m","price":7200, "total_seats":150,"booked":[2,18,45,90],        "stop":"Non-Stop","badge":"deal",   "amenities":["USB","Snacks"]},
]
HOTEL_DATA = [
    {"id":"H1","name":"Grand Palace Hotel",    "city":"Chennai",  "source":"Chennai",  "dest":"Chennai",  "type":"Luxury",  "stars":5,"price":4200,"rating":4.8,"booked":[],"total_seats":20,"dep":"12:00 PM","arr":"11:00 AM","duration":"1 Night","amenities":["Pool","Spa","WiFi","Restaurant","Gym","Parking"],    "img":"https://images.unsplash.com/photo-1568084680786-a84f91d1153c?q=80&w=800&auto=format&fit=crop"},
    {"id":"H2","name":"Budget Inn Express",    "city":"Hyderabad","source":"Hyderabad","dest":"Hyderabad","type":"Budget",  "stars":3,"price":1500,"rating":4.1,"booked":[],"total_seats":30,"dep":"02:00 PM","arr":"12:00 PM","duration":"1 Night","amenities":["WiFi","Parking","AC"],                                  "img":"https://images.unsplash.com/photo-1520250497591-112f2f40a3f4?q=80&w=800&auto=format&fit=crop"},
    {"id":"H3","name":"Beachside Resort & Spa","city":"Goa",      "source":"Goa",      "dest":"Goa",      "type":"Resort",  "stars":5,"price":8500,"rating":4.9,"booked":[],"total_seats":15,"dep":"02:00 PM","arr":"11:00 AM","duration":"1 Night","amenities":["Beach Access","Pool","Spa","WiFi","Bar","Restaurant"],  "img":"https://images.unsplash.com/photo-1602002418082-a4443e081dd1?q=80&w=800&auto=format&fit=crop"},
    {"id":"H4","name":"Metro Business Hotel",  "city":"Mumbai",   "source":"Mumbai",   "dest":"Mumbai",   "type":"Business","stars":4,"price":3200,"rating":4.5,"booked":[],"total_seats":40,"dep":"12:00 PM","arr":"12:00 PM","duration":"1 Night","amenities":["WiFi","Conference Room","Gym","Restaurant","Laundry"],  "img":"https://images.unsplash.com/photo-1578683010236-d716f9a3f461?q=80&w=800&auto=format&fit=crop"},
]
ALL_SERVICES = {s["id"]: s for s in BUS_DATA + TRAIN_DATA + FLIGHT_DATA + HOTEL_DATA}


# ─────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────
def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user" not in session:
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper


def calc_total(price, seat_count):
    base = price * seat_count
    gst  = round(base * 0.05)
    return {"base": base, "gst": gst, "convenience": 50, "total": base + gst + 50}


def gen_booking_id():
    return "TG" + uuid.uuid4().hex[:5].upper()


def _stype(sid):
    return {"B": "bus", "T": "train", "F": "flight", "H": "hotel"}.get(sid[0], "bus")


def _decimals_to_float(obj):
    """Recursively convert Decimal → float so Jinja2 templates can render them."""
    if isinstance(obj, list):
        return [_decimals_to_float(i) for i in obj]
    if isinstance(obj, dict):
        return {k: _decimals_to_float(v) for k, v in obj.items()}
    if isinstance(obj, Decimal):
        return float(obj)
    return obj


def _send_sns(booking):
    """Fire-and-forget SNS notification. Never crashes the booking flow."""
    try:
        sns.publish(
            TopicArn=SNS_TOPIC_ARN,
            Subject="TravelGo — Booking Confirmed ✈",
            Message=(
                f"Booking ID  : {booking['id']}\n"
                f"Passenger   : {booking['pax_name']}\n"
                f"Type        : {booking['type']}\n"
                f"Service     : {booking['name']}\n"
                f"Route       : {booking['source']} → {booking['dest']}\n"
                f"Departure   : {booking['dep']}   Arrival : {booking['arr']}\n"
                f"Seats       : {booking['seats']}\n"
                f"Amount Paid : ₹{booking['total']}\n"
                f"Payment     : {booking['pay_method']}\n"
                f"Reference   : {booking['reference']}\n\n"
                f"Thank you for choosing TravelGo!"
            ),
        )
        print(f"[SNS] Notification sent for booking {booking['id']}")
    except Exception as e:
        print(f"[SNS] Notification skipped ({e})")


@app.template_filter("inr")
def inr_filter(value):
    try:
        return "₹{:,.0f}".format(float(value))
    except Exception:
        return f"₹{value}"


# ─────────────────────────────────────────────────────────────
# AUTH ROUTES
# ─────────────────────────────────────────────────────────────
@app.route("/")
def home():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if "user" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        name  = request.form.get("name",  "").strip()
        email = request.form.get("email", "").strip().lower()
        pwd   = request.form.get("password", "")
        pwd2  = request.form.get("password2", "")

        if not name or not email or not pwd:
            return render_template("register.html", error="All fields are required.")
        if pwd != pwd2:
            return render_template("register.html", error="Passwords do not match.")
        if len(pwd) < 6:
            return render_template("register.html", error="Password must be at least 6 characters.")

        try:
            existing = users_table.get_item(Key={"email": email}).get("Item")
            if existing:
                return render_template("register.html", error="Email already registered.")

            users_table.put_item(Item={
                "email":      email,
                "name":       name,
                "password":   generate_password_hash(pwd),
                "created_at": datetime.datetime.now().isoformat(),
                "logins":     0,
            })
        except ClientError as e:
            return render_template("register.html",
                                   error=f"AWS Error: {e.response['Error']['Message']}")

        session["user"] = email
        session["name"] = name
        return redirect(url_for("dashboard"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        pwd   = request.form.get("password", "")

        try:
            user = users_table.get_item(Key={"email": email}).get("Item")
        except ClientError as e:
            return render_template("login.html",
                                   error=f"AWS Error: {e.response['Error']['Message']}")

        if not user:
            return render_template("login.html", error="Invalid email or password.")

        stored = user.get("password", "")
        # Support hashed (new) AND plain-text (legacy) passwords
        if stored.startswith("pbkdf2:") or stored.startswith("scrypt:"):
            valid = check_password_hash(stored, pwd)
        else:
            valid = (stored == pwd)
            if valid:
                # Auto-upgrade plain-text to hashed
                try:
                    users_table.update_item(
                        Key={"email": email},
                        UpdateExpression="SET password = :h",
                        ExpressionAttributeValues={":h": generate_password_hash(pwd)},
                    )
                except Exception:
                    pass

        if not valid:
            return render_template("login.html", error="Invalid email or password.")

        try:
            users_table.update_item(
                Key={"email": email},
                UpdateExpression="ADD logins :one",
                ExpressionAttributeValues={":one": 1},
            )
        except Exception:
            pass

        session["user"] = email
        session["name"] = user.get("name", "Traveler")
        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


# ─────────────────────────────────────────────────────────────
# TRAVEL LISTING
# ─────────────────────────────────────────────────────────────
@app.route("/bus")
def bus():    return render_template("bus.html",    buses=BUS_DATA)

@app.route("/train")
def train():  return render_template("train.html",  trains=TRAIN_DATA)

@app.route("/flight")
def flight(): return render_template("flight.html", flights=FLIGHT_DATA)

@app.route("/hotel")
def hotel():  return render_template("hotel.html",  hotels=HOTEL_DATA)


# ─────────────────────────────────────────────────────────────
# BOOKING FLOW
# ─────────────────────────────────────────────────────────────
@app.route("/seat/<service_id>")
@login_required
def seat(service_id):
    svc = ALL_SERVICES.get(service_id)
    if not svc:
        return redirect(url_for("home"))
    return render_template("seat.html", svc=svc)


@app.route("/book", methods=["POST"])
@login_required
def book():
    service_id = request.form.get("service_id", "")
    seats_raw  = request.form.get("seats", "")
    svc = ALL_SERVICES.get(service_id)
    if not svc or not seats_raw:
        return redirect(url_for("home"))

    seats   = [int(s) for s in seats_raw.split(",") if s.strip().isdigit()]
    pricing = calc_total(svc["price"], len(seats))

    session["booking_flow"] = {
        "service_id":   service_id,
        "service_name": svc["name"],
        "stype":        _stype(service_id),
        "source":       svc.get("source") or svc.get("city"),
        "dest":         svc.get("dest")   or svc.get("city"),
        "dep":          svc["dep"],
        "arr":          svc["arr"],
        "duration":     svc["duration"],
        "seats":        seats,
        "price_per":    svc["price"],
        **pricing,
    }
    return redirect(url_for("payment"))


@app.route("/payment", methods=["GET", "POST"])
@login_required
def payment():
    bf = session.get("booking_flow")
    if not bf:
        return redirect(url_for("home"))

    if request.method == "POST":
        method    = request.form.get("method", "UPI")
        reference = request.form.get("reference", "").strip()
        pax_name  = request.form.get("pax_name", session.get("name","")).strip()

        if not reference or not pax_name:
            return render_template("payment.html", bf=bf,
                                   error="Please fill in all required fields.")

        now        = datetime.datetime.now()
        booking_id = gen_booking_id()

        booking = {
            "id":          booking_id,
            "booking_id":  booking_id,          # DynamoDB PK alias
            "email":       session["user"],
            "type":        bf["stype"].capitalize(),
            "name":        bf["service_name"],
            "source":      bf["source"],
            "dest":        bf["dest"],
            "dep":         bf["dep"],
            "arr":         bf["arr"],
            "duration":    bf["duration"],
            "seats":       ", ".join(str(s) for s in bf["seats"]),
            "seat_count":  len(bf["seats"]),
            "price_per":   bf["price_per"],
            "base":        bf["base"],
            "gst":         bf["gst"],
            "convenience": bf["convenience"],
            "total":       bf["total"],
            "pay_method":  method,
            "reference":   reference,
            "pax_name":    pax_name,
            "booked_at":   now.isoformat(),
            "date":        now.strftime("%d %b %Y"),
            "status":      "confirmed",
        }

        # Convert floats to Decimal for DynamoDB
        dynamo_item = booking.copy()
        for k in ("price_per", "base", "gst", "convenience", "total"):
            dynamo_item[k] = Decimal(str(dynamo_item[k]))

        try:
            bookings_table.put_item(Item=dynamo_item)
        except ClientError as e:
            return render_template("payment.html", bf=bf,
                                   error=f"Booking failed: {e.response['Error']['Message']}")

        # SNS notification (non-blocking)
        _send_sns(booking)

        session["last_booking"] = booking
        session.pop("booking_flow", None)
        return redirect(url_for("ticket"))

    return render_template("payment.html", bf=bf)


@app.route("/ticket")
@login_required
def ticket():
    bk = session.get("last_booking")
    if not bk:
        return redirect(url_for("dashboard"))
    return render_template("ticket.html", bk=bk)


# ─────────────────────────────────────────────────────────────
# DASHBOARD
# ─────────────────────────────────────────────────────────────
@app.route("/dashboard")
@login_required
def dashboard():
    bookings = []
    try:
        # Efficient GSI query — requires 'email-index' GSI on bookings table
        resp = bookings_table.query(
            IndexName="email-index",
            KeyConditionExpression=Key("email").eq(session["user"]),
        )
        bookings = resp.get("Items", [])
    except ClientError as e:
        code = e.response["Error"]["Code"]
        if code in ("ValidationException", "ResourceNotFoundException"):
            # GSI not set up yet — fall back to scan (dev/testing only)
            print("[Dashboard] GSI not found, falling back to scan.")
            try:
                resp = bookings_table.scan(
                    FilterExpression=Key("email").eq(session["user"])
                )
                bookings = resp.get("Items", [])
            except Exception as ex:
                print(f"[Dashboard] Scan failed: {ex}")
        else:
            print(f"[Dashboard] Error: {e}")

    # Filter cancelled + convert Decimal → float for templates
    active = [
        _decimals_to_float(dict(b))
        for b in bookings
        if b.get("status") != "cancelled"
    ]
    active.sort(key=lambda x: x.get("booked_at", ""), reverse=True)

    total_spent = sum(b.get("total", 0) for b in active)
    cities      = len({c for b in active for c in [b.get("source",""), b.get("dest","")]})

    return render_template("dashboard.html",
        name=session.get("name", "Traveler"),
        bookings=active,
        total_spent=total_spent,
        cities=cities,
    )


@app.route("/cancel/<booking_id>", methods=["POST"])
@login_required
def cancel_booking(booking_id):
    try:
        bookings_table.update_item(
            Key={"booking_id": booking_id},
            UpdateExpression="SET #s = :c",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={":c": "cancelled", ":email": session["user"]},
            ConditionExpression="email = :email",
        )
    except ClientError as e:
        print(f"[Cancel] {e}")
    return redirect(url_for("dashboard") + "?cancelled=1")


# ─────────────────────────────────────────────────────────────
# RUN
# ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("  TravelGo — Flask + AWS DynamoDB + SNS")
    print(f"  Region     : {REGION}")
    print(f"  Users DB   : Travel_user       (PK: email)")
    print(f"  Bookings   : bookings          (PK: booking_id)")
    print(f"                                  GSI: email-index")
    print(f"  SNS Topic  : {SNS_TOPIC_ARN}")
    print("  URL        : http://0.0.0.0:5000")
    print("=" * 60 + "\n")
    app.run(host="0.0.0.0", port=5000, debug=False)
