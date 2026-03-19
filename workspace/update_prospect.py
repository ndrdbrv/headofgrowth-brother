#!/usr/bin/env python3
"""Update a prospect's status in the CSV. Used by OpenClaw cron agents."""
import csv
import sys
import os
from datetime import date

CSV_PATH = os.path.expanduser("~/.clawdbot/workspace/prospects.csv")

def update(linkedin_url=None, email=None, **fields):
    """Update a prospect by linkedin_url or email. Fields can be any CSV column."""
    with open(CSV_PATH, 'r') as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        fieldnames = reader.fieldnames

    updated = False
    for row in rows:
        match = False
        if linkedin_url and row.get('linkedin_url', '').strip() == linkedin_url.strip():
            match = True
        elif email and row.get('email', '').strip() == email.strip():
            match = True

        if match:
            for key, value in fields.items():
                if key in row:
                    row[key] = value
            updated = True
            name = f"{row.get('first_name', '')} {row.get('last_name', '')}"
            print(f"Updated: {name} — {fields}")
            break

    if not updated:
        print(f"Not found: linkedin_url={linkedin_url}, email={email}")
        return False

    with open(CSV_PATH, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    return True

def batch_update(updates):
    """Update multiple prospects at once. Each update is a dict with linkedin_url or email + fields."""
    with open(CSV_PATH, 'r') as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        fieldnames = reader.fieldnames

    count = 0
    for upd in updates:
        linkedin_url = upd.pop('linkedin_url', None)
        email_addr = upd.pop('email', None)

        for row in rows:
            match = False
            if linkedin_url and row.get('linkedin_url', '').strip() == linkedin_url.strip():
                match = True
            elif email_addr and row.get('email', '').strip() == email_addr.strip():
                match = True

            if match:
                for key, value in upd.items():
                    if key in row:
                        row[key] = value
                name = f"{row.get('first_name', '')} {row.get('last_name', '')}"
                print(f"Updated: {name} — {upd}")
                count += 1
                break

    with open(CSV_PATH, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nTotal updated: {count}")
    return count

if __name__ == "__main__":
    # CLI usage: python update_prospect.py --linkedin_url "URL" --status "new_status" --linkedin_connect_sent_at "2026-03-03"
    args = sys.argv[1:]
    fields = {}
    i = 0
    while i < len(args):
        if args[i].startswith('--'):
            key = args[i][2:]
            val = args[i+1] if i+1 < len(args) else ''
            fields[key] = val
            i += 2
        else:
            i += 1

    linkedin_url = fields.pop('linkedin_url', None)
    email = fields.pop('email', None)

    if not linkedin_url and not email:
        print("Usage: python update_prospect.py --linkedin_url URL [--field value ...]")
        print("   or: python update_prospect.py --email EMAIL [--field value ...]")
        sys.exit(1)

    success = update(linkedin_url=linkedin_url, email=email, **fields)
    sys.exit(0 if success else 1)
