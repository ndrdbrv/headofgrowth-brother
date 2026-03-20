from flask import Flask, render_template, request, jsonify, send_file
import os
import pandas as pd

app = Flask(__name__)

WORKSPACE = os.path.expanduser("~/.clawdbot/workspace")

FROM_EMAIL = "ndrdbrv1@gmail.com"
SUBJECT_TEMPLATE = "Property Details — {property}"
BODY_TEMPLATE = """Hi {first_name},

Thanks for your interest in {property}.

The asking price is {asking_price}. I'd love to arrange a viewing at your convenience — just reply to this email or let me know a time that works.

Looking forward to hearing from you.

Best,
Andrew
AP Capital"""


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload():
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["file"]
    if not file.filename:
        return jsonify({"error": "No file selected"}), 400

    try:
        if file.filename.lower().endswith(".csv"):
            df = pd.read_csv(file)
        else:
            df = pd.read_excel(file)

        df = df.fillna("")
        leads = df.to_dict("records")
        columns = list(df.columns)

        return jsonify({"leads": leads, "columns": columns, "count": len(leads)})
    except Exception as e:
        return jsonify({"error": str(e)}), 400


@app.route("/auth-status")
def auth_status():
    token_path = os.path.join(WORKSPACE, "gmail_send_token.json")
    creds_path = os.path.join(WORKSPACE, "credentials.json")
    return jsonify({
        "has_credentials": os.path.exists(creds_path),
        "has_token": os.path.exists(token_path),
    })


@app.route("/send", methods=["POST"])
def send():
    from core.email_sender import send_emails

    data = request.json
    leads = data.get("leads", [])

    if not leads:
        return jsonify({"error": "No leads to send to"}), 400

    results = send_emails(leads, SUBJECT_TEMPLATE, BODY_TEMPLATE, FROM_EMAIL)
    return jsonify(results)


@app.route("/config")
def config():
    return jsonify({
        "from_email": FROM_EMAIL,
        "subject": SUBJECT_TEMPLATE,
        "body": BODY_TEMPLATE,
    })


@app.route("/test-csv")
def test_csv():
    path = os.path.join(os.path.dirname(__file__), "workspace", "test_leads.csv")
    return send_file(path, as_attachment=True, download_name="test_leads.csv")


if __name__ == "__main__":
    os.makedirs(WORKSPACE, exist_ok=True)
    print("Lead Emailer running at http://localhost:5001")
    app.run(debug=True, port=5001)
