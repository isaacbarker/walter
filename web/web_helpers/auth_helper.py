import os
from dotenv import load_dotenv, find_dotenv

# Checks the client is properly authenticated with the correct token

# Environment Variables
load_dotenv(find_dotenv(".env"))
PROBE_AUTH_TOKEN  = os.getenv("PROBE_AUTH_TOKEN")

# Authenticator
def is_authenticated(auth_header):
    return auth_header == f"Bearer {PROBE_AUTH_TOKEN}"