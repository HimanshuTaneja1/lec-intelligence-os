"""
LEC Intelligence OS — CalendarEmailTool
Generates iCal-compatible calendar events and professional email drafts.
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from loguru import logger
from openai import AsyncOpenAI

from agent.state import ToolResult
from tools.base import BaseTool

_CLIENT = AsyncOpenAI(api_key=os.environ.get("OPENAI_API_KEY", ""))

_SYSTEM_PROMPT = """You are a professional assistant for LEC (London Export Corporation).
Generate either a calendar event or email draft based on the task.

For calendar events, return JSON:
{
  "type": "calendar",
  "event_title": "title",
  "date": "YYYY-MM-DD",
  "time_local": "HH:MM",
  "timezone": "Europe/London",
  "duration_hours": 1,
  "attendees": ["name1", "name2"],
  "location": "location or Teams",
  "agenda_items": ["item1", "item2"]
}

For emails, return JSON:
{
  "type": "email",
  "to": "recipient name/company",
  "subject": "email subject",
  "body": "full professional email body"
}

For tasks requiring both, return JSON with type "both" containing both event and email fields."""


def _make_ical(title: str, date: str, time_local: str, timezone: str,
               duration_hours: float, attendees: list, location: str,
               agenda_items: list) -> str:
    try:
        tz = ZoneInfo(timezone)
        start_dt = datetime.strptime(f"{date} {time_local}", "%Y-%m-%d %H:%M").replace(tzinfo=tz)
        end_dt = start_dt + timedelta(hours=duration_hours)
        start_utc = start_dt.astimezone(ZoneInfo("UTC"))
        end_utc = end_dt.astimezone(ZoneInfo("UTC"))

        agenda_text = "\\n".join(f"- {item}" for item in agenda_items)
        attendee_lines = "\n".join(
            f"ATTENDEE;CN={name}:mailto:unknown@lec.com" for name in attendees
        )

        return (
            f"BEGIN:VCALENDAR\n"
            f"VERSION:2.0\n"
            f"PRODID:-//LEC Intelligence OS//EN\n"
            f"BEGIN:VEVENT\n"
            f"DTSTART:{start_utc.strftime('%Y%m%dT%H%M%SZ')}\n"
            f"DTEND:{end_utc.strftime('%Y%m%dT%H%M%SZ')}\n"
            f"SUMMARY:{title}\n"
            f"LOCATION:{location}\n"
            f"DESCRIPTION:Agenda:\\n{agenda_text}\n"
            f"{attendee_lines}\n"
            f"END:VEVENT\n"
            f"END:VCALENDAR"
        )
    except Exception as e:
        return f"iCal generation error: {e}"


async def calendar_email_tool(task: str, step_id: int = 0) -> ToolResult:
    start = time.monotonic()
    try:
        response = await _CLIENT.chat.completions.create(
            model=os.environ.get("MODEL_FAST", "gpt-4o-mini"),
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": task},
            ],
            temperature=0.3,
            response_format={"type": "json_object"},
            max_tokens=1000,
        )
        data = json.loads(response.choices[0].message.content)
        output_parts = []

        if data.get("type") in ("calendar", "both"):
            ical = _make_ical(
                title=data.get("event_title", "LEC Meeting"),
                date=data.get("date", datetime.utcnow().strftime("%Y-%m-%d")),
                time_local=data.get("time_local", "14:00"),
                timezone=data.get("timezone", "Europe/London"),
                duration_hours=float(data.get("duration_hours", 1)),
                attendees=data.get("attendees", []),
                location=data.get("location", "London"),
                agenda_items=data.get("agenda_items", []),
            )
            output_parts.append(f"## Calendar Event\n\n```ical\n{ical}\n```")

        if data.get("type") in ("email", "both"):
            output_parts.append(
                f"## Email Draft\n\n"
                f"**To:** {data.get('to', '')}\n"
                f"**Subject:** {data.get('subject', '')}\n\n"
                f"{data.get('body', '')}"
            )

        latency = (time.monotonic() - start) * 1000
        output = "\n\n".join(output_parts) or json.dumps(data, indent=2)
        logger.info(f"CalendarEmail complete ({latency:.0f}ms) type={data.get('type')}")
        return ToolResult(
            tool_name="calendar_email", step_id=step_id,
            status="success", output=output,
            latency_ms=latency, timestamp=datetime.utcnow(),
        )
    except Exception as e:
        return ToolResult(
            tool_name="calendar_email", step_id=step_id,
            status="error", error=f"{type(e).__name__}: {e}",
            latency_ms=(time.monotonic() - start) * 1000,
            timestamp=datetime.utcnow(),
        )


class CalendarEmailTool(BaseTool):
    name = "calendar_email"
    description = (
        "Generate professional calendar events (iCal format) and email drafts. "
        "Use for scheduling meetings, drafting business correspondence, "
        "or creating partnership outreach emails for LEC divisions."
    )

    async def run(self, task: str, step_id: int = 0) -> ToolResult:
        return await calendar_email_tool(task, step_id)