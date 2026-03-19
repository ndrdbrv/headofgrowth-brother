#!/usr/bin/env python3
"""Scan Gmail for bounces and replies to outreach emails, then update prospects.csv.

Setup:
  1. Place credentials.json (OAuth client secret) in ~/.clawdbot/workspace/
  2. Set SENDER_EMAIL env var or edit the default below
  3. Run once — it will open a browser to authorise, then save gmail_token.json

Usage:
  python3 gmail_scanner.py
"""

import csv
import os
import json
import base64
import re
from datetime import datetime, timedelta
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
WORKSPACE = os.path.expanduser("~/.clawdbot/workspace")
CREDS_PATH = os.path.join(WORKSPACE, "credentials.json")
TOKEN_PATH = os.path.join(WORKSPACE, "gmail_token.json")
CSV_PATH = os.path.join(WORKSPACE, "prospects.csv")

# Your Gmail address — set via env var or replace the default
SENDER_EMAIL = os.environ.get("SENDER_EMAIL", "YOUR_GMAIL_HERE")

# How far back to scan (days)
SCAN_DAYS = int(os.environ.get("SCAN_DAYS", "90"))


def get_gmail_service():
    creds = None
    if os.path.exists(TOKEN_PATH):
        creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(CREDS_PATH, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_PATH, "w") as f:
            f.write(creds.to_json())
    return build("gmail", "v1", credentials=creds)


def get_date_filter():
    """Return a Gmail date filter for the last SCAN_DAYS days."""
    cutoff = datetime.now() - timedelta(days=SCAN_DAYS)
    return cutoff.strftime("after:%Y/%m/%d")


def get_all_prospect_emails():
    """Load all emailed prospects from CSV."""
    prospects = {}
    with open(CSV_PATH) as f:
        reader = csv.DictReader(f)
        for row in reader:
            email = row.get("email", "").strip().lower()
            if email and row.get("email_1_sent_at", "").strip():
                prospects[email] = row
    return prospects


def search_messages(service, query, max_results=500):
    """Search Gmail and return message metadata."""
    messages = []
    result = service.users().messages().list(userId="me", q=query, maxResults=max_results).execute()
    messages.extend(result.get("messages", []))
    while "nextPageToken" in result and len(messages) < max_results:
        result = service.users().messages().list(
            userId="me", q=query, maxResults=max_results,
            pageToken=result["nextPageToken"]
        ).execute()
        messages.extend(result.get("messages", []))
    return messages


def get_message_details(service, msg_id):
    """Get headers from a message."""
    msg = service.users().messages().get(
        userId="me", id=msg_id, format="metadata",
        metadataHeaders=["From", "To", "Subject", "Date"]
    ).execute()
    headers = {h["name"]: h["value"] for h in msg.get("payload", {}).get("headers", [])}
    return headers


def get_message_snippet(service, msg_id):
    """Get message snippet."""
    msg = service.users().messages().get(userId="me", id=msg_id, format="minimal").execute()
    return msg.get("snippet", "")


def extract_email_address(header_value):
    """Extract email from header like 'Name <email@domain.com>'."""
    match = re.search(r"<(.+?)>", header_value)
    if match:
        return match.group(1).lower()
    return header_value.strip().lower()


def scan_bounces(service):
    """Find all bounced emails from outreach."""
    print("\n=== SCANNING FOR BOUNCES ===")
    bounced_emails = set()
    date_filter = get_date_filter()

    queries = [
        f'from:mailer-daemon subject:"Delivery Status Notification" {date_filter}',
        f'from:mailer-daemon subject:"Mail Delivery" {date_filter}',
        f'from:postmaster subject:"Undeliverable" {date_filter}',
        f'"Address not found" {date_filter}',
        f'"550" "does not exist" {date_filter}',
    ]

    for query in queries:
        messages = search_messages(service, query)
        for msg_meta in messages:
            try:
                msg = service.users().messages().get(
                    userId="me", id=msg_meta["id"], format="full"
                ).execute()
                snippet = msg.get("snippet", "")
                body_text = snippet
                payload = msg.get("payload", {})
                parts = payload.get("parts", [])
                for part in parts:
                    if part.get("mimeType") == "text/plain":
                        data = part.get("body", {}).get("data", "")
                        if data:
                            body_text += base64.urlsafe_b64decode(data).decode("utf-8", errors="ignore")

                found_emails = re.findall(r"[\w.+-]+@[\w.-]+\.\w+", body_text)
                for email in found_emails:
                    email = email.lower()
                    if (
                        email != SENDER_EMAIL
                        and "mailer-daemon" not in email
                        and "postmaster" not in email
                        and "google.com" not in email
                    ):
                        bounced_emails.add(email)
            except Exception:
                continue

    return bounced_emails


