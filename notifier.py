"""Real NGO notification helpers: Gmail SMTP, WhatsApp deep-links, and Google Maps navigation."""

from email.message import EmailMessage
import smtplib
from urllib.parse import quote


def send_email_notification(
    sender_email: str,
    app_password: str,
    recipient_email: str,
    subject: str,
    body: str,
) -> tuple[bool, str]:
    """Send an actual email alert via Gmail SMTP SSL."""
    if not sender_email.strip() or not app_password.strip():
        return False, "Enter Sender Gmail & App Password in the sidebar to send live emails."
    if not recipient_email.strip() or recipient_email.endswith("@example.com"):
        return False, f"Invalid/demo NGO email ({recipient_email}). Add a real NGO email to deliver."

    msg = EmailMessage()
    msg["From"] = sender_email.strip()
    msg["To"] = recipient_email.strip()
    msg["Subject"] = subject
    msg["Reply-To"] = sender_email.strip()
    msg.set_content(body)

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=10) as smtp:
            smtp.login(sender_email.strip(), app_password.strip())
            smtp.send_message(msg)
        return True, f"Real email delivered to {recipient_email}"
    except Exception as exc:
        return False, f"Email failed: {exc}"


def build_whatsapp_link(phone: str, message: str) -> str:
    """Create a clickable wa.me link pre-filled with the pickup alert."""
    digits = "".join(ch for ch in phone if ch.isdigit())
    if len(digits) == 10:
        digits = "91" + digits
    if not digits:
        return f"https://wa.me/?text={quote(message)}"
    return f"https://wa.me/{digits}?text={quote(message)}"


def build_google_maps_route_url(ordered_route: list) -> str:
    """Create a multi-stop Google Maps turn-by-turn navigation link for pickup drivers."""
    if len(ordered_route) < 2:
        return ""
    origin = f"{ordered_route[0]['lat']},{ordered_route[0]['lon']}"
    destination = f"{ordered_route[-1]['lat']},{ordered_route[-1]['lon']}"
    url = f"https://www.google.com/maps/dir/?api=1&origin={origin}&destination={destination}&travelmode=driving"
    if len(ordered_route) > 2:
        waypoints = "|".join(f"{s['lat']},{s['lon']}" for s in ordered_route[1:-1])
        url += f"&waypoints={quote(waypoints)}"
    return url
