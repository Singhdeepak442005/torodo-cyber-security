# Task 6: Supplier Risk Review and Tabletop Exercise

## 1. Supplier Inventory and Grouping (Levels A, B, C)

| Supplier | Service | Passenger / Company Data | Records | Level | Reason |
| :--- | :--- | :--- | ---: | :---: | :--- |
| **CloudKuteer** | Hosting of booking system | Everything | 1,250,000 | **A** | Full access, >500,000 records, cannot work a day without it |
| **Sandesh SMS** | Sends ticket messages | Names, phone numbers, seats | 910,000 | **A** | >500,000 passenger records |
| **Payrekha** | Card and UPI payments | Payment references | 780,000 | **A** | >500,000 records, cannot work a day without it |
| **CamVaani** | CCTV storage for depots | Video of staff and passengers | 0 | **B** | Personal video data + remote access to recorders |
| **RosterMitra** | Driver rosters | Names, licence numbers, leave reasons | 310 | **B** | Personal/sensitive HR data + system login |
| **Ghar Helpdesk** | Night support calls | Names, phone numbers, complaints | 86,000 | **B** | Personal data + login to Booking Console |
| **MailPatrika** | Marketing mail | Names, mail addresses | 240,000 | **B** | Personal data + API access |
| **AuditKosh** | Yearly accounts audit | Salary and finance files | 640 | **B** | Sensitive personal/finance files by mail |
| **TyreSathi** | Tyre service | Bus numbers only | 0 | **C** | No personal data, no system access |
| **PrintWala** | Tickets and posters | None | 0 | **C** | No personal data, no system access |

## 2. Wrong Claims Found (`answers.csv` vs `evidence.csv`)

| Supplier | Question Claimed "Yes" | Evidence | Status | Finding |
| :--- | :--- | :--- | :---: | :--- |
| **Sandesh SMS** | Q6: Data deleted within 30 days after contract ends | **E02** | **Wrong** | Contract page 9 says message records are kept **24 months** after contract ends. |
| **Ghar Helpdesk** | Q1: Second step for all staff who reach our data | **E01** | **Wrong** | Floor photo shows 6 people share one login (`ghar.night`) with **no second step**. |
| **Ghar Helpdesk** | Q7: Only named people can reach our data | **E01** | **Wrong** | Shared account `ghar.night` is used by 6 people; actions are not tied to named individuals. |
| **CamVaani** | Q7: Only named people can reach our data | **E04** | **Wrong** | Logs show generic `installer` account logins from **4 different cities** in one week. |
| **RosterMitra** | Q2: Data is encrypted when stored | **E05** | **Wrong** | Help page states leave reasons are stored as **plain text** for searching. |
| **CloudKuteer** | Q4: Backups are restored as a test each year | **E06** | **Wrong** | Engineer mail: *"We have never needed a restore, so we have not tried one."* |
| **MailPatrika** | Q3: Yearly check by an independent party | **E03** | **Wrong** | Certificate expired on **31 March 2025** (>12 months old as of 30 Nov 2026). |
| **AuditKosh** | Q2: Data is encrypted when stored | **E07** | **Wrong** | Salary files are emailed with the password sent in the **next email**. |
| **Payrekha** | Q3: Yearly check by an independent party | **E08** | **Confirmed** | Independent report dated **2 September 2026** (<12 months), no major findings. |
| **CloudKuteer** | Q3: Yearly check by an independent party | **E09** | **Confirmed** | Report dated **14 May 2026** (<12 months), though old admin accounts were not removed. |
| **TyreSathi** | (No system access) | **E10** | **Confirmed** | Confirmed no system access; writes bus numbers on paper. |

## 3. Detailed Review of Top 3 Highest-Risk Suppliers

### 1. CloudKuteer (Level A — Booking System Hosting)
- **Good:** (1) Independent report from 14 May 2026 is current (E09). (2) Data is hosted in a central managed environment with modern MFA/encryption claims.
- **Problems:** (1) **Never tested a backup restore** (E06) — contradicts Q4 claim. (2) **Old admin accounts are not removed** (E09), creating major unauthorized-access risk.
- **Question:** *When will you complete a full documented restore test and confirm removal of all inactive admin accounts?*

### 2. Sandesh SMS (Level A — Ticket Messages, 910k Records)
- **Good:** (1) Supports API integration without full system access. (2) Answered yes to encryption, MFA, and 24-hour incident notice.
- **Problems:** (1) **Contract keeps records for 24 months** after end (Clause 7.3 / E02) instead of 30 days. (2) **Weak contract terms:** 7 working days to report incidents (4.2), liability capped at 1 month's fee (9.1), and audit only every 3 years at our cost (11.4).
- **Question:** *Will you amend clauses 4.2, 6.1, 7.3, and 11.4 to require 24-hour breach notification, listed sub-processors, and 30-day data deletion?*

### 3. Ghar Helpdesk (Level B — Night Support Calls, 86k Records)
- **Good:** (1) Gives night-time customer support coverage without needing card/payment access. (2) Has yearly independent check and backup restore claims.
- **Problems:** (1) **Six agents share one login (`ghar.night`) with no second step** (E01). (2) No encryption at rest or 24-hour breach notice (Q2 & Q5 = no).
- **Question:** *When can every night-support agent be moved to an individual named login with MFA?*

## 4. Risk Loss Calculation (`risks.csv` — Midpoint & 20,000-Year Lognormal Simulation)

