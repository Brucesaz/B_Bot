import json
import os
import smtplib
import ssl
import urllib.request
from email.message import EmailMessage
from typing import Any, Dict


def notify_slack(webhook_url: str, text: str) -> Dict[str, Any]:
    try:
        req = urllib.request.Request(webhook_url, data=json.dumps({"text": text}).encode("utf-8"), method="POST")
        req.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(req, timeout=10) as resp:
            return {"ok": 200 <= resp.status < 300, "status": resp.status}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def notify_email(smtp_cfg: Dict[str, Any], to: str, subject: str, body: str) -> Dict[str, Any]:
    try:
        host = smtp_cfg.get("host", "smtp.gmail.com")
        port = int(smtp_cfg.get("port", 465))
        user = smtp_cfg.get("user")
        password = smtp_cfg.get("password")
        msg = EmailMessage()
        msg["From"] = user
        msg["To"] = to
        msg["Subject"] = subject
        msg.set_content(body)
        context = ssl.create_default_context()
        with smtplib.SMTP_SSL(host, port, context=context) as server:
            if user and password:
                server.login(user, password)
            server.send_message(msg)
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)}


