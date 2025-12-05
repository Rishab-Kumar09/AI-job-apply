"""
Configuration loader - reads from .env file
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Paths
BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "data"
COOKIES_DIR = DATA_DIR / "cookies"
RESUMES_DIR = DATA_DIR / "resumes"
DB_PATH = DATA_DIR / "jobs.db"

# Ensure directories exist
COOKIES_DIR.mkdir(parents=True, exist_ok=True)
RESUMES_DIR.mkdir(parents=True, exist_ok=True)

# LinkedIn (accepts email, phone, or username)
LINKEDIN_USERNAME = os.getenv("LINKEDIN_USERNAME", "")
LINKEDIN_PASSWORD = os.getenv("LINKEDIN_PASSWORD", "")

# Indeed
INDEED_EMAIL = os.getenv("INDEED_EMAIL", "")
INDEED_PASSWORD = os.getenv("INDEED_PASSWORD", "")

# AI Keys
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
GROK_API_KEY = os.getenv("GROK_API_KEY", "")

# Job search
JOB_TITLES = os.getenv("JOB_TITLES", "Software Engineer").split(",")
JOB_LOCATION = os.getenv("JOB_LOCATION", "United States")
REMOTE_ONLY = os.getenv("REMOTE_ONLY", "true").lower() == "true"

# Limits
LINKEDIN_DAILY_LIMIT = int(os.getenv("LINKEDIN_DAILY_LIMIT", "25"))
INDEED_DAILY_LIMIT = int(os.getenv("INDEED_DAILY_LIMIT", "25"))

# Anti-detection delays (seconds)
MIN_DELAY = 30  # Minimum wait between applications
MAX_DELAY = 90  # Maximum wait between applications

