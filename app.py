import os
import base64
from bs4 import BeautifulSoup
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from smolagents import LiteLLMModel
from smolagents import ToolCallingAgent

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

    model = LiteLLMModel(
        max_tokens=2096,
        temperature=0.5,
        model_id="anthropic/claude-sonnet-4-6" # it is possible that this model may be overloaded
    )

    agent = ToolCallingAgent(
        model=model,
        verbosity_level=0,
        tools=[] ## add your tools here (don't remove final answer)
    )

    print("Emails starting from most recent\n")

    rejection_count = 0
    interview_request_count = 0
    submission_confirmation_count = 0
    follow_up_count = 0
    miscellaneous_count = 0
    applications = []

    for index, i in enumerate(emails):
        category = ""
        company = ""
        role = ""

        
        result = agent.run(f"""You are classifying job application emails. Clasify this email into exactly one of the following categories:
                           - rejection
                           - interview request
                           - submission confirmation
                           - follow up needed
                           - miscellaneous
                           
                           Collect the company name and role name as well. 

                           Then provide a one sentence explanation.
                           
                           Format your response like this:
                           Category: <category>
                           Company: <company name>
                           Role: <role name>
                           Reason: <one sentence>
                            
                           Subject: {i['subject']} 
                           From: {i['from']} 
                           Body: {i['body']}""")
        
        lines = result.split("\n")
        for line in lines:

            if line.startswith("Category:"):
                category = line.replace("Category:", "").strip()

                if category == "rejection":
                    rejection_count += 1
                elif category == "interview request":
                    interview_request_count += 1
                elif category == "submission confirmation":
                    submission_confirmation_count += 1
                elif category == "follow up needed":
                    follow_up_count += 1
                elif category == "miscellaneous":
                    miscellaneous_count += 1

            elif line.startswith("Company:"):
                company = line.replace("Company:", "").strip()

            elif line.startswith("Role:"):
                role = line.replace("Role:", "").strip()

        applications.append({"company": company, 
                             "role": role, 
                             "category": category
                             })

        
        
        print(f"Email {index + 1}:\n{result}\n")

    grouped_applications = {}
    for app in applications:
        cat = app["category"]

        if cat not in grouped_applications:
            grouped_applications[cat] = []

        grouped_applications[cat].append(app)

    print("===== Job Application Report =====")

    for category, apps in grouped_applications.items():
        print(category)
        for app in apps:
            print(f"- {app['company']}, {app['role']}")
