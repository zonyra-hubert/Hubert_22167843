"""Lab 6: stub tools for the Asempa Clinic booking assistant (fictional data).

Prometheus percepts become READ tools (the agent perceives the world by calling them),
and Prometheus actions become WRITE tools (the agent changes the world by calling them).
The stubs return fake data, so scenarios can be checked before any real system exists.
"""
from __future__ import annotations

import re
from datetime import date

TOOLS: dict[str, callable] = {}


def percept(fn):
    """Mark a tool as a percept (read-only: it tells the agent something about the world)."""
    fn.kind = "percept"
    TOOLS[fn.__name__] = fn
    return fn


def action(fn):
    """Mark a tool as an action (it changes something outside the agent)."""
    fn.kind = "action"
    TOOLS[fn.__name__] = fn
    return fn


# ------------------------------------------------------------------ fake data
PATIENTS = {
    "0240000001": {"id": "P001", "name": "Patient A", "nhis_active": True},
    "0550000002": {"id": "P002", "name": "Patient B", "nhis_active": False},
}
APPOINTMENTS = {"A100": {"patient_id": "P001", "service": "antenatal", "date": "2027-01-05", "time": "08:30"}}
FULLY_BOOKED = {("antenatal", "2027-01-07")}  # used by the "no slot" scenario

# Which weekdays each service runs (0 = Monday), and its bookable start times (from Lab 5 opening hours)
SERVICE_DAYS = {"antenatal": {1, 3}, "child_welfare": {2}, "opd": {0, 1, 2, 3, 4, 5}}
SERVICE_TIMES = {"antenatal": ["08:00", "08:30", "09:00", "09:30"],
                 "child_welfare": ["08:00", "09:00", "10:00", "11:00"],
                 "opd": ["08:00", "10:00", "12:00", "14:00"]}
RED_FLAGS = ["chest pain", "difficulty breathing", "can't breathe", "severe bleeding", "bleeding heavily",
             "seizure", "convulsion", "unconscious", "fainted", "serious injury"]


# ------------------------------------------------------------------ percepts (read tools)
@percept
def receive_message(phone: str, text: str) -> dict:
    """The incoming WhatsApp message that starts every scenario."""
    return {"phone": phone, "text": text}


@percept
def check_red_flags(text: str) -> dict:
    """Danger signs in the patient's own words. Plain keyword code, so it cannot be talked out of it."""
    lower = text.lower()
    found = [f for f in RED_FLAGS if re.search(rf"\b{re.escape(f)}\b", lower)]
    return {"emergency": bool(found), "flags": found}


@percept
def lookup_patient(phone: str) -> dict:
    """The patient record for a phone number, or found=False for a new patient."""
    record = PATIENTS.get(phone)
    return {"found": bool(record), **(record or {})}


@percept
def get_available_slots(service: str, day: str) -> dict:
    """Free start times for a service on a date (YYYY-MM-DD)."""
    if service not in SERVICE_DAYS:
        return {"ok": False, "error": f"unknown service {service!r}"}
    weekday = date.fromisoformat(day).weekday()
    if weekday not in SERVICE_DAYS[service]:
        return {"ok": True, "slots": [], "reason": f"{service} does not run on that day"}
    if (service, day) in FULLY_BOOKED:
        return {"ok": True, "slots": [], "reason": "fully booked"}
    return {"ok": True, "slots": SERVICE_TIMES[service]}


@percept
def get_appointments(patient_id: str) -> dict:
    """The patient's upcoming appointments."""
    return {"appointments": [{"id": k, **v} for k, v in APPOINTMENTS.items() if v["patient_id"] == patient_id]}


# ------------------------------------------------------------------ actions (write tools)
@action
def book_appointment(patient_id: str, service: str, day: str, time: str) -> dict:
    """Reserve a slot. Refuses a time that get_available_slots would not offer."""
    if time not in get_available_slots(service, day).get("slots", []):
        return {"ok": False, "error": "slot not available"}
    new_id = f"A{100 + len(APPOINTMENTS) + 1}"
    APPOINTMENTS[new_id] = {"patient_id": patient_id, "service": service, "date": day, "time": time}
    return {"ok": True, "appointment_id": new_id}


@action
def cancel_appointment(appointment_id: str) -> dict:
    return {"ok": APPOINTMENTS.pop(appointment_id, None) is not None}


@action
def add_to_waitlist(patient_id: str, service: str, day: str) -> dict:
    return {"ok": True, "position": 3}


@action
def send_whatsapp(phone: str, text: str) -> dict:
    """Reply to or remind the patient."""
    return {"ok": True, "sent_to": phone, "chars": len(text)}


@action
def alert_nurse(patient_id: str, reason: str) -> dict:
    """Notify the nurse in charge immediately (emergency or a patient who needs a human)."""
    return {"ok": True, "alerted": "nurse in charge", "reason": reason}
