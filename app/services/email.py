import logging

import requests

from app.config import BREVO_API_KEY, EMAIL_FROM

logger = logging.getLogger(__name__)

SEND_URL = "https://api.brevo.com/v3/smtp/email"


def send_code(email: str, code: str) -> None:
    if not BREVO_API_KEY:
        print(f"[DEV] Verification code for {email}: {code}")
        return
    try:
        response = requests.post(
            SEND_URL,
            headers={"api-key": BREVO_API_KEY},
            json={
                "sender": {"name": "GAMEX", "email": EMAIL_FROM},
                "to": [{"email": email}],
                "subject": "Your GAMEX verification code",
                "textContent": (
                    f"Your GAMEX verification code is {code}\n\n"
                    "It works for 10 minutes. If you did not sign up for GAMEX, "
                    "you can ignore this email."
                ),
            },
            timeout=15,
        )
        response.raise_for_status()
    except requests.RequestException as error:
        # The user can press Resend, so this must not break sign-up
        logger.error("Could not send a verification email: %s", error)