def scan_replies(service, prospect_emails):
    """Find all replies to outreach emails."""
    print("\n=== SCANNING FOR REPLIES ===")
    replies = {}
    date_filter = get_date_filter()

    # Customise the subject pattern to match your outreach subject line
    # e.g. if your subject is "{first_name} — {company}", search for "Re:"
    queries = [
        f'subject:"Re:" -from:me {date_filter} in:inbox',
    ]

    seen_ids = set()
    for query in queries:
        messages = search_messages(service, query)
        for msg_meta in messages:
            if msg_meta["id"] in seen_ids:
                continue
            seen_ids.add(msg_meta["id"])

            try:
                headers = get_message_details(service, msg_meta["id"])
                from_email = extract_email_address(headers.get("From", ""))
                subject = headers.get("Subject", "")
                date = headers.get("Date", "")
                snippet = get_message_snippet(service, msg_meta["id"])

                if from_email in prospect_emails:
                    if from_email not in replies:
                        replies[from_email] = {
                            "from": headers.get("From", ""),
                            "subject": subject,
                            "date": date,
                            "snippet": snippet,
                        }
            except Exception:
                continue

    return replies


def scan_sent_emails(service):
    """Count all sent outreach emails to verify against CSV."""
    print("\n=== SCANNING SENT EMAILS ===")
    date_filter = get_date_filter()
    # Customise the subject pattern to match your outreach subject line
    query = f"from:me {date_filter} in:sent"
    messages = search_messages(service, query)
    print(f"Total sent emails found in Gmail (last {SCAN_DAYS} days): {len(messages)}")
    return len(messages)


def update_csv(bounced_emails, replies, prospects):
    """Update the CSV with bounce and reply data."""
    with open(CSV_PATH) as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        fieldnames = reader.fieldnames

    updated_bounces = 0
    updated_replies = 0

    for row in rows:
        email = row.get("email", "").strip().lower()

        if email in bounced_emails:
            if row.get("status") != "bounced":
                row["status"] = "bounced"
                row["notes"] = (row.get("notes", "") + " | BOUNCED").strip(" |")
                updated_bounces += 1

        if email in replies:
            if not row.get("replied_at", "").strip():
                reply_info = replies[email]
                try:
                    date_str = reply_info["date"]
                    for fmt in ["%a, %d %b %Y %H:%M:%S %z", "%d %b %Y %H:%M:%S %z"]:
                        try:
                            dt = datetime.strptime(date_str.strip(), fmt)
                            row["replied_at"] = dt.strftime("%Y-%m-%d")
                            break
                        except ValueError:
                            continue
                    else:
                        row["replied_at"] = datetime.now().strftime("%Y-%m-%d")
                except Exception:
                    row["replied_at"] = datetime.now().strftime("%Y-%m-%d")

                snippet = reply_info["snippet"][:100]
                existing_notes = row.get("notes", "").strip()
                row["notes"] = (existing_notes + f" | REPLIED: {snippet}").strip(" |")
                updated_replies += 1

    with open(CSV_PATH, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    return updated_bounces, updated_replies


def main():
    if SENDER_EMAIL == "YOUR_GMAIL_HERE":
        print("Error: Set SENDER_EMAIL env var to your Gmail address before running.")
        print("  export SENDER_EMAIL='you@gmail.com'")
        return

    print("Connecting to Gmail...")
    service = get_gmail_service()
    print("Connected!\n")

    prospects = get_all_prospect_emails()
    print(f"Loaded {len(prospects)} emailed prospects from CSV")

    sent_count = scan_sent_emails(service)
    bounced_emails = scan_bounces(service)
    prospect_bounces = bounced_emails & set(prospects.keys())
    print(f"\nBounced emails found: {len(bounced_emails)} total, {len(prospect_bounces)} are prospects")
    if prospect_bounces:
        for email in sorted(prospect_bounces):
            p = prospects[email]
            print(f"  BOUNCE: {p['first_name']} {p['last_name']} <{email}> ({p['company']})")

    replies = scan_replies(service, set(prospects.keys()))
    print(f"\nReplies found: {len(replies)}")
    for email, info in replies.items():
        p = prospects.get(email, {})
        print(f"  REPLY: {info['from']} ({p.get('company', '?')}) — {info['snippet'][:80]}")

    print("\n=== UPDATING CSV ===")
    updated_bounces, updated_replies = update_csv(bounced_emails, replies, prospects)
    print(f"Updated {updated_bounces} bounces, {updated_replies} new replies in CSV")

    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Prospects emailed:     {len(prospects)}")
    print(f"Sent emails in Gmail:  {sent_count}")
    print(f"Bounces detected:      {len(prospect_bounces)}")
    print(f"Replies detected:      {len(replies)}")
    print(f"No response yet:       {len(prospects) - len(prospect_bounces) - len(replies)}")
    print(f"CSV updates:           {updated_bounces} bounces, {updated_replies} replies marked")


if __name__ == "__main__":
    main()
