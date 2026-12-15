from datetime import datetime
import os
from typing import List, Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from langchain_core.tools import tool

SCOPES = ["https://googleapis.com"]


def _get_calendar_service():
  """Authenticate and return the Google Calendar API service."""
  creds = None
  if os.path.exists("token.json"):
    creds = Credentials.from_authorized_user_file("token.json", SCOPES)
  if not creds or not creds.valid:
    if creds and creds.expired and creds.refresh_token:
      creds.refresh(Request())
    else:
      flow = InstalledAppFlow.from_client_secrets_file(
          "credentials.json", SCOPES
      )
      creds = flow.run_local_server(port=0)
    with open("token.json", "w") as token:
      token.write(creds.to_json())
  return build("calendar", "v3", credentials=creds)


def _check_conflicts(
    service, start_iso: str, end_iso: str, exclude_event_id: str = None
) -> list:
  """Check if any existing events overlap with [start_iso, end_iso]."""
  events_result = (
      service.events()
      .list(
          calendarId="primary",
          timeMin=start_iso,
          timeMax=end_iso,
          singleEvents=True,
          orderBy="startTime",
      )
      .execute()
  )
  conflicts = []
  for event in events_result.get("items", []):
    if exclude_event_id and event["id"] == exclude_event_id:
      continue
    start = event["start"].get("dateTime", event["start"].get("date"))
    end = event["end"].get("dateTime", event["end"].get("date"))
    conflicts.append(
        f"- '{event.get('summary', 'No Title')}' ({start} to {end}) [ID:"
        f" {event['id']}]"
    )
  return conflicts


@tool
def list_calendar_events(
    time_min_iso: str, time_max_iso: str, max_results: int = 20
) -> str:
  """List all events in the user's Google Calendar within a time range.

  Args:
      time_min_iso: Start of range in ISO 8601 format with timezone offset (e.g.
        '2026-12-14T00:00:00+07:00').
      time_max_iso: End of range in ISO 8601 format with timezone offset (e.g.
        '2026-12-21T23:59:59+07:00').
      max_results: Max events to return.
  """
  service = _get_calendar_service()
  events_result = (
      service.events()
      .list(
          calendarId="primary",
          timeMin=time_min_iso,
          timeMax=time_max_iso,
          maxResults=max_results,
          singleEvents=True,
          orderBy="startTime",
      )
      .execute()
  )
  events = events_result.get("items", [])
  if not events:
    return "No events found in that time range."

  output = []
  for e in events:
    start = e["start"].get("dateTime", e["start"].get("date"))
    end = e["end"].get("dateTime", e["end"].get("date"))
    attendees = [a["email"] for a in e.get("attendees", [])]
    att_str = f" | Attendees: {', '.join(attendees)}" if attendees else ""
    output.append(
        f"ID: {e['id']} | {e.get('summary', 'Untitled')} | {start} ->"
        f" {end}{att_str}"
    )
  return "\n".join(output)


@tool
def create_calendar_event(
    summary: str,
    start_iso: str,
    end_iso: str,
    description: str = "",
    attendee_emails: Optional[List[str]] = None,
    force_if_conflict: bool = False,
) -> str:
  """Create a new Google Calendar event and invite participants.

  Checks for any conflicts first unless force_if_conflict=True.

  Args:
      summary: Title of the event.
      start_iso: Start time in ISO 8601 format with timezone offset (e.g.
        '2026-12-15T14:00:00+07:00').
      end_iso: End time in ISO 8601 format with timezone offset (e.g.
        '2026-12-15T15:00:00+07:00').
      description: Optional notes/agenda.
      attendee_emails: Optional list of participant emails to invite (e.g.
        ['alice@example.com']).
      force_if_conflict: Set to True ONLY if the user explicitly confirms they
        want to double-book over a conflict.
  """
  service = _get_calendar_service()

  if not force_if_conflict:
    conflicts = _check_conflicts(service, start_iso, end_iso)
    if conflicts:
      return (
          "CONFLICT DETECTED! The following events overlap with that time:\n"
          + "\n".join(conflicts)
          + "\nAsk the user if they want to reschedule or force-book with"
          " force_if_conflict=True."
      )

  event_body = {
      "summary": summary,
      "description": description,
      "start": {"dateTime": start_iso},
      "end": {"dateTime": end_iso},
  }
  if attendee_emails:
    event_body["attendees"] = [{"email": email} for email in attendee_emails]

  # sendUpdates="all" ensures Google Calendar emails invitations to all participants
  created = (
      service.events()
      .insert(calendarId="primary", body=event_body, sendUpdates="all")
      .execute()
  )
  return (
      f"Event created: '{created.get('summary')}' (ID: {created['id']}) | Link:"
      f" {created.get('htmlLink')}"
  )


@tool
def update_calendar_event(
    event_id: str,
    summary: Optional[str] = None,
    start_iso: Optional[str] = None,
    end_iso: Optional[str] = None,
    description: Optional[str] = None,
    attendee_emails: Optional[List[str]] = None,
    force_if_conflict: bool = False,
) -> str:
  """Update or reschedule an existing Google Calendar event (or add/change participants).
  Always call list_calendar_events first to get the exact event_id.
  """
  service = _get_calendar_service()
  event = (
      service.events().get(calendarId="primary", eventId=event_id).execute()
  )

  new_start = start_iso or event["start"].get("dateTime")
  new_end = end_iso or event["end"].get("dateTime")

  if (start_iso or end_iso) and not force_if_conflict:
    conflicts = _check_conflicts(
        service, new_start, new_end, exclude_event_id=event_id
    )
    if conflicts:
      return (
          "CONFLICT DETECTED when rescheduling:\n"
          + "\n".join(conflicts)
          + "\nAsk the user if they want to pick another time or set"
          " force_if_conflict=True."
      )

  if summary:
    event["summary"] = summary
  if description is not None:
    event["description"] = description
  if start_iso:
    event["start"] = {"dateTime": start_iso}
  if end_iso:
    event["end"] = {"dateTime": end_iso}
  if attendee_emails is not None:
    event["attendees"] = [{"email": email} for email in attendee_emails]

  updated = (
      service.events()
      .update(
          calendarId="primary",
          eventId=event_id,
          body=event,
          sendUpdates="all",
      )
      .execute()
  )
  return (
      f"Event updated: '{updated.get('summary')}' (ID: {updated['id']}) | New"
      f" time: {updated['start'].get('dateTime')}"
  )


@tool
def delete_calendar_event(event_id: str) -> str:
  """Delete a Google Calendar event by its event_id (notifies participants).
  Always call list_calendar_events first to find the exact event_id.
  """
  service = _get_calendar_service()
  service.events().delete(
      calendarId="primary", eventId=event_id, sendUpdates="all"
  ).execute()
  return f"Successfully deleted event with ID: {event_id}."