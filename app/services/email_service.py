from typing import List, Optional, Dict, Any
from jinja2 import Environment, FileSystemLoader, select_autoescape
from pathlib import Path
import aiosmtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from app.core.config import settings


class EmailService:
    def __init__(self):
        template_dir = Path(__file__).parent.parent / "templates" / "emails"
        self.jinja_env = Environment(
            loader=FileSystemLoader(template_dir), autoescape=select_autoescape(["html", "xml"])
        )

    def render_template(self, template_name: str, context: Dict[str, Any]) -> str:
        context.setdefault("app_name", settings.APP_NAME)
        context.setdefault("year", datetime.now().year)
        template = self.jinja_env.get_template(template_name)
        return template.render(**context)

    async def send_email(
        self,
        to_email: str,
        subject: str,
        html_content: str,
        from_email: Optional[str] = None,
        from_name: Optional[str] = None,
    ):
        if settings.TESTING or settings.ENVIRONMENT == "development":
            print(f"[TEST MODE] Email to {to_email}: {subject}")
            return

        print(f"Sending email to {to_email}: {subject}")
        return
        from_email = from_email or settings.EMAIL_FROM
        from_name = from_name or settings.EMAIL_FROM_NAME

        if settings.EMAIL_PROVIDER == "smtp":
            await self._send_smtp(to_email, subject, html_content, from_email, from_name)
        elif settings.EMAIL_PROVIDER == "sendgrid":
            await self._send_sendgrid(to_email, subject, html_content, from_email, from_name)
        elif settings.EMAIL_PROVIDER == "aws_ses":
            await self._send_aws_ses(to_email, subject, html_content, from_email, from_name)
        else:
            raise ValueError(f"Unsupported email provider: {settings.EMAIL_PROVIDER}")

    async def _send_smtp(
        self,
        to_email: str,
        subject: str,
        html_content: str,
        from_email: str,
        from_name: str,
    ):
        message = MIMEMultipart("alternative")
        message["Subject"] = subject
        message["From"] = f"{from_name} <{from_email}>"
        message["To"] = to_email

        html_part = MIMEText(html_content, "html")
        message.attach(html_part)

        await aiosmtplib.send(
            message,
            hostname=settings.SMTP_HOST,
            port=settings.SMTP_PORT,
            username=settings.SMTP_USER,
            password=settings.SMTP_PASSWORD,
            use_tls=settings.SMTP_TLS,
        )

    async def _send_sendgrid(
        self,
        to_email: str,
        subject: str,
        html_content: str,
        from_email: str,
        from_name: str,
    ):
        import httpx

        async with httpx.AsyncClient() as client:
            response = await client.post(
                "https://api.sendgrid.com/v3/mail/send",
                headers={
                    "Authorization": f"Bearer {settings.SENDGRID_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "personalizations": [{"to": [{"email": to_email}]}],
                    "from": {"email": from_email, "name": from_name},
                    "subject": subject,
                    "content": [{"type": "text/html", "value": html_content}],
                },
            )
            response.raise_for_status()

    async def _send_aws_ses(
        self,
        to_email: str,
        subject: str,
        html_content: str,
        from_email: str,
        from_name: str,
    ):
        import boto3

        client = boto3.client(
            "ses",
            region_name=settings.AWS_SES_REGION,
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        )

        client.send_email(
            Source=f"{from_name} <{from_email}>",
            Destination={"ToAddresses": [to_email]},
            Message={
                "Subject": {"Data": subject},
                "Body": {"Html": {"Data": html_content}},
            },
        )

    async def send_invitation_email(
        self,
        to_email: str,
        tenant_name: str,
        invited_by: str,
        invitation_token: str,
        role_name: Optional[str] = None,
    ):
        invitation_url = f"{settings.FRONTEND_URL}/accept-invitation?token={invitation_token}"

        html_content = self.render_template(
            "invitation.html",
            {
                "tenant_name": tenant_name,
                "invited_by": invited_by,
                "invitation_url": invitation_url,
                "role_name": role_name,
            },
        )

        await self.send_email(
            to_email=to_email,
            subject=f"You've been invited to join {tenant_name}",
            html_content=html_content,
        )

    async def send_welcome_email(
        self,
        to_email: str,
        username: str,
        tenant_name: str,
    ):
        dashboard_url = f"{settings.FRONTEND_URL}/dashboard"

        html_content = self.render_template(
            "welcome.html",
            {
                "username": username,
                "tenant_name": tenant_name,
                "dashboard_url": dashboard_url,
            },
        )

        await self.send_email(
            to_email=to_email,
            subject=f"Welcome to {tenant_name}!",
            html_content=html_content,
        )

    async def send_password_reset_email(
        self,
        to_email: str,
        username: str,
        reset_token: str,
    ):
        reset_url = f"{settings.FRONTEND_URL}/reset-password?token={reset_token}"

        html_content = self.render_template(
            "password_reset.html",
            {
                "username": username,
                "reset_url": reset_url,
            },
        )

        await self.send_email(
            to_email=to_email,
            subject="Password Reset Request",
            html_content=html_content,
        )


email_service = EmailService()
