import datetime
import os
import pathlib
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import markdown
from dotenv import load_dotenv

load_dotenv()

# --- SECURITY BOUNDARY: Hardcoded recipient allowlist ---
ALLOWED_RECIPIENTS = {"claytalltree@gmail.com"}


def render_newspaper_html(md_text: str, date_str: str) -> str:
    body = markdown.markdown(md_text, extensions=["extra"])
    return f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="background:#f6f3eb; color:#1c1b18; font-family:Georgia,'Times New Roman',serif; max-width:780px; margin:0 auto; padding:24px; line-height:1.65;">
  <div style="border-top:4px double #1c1b18; border-bottom:4px double #1c1b18; padding:12px 0; margin-bottom:24px; text-align:center;">
    <div style="font-size:26px; font-weight:bold; letter-spacing:0.5px;">The Daily AI Security Dispatch</div>
    <div style="font-size:13px; color:#555; margin-top:4px;">{date_str} &bull; Local Intel Agent Edition</div>
  </div>
  {body}
</body>
</html>"""


def send_digest(md_path: pathlib.Path) -> None:
    sender = os.getenv("GMAIL_USER", "").strip()
    app_pw = os.getenv("GMAIL_APP_PASSWORD", "").replace(" ", "").strip()
    recipient = os.getenv("RECIPIENT_EMAIL", "claytalltree@gmail.com").strip().lower()

    if not sender or not app_pw:
        raise RuntimeError("Missing GMAIL_USER or GMAIL_APP_PASSWORD in .env")
    if recipient not in ALLOWED_RECIPIENTS:
        raise ValueError(f"Blocked email to unapproved recipient: {recipient}")

    today = datetime.date.today().isoformat()
    md_text = md_path.read_text(encoding="utf-8")
    html_body = render_newspaper_html(md_text, today)

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"The Daily AI Security Dispatch — {today}"
    msg["From"] = sender
    msg["To"] = recipient
    msg.attach(MIMEText(md_text, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as server:
        server.starttls()
        server.login(sender, app_pw)
        server.sendmail(sender, [recipient], msg.as_string())

    print(f"Emailed daily digest to {recipient}")


if __name__ == "__main__":
    today = datetime.date.today().isoformat()
    send_digest(pathlib.Path("digests") / f"{today}-ai-sec-daily.md")
