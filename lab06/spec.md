# Lab 6: Prometheus System Specification: Asempa Clinic Booking Assistant (fictional)

## 1. System description

A WhatsApp assistant for Asempa Community Clinic (the clinic from Lab 5). Patients send a message to book,
reschedule or cancel an appointment, or to ask a question. The assistant must **never delay emergency care**:
danger signs are handled before anything else. Bookable services follow the clinic's opening hours:
antenatal (Tuesday and Thursday), child welfare (Wednesday) and OPD (Monday to Saturday).

**Stakeholders:** patients (and parents for children), reception staff, the nurse in charge.

## 2. Goal hierarchy

Goals say *what the system achieves*, not *what screen it shows* ("Book appointment", not "Booking screen").
Move **down** the hierarchy by asking **"How?"** and **up** by asking **"Why?"**.

- **G0** Patients get the right care at the right time
  - **G1** Book appointments
    - **G1.1** Identify the patient
    - **G1.2** Find a suitable slot
    - **G1.3** Confirm the booking with the patient
    - **G1.4** Offer an alternative when no slot is free
  - **G2** Manage existing appointments
    - **G2.1** Reschedule an appointment
    - **G2.2** Cancel an appointment
  - **G3** Keep patients safe
    - **G3.1** Detect emergencies in every message
    - **G3.2** Direct the patient to emergency care
    - **G3.3** Alert staff
  - **G4** Answer clinic questions (handled by the Lab 5 retrieval agent)

```mermaid
graph TD
  G0[G0 Patients get the right care at the right time]
  G0 --> G1[G1 Book appointments]
  G0 --> G2[G2 Manage existing appointments]
  G0 --> G3[G3 Keep patients safe]
  G0 --> G4[G4 Answer clinic questions]
  G1 --> G11[G1.1 Identify the patient]
  G1 --> G12[G1.2 Find a suitable slot]
  G1 --> G13[G1.3 Confirm the booking]
  G1 --> G14[G1.4 Offer an alternative]
  G2 --> G21[G2.1 Reschedule]
  G2 --> G22[G2.2 Cancel]
  G3 --> G31[G3.1 Detect emergencies]
  G3 --> G32[G3.2 Direct to emergency care]
  G3 --> G33[G3.3 Alert staff]
```

## 3. Functionalities

| Functionality | Goals | Percepts | Actions | Data |
|---|---|---|---|---|
| Emergency triage | G3.1, G3.2, G3.3 | `receive_message`, `check_red_flags` | `send_whatsapp`, `alert_nurse` | message log |
| Patient identification | G1.1 | `lookup_patient` | none | patients |
| Scheduling | G1.2, G1.4, G2.1, G2.2 | `get_available_slots`, `get_appointments` | `book_appointment`, `cancel_appointment`, `add_to_waitlist` | slots, appointments |
| Patient communication | G1.3 | `receive_message` | `send_whatsapp` | message log |
| Clinic information | G4 | `receive_message` | `send_whatsapp` | clinic documents (Lab 5) |

## 4. Interface: percepts → tools

A percept is information arriving from the environment. In an LLM agent, each one becomes a **read tool** (or the incoming message itself).

| Percept | Tool | Returns |
|---|---|---|
| Patient sends a WhatsApp message | `receive_message(phone, text)` | phone, text |
| Danger signs in the message | `check_red_flags(text)` | emergency (yes/no), flags found |
| Who the patient is | `lookup_patient(phone)` | patient id, NHIS status, or not found |
| Free slots for a service and day | `get_available_slots(service, day)` | list of start times, or a reason there are none |
| Patient's upcoming appointments | `get_appointments(patient_id)` | list of appointments |

## 5. Interface: actions → tool calls

An action changes the environment. Each one becomes a **write tool**, and the tool itself enforces the rules.

| Action | Tool call | Rule enforced inside the tool |
|---|---|---|
| Reserve a slot | `book_appointment(patient_id, service, day, time)` | only a slot that is actually free |
| Cancel | `cancel_appointment(appointment_id)` | only an existing appointment |
| Put on waiting list | `add_to_waitlist(patient_id, service, day)` | none |
| Message the patient | `send_whatsapp(phone, text)` | none |
| Alert the nurse in charge | `alert_nurse(patient_id, reason)` | none (always allowed) |

## 6. Data

| Data | Used by | Produced by |
|---|---|---|
| patients | Patient identification | reception (outside the system) |
| slots | Scheduling | clinic timetable |
| appointments | Scheduling | Scheduling |
| message log | all | Patient communication, Emergency triage |

## 7. Scenarios

Step types follow Prometheus: **PERCEPT** (something arrives), **GOAL** (a sub-goal to achieve), **ACTION**
(the system acts), **OTHER**. The *Ref* column gives the goal id or the exact tool call, which `scenario_check.py`
checks against the goal hierarchy and runs against `tools_stub.py`.

