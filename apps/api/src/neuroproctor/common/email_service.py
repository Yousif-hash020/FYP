"""Secure Email Dispatch and Development Outbox Service.

Provides:
1. Environment-driven SMTP delivery for production deployments.
2. Secure file-backed & in-memory development outbox when SMTP is unconfigured.
3. Accurate delivery telemetry without false claims of real transport.
4. Cryptographic invitation delivery formatting with expiration notices.
"""

from __future__ import annotations

import json
import logging
import os
import smtplib
from datetime import UTC, datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field

from neuroproctor.common.config import get_settings

logger = logging.getLogger("neuroproctor.email")

ROOT_DIR = Path(__file__).resolve().parents[4]
OUTBOX_DIR = ROOT_DIR / "artifacts" / "email_outbox"


class OutboxEmail(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex)
    to_email: str
    recipient_name: str
    subject: str
    text_content: str
    html_content: str
    activation_url: str | None = None
    expires_at_iso: str | None = None
    delivery_mode: str  # "simulated_dev_outbox" or "smtp"
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class EmailService:
    """Manages invitation and notification email delivery."""

    _instance: EmailService | None = None
    _in_memory_outbox: list[OutboxEmail] = []

    def __init__(self) -> None:
        self.settings = get_settings()
        OUTBOX_DIR.mkdir(parents=True, exist_ok=True)

    @classmethod
    def get_instance(cls) -> EmailService:
        if cls._instance is None:
            cls._instance = EmailService()
        return cls._instance

    @classmethod
    def reset_instance(cls) -> None:
        cls._instance = None
        cls._in_memory_outbox = []

    @classmethod
    def get_outbox(cls) -> list[OutboxEmail]:
        return list(cls._in_memory_outbox)

    @classmethod
    def clear_outbox(cls) -> None:
        cls._in_memory_outbox.clear()

    async def send_invigilator_invitation(
        self,
        to_email: str,
        full_name: str,
        activation_url: str,
        expires_at: datetime,
    ) -> OutboxEmail:
        """Dispatches or simulates the secure Invigilator onboarding invitation."""
        subject = "Invitation to Join NeuroProctor Examination Intelligence Platform"
        expires_str = expires_at.strftime("%Y-%m-%d %H:%M:%S UTC")

        text_content = (
            f"Hello {full_name},\n\n"
            f"You have been invited by your University Administrator to join the NeuroProctor "
            f"AI Examination Intelligence platform as an official Examination Invigilator.\n\n"
            f"To activate your account and configure your secure password, please visit the following link:\n"
            f"{activation_url}\n\n"
            f"This single-use invitation link will expire at {expires_str}.\n"
            f"If you did not expect this invitation, please contact your university examinations office.\n\n"
            f"— The NeuroProctor Security Team"
        )

        html_content = (
            f"<div style='font-family: sans-serif; max-width: 600px; margin: 0 auto; padding: 20px; border: 1px solid #e0e0e0;'>"
            f"<h2 style='color: #111;'>NeuroProctor Platform Invitation</h2>"
            f"<p>Hello <strong>{full_name}</strong>,</p>"
            f"<p>You have been registered as an Examination Invigilator by your University Administrator.</p>"
            f"<p>Please click the button below to set up your password and activate your account:</p>"
            f"<p style='margin: 25px 0;'>"
            f"<a href='{activation_url}' style='background-color: #000; color: #fff; padding: 12px 24px; text-decoration: none; font-weight: bold; display: inline-block;'>"
            f"Activate Invigilator Account"
            f"</a>"
            f"</p>"
            f"<p style='color: #666; font-size: 13px;'>Or copy and paste this link into your browser:<br/><code>{activation_url}</code></p>"
            f"<p style='color: #888; font-size: 12px; margin-top: 30px; border-top: 1px solid #eee; padding-top: 10px;'>"
            f"This link expires at {expires_str}. Passwords are never sent over email."
            f"</p>"
            f"</div>"
        )

        smtp_host = os.environ.get("SMTP_HOST", getattr(self.settings, "smtp_host", None))

        if smtp_host:
            # Production SMTP delivery path
            try:
                msg = MIMEMultipart("alternative")
                msg["Subject"] = subject
                msg["From"] = os.environ.get("SMTP_FROM", getattr(self.settings, "smtp_from", "noreply@neuroproctor.edu"))
                msg["To"] = to_email
                msg.attach(MIMEText(text_content, "plain"))
                msg.attach(MIMEText(html_content, "html"))

                port = int(os.environ.get("SMTP_PORT", getattr(self.settings, "smtp_port", 587)))
                user = os.environ.get("SMTP_USER", getattr(self.settings, "smtp_user", None))
                password = os.environ.get("SMTP_PASSWORD", getattr(self.settings, "smtp_password", None))

                with smtplib.SMTP(smtp_host, port) as server:
                    server.starttls()
                    if user and password:
                        server.login(user, password)
                    server.send_message(msg)

                outbox_entry = OutboxEmail(
                    to_email=to_email,
                    recipient_name=full_name,
                    subject=subject,
                    text_content=text_content,
                    html_content=html_content,
                    activation_url=activation_url,
                    expires_at_iso=expires_at.isoformat(),
                    delivery_mode="smtp",
                )
                logger.info(
                    "AUDIT SUCCESS [EMAIL_SENT_SMTP]: Invigilator invitation delivered to %s via SMTP host %s",
                    to_email,
                    smtp_host,
                )
                return outbox_entry
            except Exception as exc:
                logger.error(
                    "AUDIT FAILURE [EMAIL_DELIVERY_FAILED]: Failed to send invitation to %s via SMTP: %s",
                    to_email,
                    exc,
                )
                raise

        # Development / Sandbox Outbox Mode (No SMTP configured)
        outbox_entry = OutboxEmail(
            to_email=to_email,
            recipient_name=full_name,
            subject=subject,
            text_content=text_content,
            html_content=html_content,
            activation_url=activation_url,
            expires_at_iso=expires_at.isoformat(),
            delivery_mode="simulated_dev_outbox",
        )

        self._in_memory_outbox.append(outbox_entry)

        # Write to JSON file in artifacts/email_outbox
        try:
            filename = f"invite_{outbox_entry.id}_{to_email.replace('@', '_at_')}.json"
            (OUTBOX_DIR / filename).write_text(outbox_entry.model_dump_json(indent=2), encoding="utf-8")
        except Exception as exc:
            logger.warning("Could not persist outbox json: %s", exc)

        logger.info(
            "AUDIT ALERT [EMAIL_OUTBOX_SIMULATED]: Secure invitation for %s captured in development outbox. Activation URL: %s",
            to_email,
            activation_url,
        )
        return outbox_entry

    async def _deliver(
        self,
        to_email: str,
        recipient_name: str,
        subject: str,
        text_content: str,
        html_content: str,
        prefix: str = "notify",
    ) -> OutboxEmail:
        smtp_host = os.environ.get("SMTP_HOST", getattr(self.settings, "smtp_host", None))
        if smtp_host:
            try:
                msg = MIMEMultipart("alternative")
                msg["Subject"] = subject
                msg["From"] = os.environ.get(
                    "SMTP_FROM", getattr(self.settings, "smtp_from", "noreply@neuroproctor.edu")
                )
                msg["To"] = to_email
                msg.attach(MIMEText(text_content, "plain"))
                msg.attach(MIMEText(html_content, "html"))

                port = int(os.environ.get("SMTP_PORT", getattr(self.settings, "smtp_port", 587)))
                user = os.environ.get("SMTP_USER", getattr(self.settings, "smtp_user", None))
                password = os.environ.get("SMTP_PASSWORD", getattr(self.settings, "smtp_password", None))

                with smtplib.SMTP(smtp_host, port) as server:
                    server.starttls()
                    if user and password:
                        server.login(user, password)
                    server.send_message(msg)

                outbox_entry = OutboxEmail(
                    to_email=to_email,
                    recipient_name=recipient_name,
                    subject=subject,
                    text_content=text_content,
                    html_content=html_content,
                    delivery_mode="smtp",
                )
                logger.info(
                    "AUDIT SUCCESS [EMAIL_SENT_SMTP]: Notification '%s' delivered to %s via SMTP host %s",
                    subject,
                    to_email,
                    smtp_host,
                )
                return outbox_entry
            except Exception as exc:
                logger.error(
                    "AUDIT FAILURE [EMAIL_DELIVERY_FAILED]: Failed to deliver email to %s via SMTP: %s",
                    to_email,
                    exc,
                )
                raise

        outbox_entry = OutboxEmail(
            to_email=to_email,
            recipient_name=recipient_name,
            subject=subject,
            text_content=text_content,
            html_content=html_content,
            delivery_mode="simulated_dev_outbox",
        )
        self._in_memory_outbox.append(outbox_entry)
        try:
            filename = f"{prefix}_{outbox_entry.id}_{to_email.replace('@', '_at_')}.json"
            (OUTBOX_DIR / filename).write_text(outbox_entry.model_dump_json(indent=2), encoding="utf-8")
        except Exception as exc:
            logger.warning("Could not persist outbox json: %s", exc)

        logger.info(
            "AUDIT ALERT [EMAIL_OUTBOX_SIMULATED]: Notification '%s' for %s captured in development outbox.",
            subject,
            to_email,
        )
        return outbox_entry

    async def send_assignment_notification(
        self,
        to_email: str,
        recipient_name: str,
        session_title: str,
        exam_title: str,
        scheduled_start: str,
        scheduled_end: str,
        student_count: int,
    ) -> OutboxEmail:
        subject = f"New Examination Assignment: {session_title}"
        text_content = (
            f"Hello {recipient_name},\n\n"
            f"You have been assigned as the primary invigilator for examination session:\n"
            f"Session: {session_title}\n"
            f"Exam: {exam_title}\n"
            f"Scheduled Start: {scheduled_start}\n"
            f"Scheduled End: {scheduled_end}\n"
            f"Enrolled Students: {student_count}\n\n"
            f"Please log in to your NeuroProctor dashboard to accept or decline this assignment.\n\n"
            f"— NeuroProctor Examinations Office"
        )
        html_content = (
            f"<div style='font-family: sans-serif; padding: 20px; border: 1px solid #e0e0e0;'>"
            f"<h2>New Examination Assignment</h2>"
            f"<p>Hello <strong>{recipient_name}</strong>,</p>"
            f"<p>You have been assigned as primary invigilator for <strong>{session_title}</strong>.</p>"
            f"<ul>"
            f"<li><strong>Exam:</strong> {exam_title}</li>"
            f"<li><strong>Start:</strong> {scheduled_start}</li>"
            f"<li><strong>End:</strong> {scheduled_end}</li>"
            f"<li><strong>Enrolled Students:</strong> {student_count}</li>"
            f"</ul>"
            f"<p>Please review and accept or decline this assignment in your portal.</p>"
            f"</div>"
        )
        return await self._deliver(to_email, recipient_name, subject, text_content, html_content, prefix="assign")

    async def send_assignment_accepted_notification(
        self,
        admin_email: str,
        invigilator_name: str,
        session_title: str,
    ) -> OutboxEmail:
        subject = f"Assignment Accepted: {session_title} by {invigilator_name}"
        text_content = (
            f"Invigilator {invigilator_name} has accepted assignment for session '{session_title}'.\n"
            f"Status is now ACCEPTED. Invigilator is authorized to monitor session when active."
        )
        html_content = (
            f"<div style='font-family: sans-serif; padding: 20px;'>"
            f"<h3>Assignment Accepted</h3>"
            f"<p>Invigilator <strong>{invigilator_name}</strong> accepted assignment for <strong>{session_title}</strong>.</p>"
            f"</div>"
        )
        return await self._deliver(admin_email, "Administrator", subject, text_content, html_content, prefix="accept")

    async def send_assignment_declined_notification(
        self,
        admin_email: str,
        invigilator_name: str,
        session_title: str,
        decline_reason: str | None = None,
    ) -> OutboxEmail:
        subject = f"ALERT: Assignment Declined: {session_title} by {invigilator_name}"
        reason_txt = f"Reason given: {decline_reason}" if decline_reason else "No reason provided."
        text_content = (
            f"Invigilator {invigilator_name} has declined assignment for session '{session_title}'.\n"
            f"{reason_txt}\n\n"
            f"Action Required: Please reassign this session to another active invigilator."
        )
        html_content = (
            f"<div style='font-family: sans-serif; padding: 20px; border: 1px solid #d9534f;'>"
            f"<h3 style='color: #d9534f;'>ALERT: Assignment Declined</h3>"
            f"<p>Invigilator <strong>{invigilator_name}</strong> declined assignment for <strong>{session_title}</strong>.</p>"
            f"<p><strong>{reason_txt}</strong></p>"
            f"<p>Please reassign this session immediately.</p>"
            f"</div>"
        )
        return await self._deliver(admin_email, "Administrator", subject, text_content, html_content, prefix="decline")

    async def send_reassignment_notification(
        self,
        to_email: str,
        recipient_name: str,
        session_title: str,
        exam_title: str,
        scheduled_start: str,
        scheduled_end: str,
        student_count: int,
    ) -> OutboxEmail:
        subject = f"Reassigned Examination Session: {session_title}"
        text_content = (
            f"Hello {recipient_name},\n\n"
            f"An examination session has been reassigned to you as primary invigilator:\n"
            f"Session: {session_title}\n"
            f"Exam: {exam_title}\n"
            f"Scheduled Start: {scheduled_start}\n"
            f"Scheduled End: {scheduled_end}\n"
            f"Enrolled Students: {student_count}\n\n"
            f"Please log in to your NeuroProctor dashboard to accept or decline this assignment.\n\n"
            f"— NeuroProctor Examinations Office"
        )
        html_content = (
            f"<div style='font-family: sans-serif; padding: 20px; border: 1px solid #e0e0e0;'>"
            f"<h2>Reassigned Examination Session</h2>"
            f"<p>Hello <strong>{recipient_name}</strong>,</p>"
            f"<p>You have been reassigned as primary invigilator for <strong>{session_title}</strong>.</p>"
            f"<ul>"
            f"<li><strong>Exam:</strong> {exam_title}</li>"
            f"<li><strong>Start:</strong> {scheduled_start}</li>"
            f"<li><strong>End:</strong> {scheduled_end}</li>"
            f"<li><strong>Enrolled Students:</strong> {student_count}</li>"
            f"</ul>"
            f"<p>Please review and accept or decline this assignment in your portal.</p>"
            f"</div>"
        )
        return await self._deliver(to_email, recipient_name, subject, text_content, html_content, prefix="reassign")