| ID | Risk | Chance/yr | Low (INR) | High (INR) | Simple EV (INR) | Sim Avg/yr (INR) | 1-in-20 yr Loss (INR) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **R3** | Booking system away 2 days & backup fails | 0.08 | 2,500,000 | 14,000,000 | 660,000 | 554,943 | 5,046,346 |
| **R5** | CamVaani recorder used to reach depot network | 0.10 | 400,000 | 6,000,000 | 320,000 | 215,406 | 1,562,801 |
| **R1** | Sandesh SMS loses our message records | 0.12 | 600,000 | 4,200,000 | 288,000 | 227,955 | 1,823,646 |
| **R2** | Somebody uses the shared login of Ghar Helpdesk | 0.35 | 150,000 | 1,400,000 | 271,250 | 201,929 | 947,142 |
| **R6** | Marketing mail password used in Booking Console | 0.20 | 80,000 | 900,000 | 98,000 | 67,864 | 430,030 |
| **R4** | Salary files sent to the wrong person | 0.25 | 50,000 | 600,000 | 81,250 | 58,320 | 332,049 |

**Top 3 Most Expensive Risks (by annual expected loss):** **R3** (Booking system outage & failed backup), **R1** (Sandesh SMS message leak), and **R5** (CamVaani depot network pivot) — closely followed by **R2** (Ghar Helpdesk shared login).

## 5. Selected Measures (Budget: Rs 12,00,000)

| ID | Measure | Helps With | Risk Reduction | Cost (INR) | Weeks |
| :--- | :--- | :--- | ---: | ---: | ---: |
| **F1** | Own login and second step for each helpdesk agent | R2 | 70% | 1,80,000 | 4 |
| **F2** | Restore test with CloudKuteer, twice a year | R3 | 60% | 3,50,000 | 6 |
| **F3** | Separate network for recorders, remote access on demand | R5 | 80% | 4,20,000 | 8 |
| **F4** | Safe file sharing for audit and salary files | R4 | 75% | 90,000 | 3 |
| **F5** | Shorter storage of message records (contract change) | R1 | 50% | 60,000 | 12 |

- **Total First-Year Cost:** **Rs 11,00,000** (leaves **Rs 1,00,000** buffer inside the Rs 12,00,000 budget).
- **Why left out:**
  - **F6 (Rs 2,40,000):** Would push total over Rs 12,00,000; R2 is already cut by 70% via F1.
  - **F7 (Rs 24,00,000):** Alone costs double the entire budget for only 10% reduction.
  - **F8 (Rs 1,50,000):** Pushes total to Rs 12,50,000 (over budget); we already completed internal reviews for A/B suppliers.

## 6. Tabletop Exercise Story & Notes

- **Scenario:** Friday, **16:40**. A newspaper reporter calls Ghatpath Coach Lines saying passenger phone numbers are for sale online and appear to come from a ticket-messaging supplier (`Sandesh SMS`).
- **Participants / Roles:** Manager in Charge, Security Lead, Customer Care Lead, Press Spokesperson (Note-taker & Facilitator kept systems untouched).
- **Key Decisions Made:**
  1. **Security Lead** immediately pulled API traffic logs for `Sandesh SMS` and suspended non-essential API keys without alerting the potential attacker.
  2. **Manager in Charge** invoked Clause 4.2/11.4 and demanded an emergency call with Sandesh SMS leadership within 60 minutes.
  3. **Press Spokesperson** sent a brief holding statement confirming receipt of the query and stating an investigation is underway.
  4. **Customer Care** drafted a warning FAQ telling passengers Ghatpath will never ask for OTPs or card details over SMS/phone.
- **Where We Got Stuck:** Contract clause 4.2 gives Sandesh SMS **7 working days** to report incidents, and clause 9.1 caps liability at **1 month's fee** — showing we lacked immediate legal leverage and needed an out-of-hours phone tree.

## 7. One-Page Emergency Response Plan (Supplier Data Leak)

### First Hour (0–60 Minutes)
- **0–15 min:** Confirm the reporter's sample data against internal booking records (Security Lead). Do not touch production systems.
- **15–30 min:** Assemble the 4-person response team (Manager, Security, Customer Care, Press). Pause/rotate API keys or logins tied to the suspected supplier.
- **30–60 min:** Call the supplier's emergency security contact; request logs and confirmation of breach scope. Issue holding statement to the press.

### First Day (1–24 Hours)
- Identify exact fields exposed (names, phone numbers, seats, etc.) and affected date range.
- Notify legal counsel and prepare statutory/regulator notice if required.
- Switch critical messaging/operations to backup supplier or manual fallback if API remains unsafe.
- Brief call-centre and depot staff with approved Q&A before morning shift.

### Who Calls Whom
- **Security Lead → Manager in Charge:** Confirmed leak & technical containment status.
- **Manager in Charge → Legal & Supplier CEO:** Formal breach notice & log preservation demand.
- **Manager in Charge → Press Spokesperson:** Approved facts only (no speculation).
- **Customer Care → Passengers & Depots:** Safety advisory & helpdesk contact details.

### What to Tell Passengers
> *"We are investigating a report that passenger phone numbers linked to a third-party messaging partner may have been exposed. Your payment card and UPI details are NOT stored with this partner and remain safe. Please ignore any suspicious calls or messages asking for OTPs, passwords, or money. If you have questions, call our official helpline."*
