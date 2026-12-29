# Task 5: Multi-Factor Sign-In Policy and Rollout

## 1. Policy Flowchart

```text
Sign-in attempt
  -> Is account emergency-admin? --YES--> ALLOW + Alert every time
  -> Is account a service account (svc-*)? --YES--> Allowed IP & (modern protocol OR active exception)? --YES--> ALLOW | --NO--> BLOCK
  -> Old mail protocol without active exception? --YES--> BLOCK
  -> Country != India without approved travel in travel.csv? --YES--> BLOCK
  -> >=10 failed tries in last 10 min on unmanaged device? --YES--> BLOCK
  -> High app (Finance, Admin Portal, VPN)?
       --YES--> passkey/password+app? --managed--> ALLOW | --unmanaged--> ASK | --weaker--> BLOCK
  -> Normal app (Mail, Roster, Booking Console, Bus Tracking)?
       passkey/password+app --> ALLOW | password+sms --managed--> ALLOW / --unmanaged--> ASK | password only --> ASK
```

## 2. Sign-In Summary (`sign_ins.csv` — 10,362 total, 208 people)

- **By Method:** password: `5546` | password+sms: `3198` | password+app: `1296` | passkey: `322`
- **By App:** Mail: `4141` | Roster: `2178` | Booking Console: `1623` | Bus Tracking: `1202` | VPN: `825` | Finance System: `221` | Admin Portal: `172`
- **By Country:** India: `9696` | Other: `651` | Nepal: `8` (GCL172, travel 2026-11-16 to 2026-11-20) | Singapore: `7` (GCL166, travel 2026-11-23 to 2026-11-27)

## 3. Strange Sign-Ins (Foreign Without Travel)

- Total `Other` country attempts without travel approval: **651** (650 failed, **1 succeeded**).
- **Foreign sign-in that SUCCEEDED:**
  - `2026-11-24 03:15:04` | account: `GCL183` | app: `Mail` | method: `password` | device: `unknown` | ip: `192.0.2.107`

## 4. Night of 24 November 2026

- `GCL140` received **339 attempts** on 24 Nov (**336 failed**, **3 succeeded**).
- **221** of the failed attempts came from `country: Other` (`device: unknown`, starting `01:30:00`), indicating a password-spraying/brute-force attack.
- All **3 successful sign-ins** were from `India` during working hours (`06:37:02`, `09:22:35`, `09:24:06`) on normal/shared devices (`D-140`, `SHARED-6`) — likely the real employee.

## 5. Second-Step Choices (3 Groups)

| Group | Size | Recommended Second Step | Reason |
| :--- | :--- | :--- | :--- |
| **No smartphone** | 34 | **Printed one-time codes** (or SMS code on basic phone) | Works with no smartphone and costs only ₹5/person (SMS ₹30/person). |
| **Shared computer** (Depots / Call centre) | 39 | **Security key (USB)** or **Passkey via QR code** | Works on shared computers; USB security key cannot be tricked out of a person. |
| **Finance & IT / High-risk** | 26 (14 Finance + 12 IT) | **Security key (USB)** | Strongest phishing-resistant method (cannot be given away over the phone). |

## 6. Test Decisions (20 Sample Sign-Ins)

| # | Time | Account | App | Method | Country | Decision | Rule |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | `2026-11-02 02:01:00` | `svc-backup` | Admin Portal | password | India | **allow** | Rule 2: valid service account |
| 2 | `2026-11-02 08:41:00` | `GCL088` | Mail | password | India | **block** | Rule 3: old mail protocol without active exception |
| 3 | `2026-11-16 09:12:41` | `GCL172` | VPN | password | Nepal | **block** | Rule 6: high app weak method |
| 4 | `2026-11-23 13:02:46` | `GCL166` | Mail | password+sms | Singapore | **ask** | Rule 7: normal app SMS |
| 5 | `2026-11-24 03:15:04` | `GCL183` | Mail | password | Other | **block** | Rule 4: outside India without travel approval |
| 6 | `2026-11-24 01:30:00` | `GCL140` | Mail | password | Other | **block** | Rule 4: outside India without travel approval |
| 7 | `2026-11-02 10:25:07` | `GCL146` | Finance System | password+app | India | **allow** | Rule 6: high app strong method |
| 8 | `2026-11-03 02:01:00` | `svc-backup` | Admin Portal | password | India | **allow** | Rule 2: valid service account |
| 9 | `2026-11-02 09:10:02` | `GCL153` | VPN | password+sms | India | **block** | Rule 6: high app weak method |
| 10 | `2026-11-03 09:21:21` | `GCL126` | Mail | passkey | India | **allow** | Rule 7: normal app strong method |
| 11 | `2026-11-02 06:10:58` | `GCL142` | Mail | password+app | India | **allow** | Rule 7: normal app strong method |
| 12 | `2026-11-02 06:05:17` | `GCL028` | Mail | password+sms | India | **allow** | Rule 7: normal app SMS |
| 13 | `2026-11-02 06:02:26` | `GCL111` | Mail | password+sms | India | **ask** | Rule 7: normal app SMS |
| 14 | `2026-11-02 06:12:36` | `GCL092` | Roster | password | India | **ask** | Rule 7: normal app password only |
| 15 | `2026-11-02 06:26:11` | `GCL022` | Booking Console | password | India | **ask** | Rule 7: normal app password only |
| 16 | `2026-11-02 06:04:48` | `GCL141` | Bus Tracking | password+sms | India | **allow** | Rule 7: normal app SMS |
| 17 | `2026-11-02 06:03:35` | `GCL088` | Roster | password+sms | India | **allow** | Rule 7: normal app SMS |
| 18 | `2026-11-02 06:02:11` | `GCL080` | Mail | password | India | **ask** | Rule 7: normal app password only |
| 19 | `2026-11-02 06:02:22` | `GCL104` | Roster | password+sms | India | **ask** | Rule 7: normal app SMS |
| 20 | `2026-11-02 06:03:06` | `GCL130` | Mail | password | India | **ask** | Rule 7: normal app password only |

## 7. One-Page Help Guide (For Drivers & Counter Staff)

### What is changing?
- When you sign in to **Mail, Roster, Booking Console, or Bus Tracking**, you will enter your password **and one quick second step**.
- This stops hackers from entering your account even if they steal your password.

### How you will sign in
- **With a smartphone:** Approve using the **passkey/app** (or scan the QR code on a shared depot computer).
- **Without a smartphone:** Use your **SMS code** or **printed one-time code card** kept safely in your wallet.

### What if your phone is lost or replaced?
1. Call the **IT Helpdesk** immediately.
2. Never share a sign-in code over the phone. IT will verify your identity in person or through your **depot manager** before resetting your second step.
3. Use a backup printed code or temporary security key until your new phone is ready.

## 8. Four-Week Rollout Plan

| Week | Group | Goal |
| :--- | :--- | :--- |
| **Week 1** | **IT (12) + Finance (14)** | Pilot security keys & high-app rules; verify emergency-admin alert. |
| **Week 2** | **Head office (40)** | Roll out passkeys & code apps; confirm zero lockouts. |
| **Week 3** | **Call centre (64)** | Roll out shared-computer QR/security key flows. |
| **Week 4** | **Depots (78)** | Distribute printed codes / SMS options for staff without smartphones. |

**Stop / Rollback Condition:** Pause the rollout immediately if more than **5% of a group is locked out** on the first morning, or if any **service account / Finance / Admin Portal** outage occurs.
