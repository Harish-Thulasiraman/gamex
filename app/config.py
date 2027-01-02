import os

from dotenv import load_dotenv

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY is missing. Check your .env file.")

COOKIE_SECURE = os.getenv("COOKIE_SECURE", "true").lower() == "true"
TOKEN_HOURS = 24


# Without a Brevo key, codes are printed in the terminal. Only allowed locally.
BREVO_API_KEY = os.getenv("BREVO_API_KEY")
EMAIL_FROM = os.getenv("EMAIL_FROM")
if COOKIE_SECURE and not BREVO_API_KEY:
    raise RuntimeError("BREVO_API_KEY is missing. Check your .env file.")
if BREVO_API_KEY and not EMAIL_FROM:
    raise RuntimeError("EMAIL_FROM is missing. Check your .env file.")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing. Check your .env file.")

TAVILY_API_KEY = os.getenv("TAVILY_API_KEY")
if not TAVILY_API_KEY:
    raise RuntimeError("TAVILY_API_KEY is missing. Check your .env file.")

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
GEMINI_BACKUP_MODEL = os.getenv("GEMINI_BACKUP_MODEL", "gemini-3.1-flash-lite")
