import os
import base64
from bs4 import BeautifulSoup
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


def get_gmail_credentials():
    creds = None

    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())

        else:
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)

        with open("token.json", "w") as token_file:
            token_file.write(creds.to_json())

    return creds


def get_email_body(email):
    
    email_payload = email["payload"]
    email_body_text_plain = ""

    if email_payload["body"].get("data"):

        if email_payload["mimeType"] == "text/plain":
            email_body_text_plain = base64.urlsafe_b64decode(email_payload["body"].get("data")).decode("utf-8")
        
        elif email_payload["mimeType"] == "text/html":
            email_body_text_plain = BeautifulSoup(
                base64.urlsafe_b64decode(email_payload["body"].get("data")).decode("utf-8"),
                "html.parser"
            ).get_text()


    elif email_payload["parts"]:

        for part in email_payload["parts"]:
            if part["mimeType"] == "text/plain":
                email_body_text_plain = base64.urlsafe_b64decode(part["body"].get("data")).decode("utf-8")

            elif part["mimeType"] == "text/html":
                email_body_text_plain = BeautifulSoup(
                    base64.urlsafe_b64decode(part["body"].get("data")).decode("utf-8"),
                    "html.parser"
                ).get_text()

    return email_body_text_plain
        
    
def fetch_emails(service):
    results = service.users().messages().list(userId="me", maxResults = 10, q="in:inbox").execute()
    messages = results.get("messages", [])

    emails = []
    
    for message in messages:
        email = service.users().messages().get(userId="me", id=message["id"]).execute()
        
        email_subject = ""
        email_from = ""

        for i in email["payload"]["headers"]:
            if i["name"] == "Subject":
                email_subject = i["value"]

            elif i["name"] == "From":
                email_from = i["value"]

        email_body_text = get_email_body(email)
        emails.append({"subject": email_subject, 
                       "from": email_from, 
                       "body": email_body_text
                    })

    return emails


if __name__ == "__main__":
    creds = get_gmail_credentials()
    print("Authentication successful.\n")

    service = build("gmail", "v1", credentials=creds)
    emails = fetch_emails(service)

    print("Emails starting from most recent\n")

    for index, i in enumerate(emails):
        if i["subject"] or i["from"]:
            print("Email " + str(index + 1) + ":\nSubject: " + i["subject"] + ", From: " + i["from"] + "\n" + "Body: \n" + i["body"] + "\n")
            print("-------------------------------------------------------------------------------------------------------------------------\n")