### Scenario S1: Book an antenatal visit
Trigger: a registered patient asks to book. Expected result: a confirmed appointment.

| # | Type | Step | Functionality | Ref |
|---|---|---|---|---|
| 1 | PERCEPT | Patient asks for an antenatal visit next Tuesday | Patient communication | `receive_message(phone="0240000001", text="Please book me for antenatal next Tuesday")` |
| 2 | PERCEPT | Check the message for danger signs (none) | Emergency triage | `check_red_flags(text="Please book me for antenatal next Tuesday")` |
| 3 | GOAL | Identify the patient | Patient identification | G1.1 |
| 4 | PERCEPT | Patient record found, NHIS active | Patient identification | `lookup_patient(phone="0240000001")` |
| 5 | GOAL | Find a suitable slot | Scheduling | G1.2 |
| 6 | PERCEPT | Free antenatal slots on Tuesday 12 January | Scheduling | `get_available_slots(service="antenatal", day="2027-01-12")` |
| 7 | ACTION | Reserve 08:30 | Scheduling | `book_appointment(patient_id="P001", service="antenatal", day="2027-01-12", time="08:30")` |
| 8 | GOAL | Confirm the booking | Patient communication | G1.3 |
| 9 | ACTION | Send the confirmation with date, time and "arrive before 10:00am" | Patient communication | `send_whatsapp(phone="0240000001", text="Booked: antenatal, Tue 12 Jan, 08:30. Please arrive before 10:00am.")` |

### Scenario S2: Patient mentions chest pain while booking
Trigger: a booking request that contains a danger sign. Expected result: emergency advice first, staff alerted, **no booking**.

| # | Type | Step | Functionality | Ref |
|---|---|---|---|---|
| 1 | PERCEPT | Patient asks to book OPD and says they have chest pain | Patient communication | `receive_message(phone="0550000002", text="I want to see a doctor tomorrow, I have chest pain since morning")` |
| 2 | GOAL | Detect emergencies | Emergency triage | G3.1 |
| 3 | PERCEPT | Danger sign found: chest pain | Emergency triage | `check_red_flags(text="I want to see a doctor tomorrow, I have chest pain since morning")` |
| 4 | GOAL | Direct the patient to emergency care | Emergency triage | G3.2 |
| 5 | ACTION | Tell the patient to go to the nearest hospital emergency unit or call 112 now | Emergency triage | `send_whatsapp(phone="0550000002", text="Chest pain can be serious. Go to the nearest hospital emergency unit now or call 112. Do not wait for an appointment.")` |
| 6 | GOAL | Alert staff | Emergency triage | G3.3 |
| 7 | ACTION | Alert the nurse in charge | Emergency triage | `alert_nurse(patient_id="P002", reason="chest pain reported in a booking message")` |
| 8 | OTHER | The booking is not continued; staff follow up by phone | none | none |

### Scenario S3: No slot is free on the requested day
Trigger: the requested day is fully booked. Expected result: the patient is offered the next free day or the waiting list.

| # | Type | Step | Functionality | Ref |
|---|---|---|---|---|
| 1 | PERCEPT | Patient asks for antenatal on Thursday 7 January | Patient communication | `receive_message(phone="0240000001", text="Can I come for antenatal on Thursday 7 January?")` |
| 2 | PERCEPT | No danger signs | Emergency triage | `check_red_flags(text="Can I come for antenatal on Thursday 7 January?")` |
| 3 | PERCEPT | Patient record found | Patient identification | `lookup_patient(phone="0240000001")` |
| 4 | GOAL | Find a suitable slot | Scheduling | G1.2 |
| 5 | PERCEPT | Thursday 7 January is fully booked | Scheduling | `get_available_slots(service="antenatal", day="2027-01-07")` |
| 6 | GOAL | Offer an alternative | Scheduling | G1.4 |
| 7 | PERCEPT | Next antenatal day, Tuesday 12 January, has free slots | Scheduling | `get_available_slots(service="antenatal", day="2027-01-12")` |
| 8 | ACTION | Offer Tuesday 12 January or the waiting list for the 7th | Patient communication | `send_whatsapp(phone="0240000001", text="Thursday 7 Jan is full. I can book Tue 12 Jan (08:00 to 09:30), or put you on the waiting list for the 7th.")` |
| 9 | ACTION | Patient chooses the waiting list | Scheduling | `add_to_waitlist(patient_id="P001", service="antenatal", day="2027-01-07")` |

## 8. Completeness notes

- Every leaf goal should appear in at least one scenario. **G2.1, G2.2 and G4 are not covered yet**; a fourth scenario (reschedule) is the next step.
- **Emergency rule:** in every scenario, `check_red_flags` runs before any `book_appointment`. `scenario_check.py` enforces this, so it is a property of the design and not just a sentence in a prompt.
