import os
import base64
from email.mime.text import MIMEText
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/gmail.send"]
WORKSPACE = os.path.expanduser("~/.clawdbot/workspace")
CREDS_PATH = os.path.join(WORKSPACE, "credentials.json")
TOKEN_PATH = os.path.join(WORKSPACE, "gmail_send_token.json")


def get_gmail_service():
    creds = None
    if os.path.exists(TOKEN_PATH):
        creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(CREDS_PATH):
                raise FileNotFoundError(
                    f"credentials.json not found at {CREDS_PATH}. "
                    "See README — you need to download it from Google Cloud Console."
                )
            flow = InstalledAppFlow.from_client_secrets_file(CREDS_PATH, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_PATH, "w") as f:
            f.write(creds.to_json())
    return build("gmail", "v1", credentials=creds)


def fill_template(template, lead):
    result = template
    for key, value in lead.items():
        result = result.replace("{" + str(key) + "}", str(value) if value else "")
    return result


def send_emails(leads, subject_template, body_template, from_email):
    try:
        service = get_gmail_service()
    except FileNotFoundError as e:
        return {"error": str(e), "sent": [], "failed": []}
    except Exception as e:
        return {"error": f"Gmail auth failed: {e}", "sent": [], "failed": []}

    results = {"sent": [], "failed": [], "error": None}

    for lead in leads:
        to_email = str(lead.get("email", "")).strip()
        name = f"{lead.get('first_name', '')} {lead.get('last_name', '')}".strip() or to_email

        if not to_email:
            results["failed"].append({"name": name, "email": "—", "error": "No email address"})
            continue

        subject = fill_template(subject_template, lead)
        body = fill_template(body_template, lead)

        try:
            msg = MIMEText(body)
            msg["to"] = to_email
            msg["from"] = from_email
            msg["subject"] = subject
            raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
            service.users().messages().send(userId="me", body={"raw": raw}).execute()
            results["sent"].append({"name": name, "email": to_email})
        except Exception as e:
            results["failed"].append({"name": name, "email": to_email, "error": str(e)})

    return results
