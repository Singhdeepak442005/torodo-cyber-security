import csv
import re
from collections import defaultdict
from datetime import datetime, date, time, timedelta, timezone
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30))
REVIEW_DATE = date(2026, 11, 30)
DORMANT_CUTOFF_IST = datetime(2026, 9, 1, 0, 0, 0, tzinfo=IST)
NEW_ACCOUNT_CUTOFF = date(2026, 10, 31)  # Created before 31 Oct 2026 (>30 days)

BASE_DIR = Path(".")


def read_csv(path):
    with open(BASE_DIR / path, mode="r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def parse_date_flex(s):
    if not s or not s.strip():
        return None
    s = s.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d %b %Y", "%d %B %Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).date()
    except ValueError:
        return None


def parse_utc_to_ist(s):
    if not s or not s.strip():
        return None
    s = s.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(IST)
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M"):
            try:
                return datetime.strptime(s, fmt).replace(tzinfo=timezone.utc).astimezone(IST)
            except ValueError:
                pass
    return None


def parse_booking_ist(s):
    if not s or not s.strip():
        return None
    s = s.strip()
    for fmt in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=IST)
        except ValueError:
            pass
    return None


def normalize_name(name):
    if not name:
        return ""
    name = name.strip()
    if "," in name:
        parts = [p.strip() for p in name.split(",", 1)]
        if len(parts) == 2:
            name = f"{parts[1]} {parts[0]}"
    return re.sub(r"\s+", " ", name).lower()


def normalize_email(email):
    if not email:
        return ""
    e = email.strip().lower()
    return e.replace("@ghatpathcoaches.example", "@ghatpath.example")


def main():
    # 1. Load HR Roster (deduplicate by employee_id, keep latest join_date)
    hr_raw = read_csv("hr/hr_roster.csv")
    hr_by_id = {}
    for row in hr_raw:
        eid = row["employee_id"].strip()
        jdate = parse_date_flex(row.get("join_date", "")) or date.min
        if eid not in hr_by_id:
            hr_by_id[eid] = (jdate, row)
        else:
            if jdate >= hr_by_id[eid][0]:
                hr_by_id[eid] = (jdate, row)

    people = {}
    name_to_ids = defaultdict(list)

    for eid, (_, row) in hr_by_id.items():
        exit_d = parse_date_flex(row.get("exit_date", ""))
        status = row.get("status", "").strip()
        is_leaver = (status.lower() == "left") and (exit_d is not None and exit_d <= REVIEW_DATE)
        people[eid] = {
            "id": eid,
            "kind": "employee",
            "full_name": row.get("full_name", "").strip(),
            "role": row.get("job_title", "").strip(),
            "is_leaver": is_leaver,
            "is_expired": False,
            "exit_date": exit_d,
            "access_end": None,
            "join_date": parse_date_flex(row.get("join_date", "")),
            "access_start": None,
            "work_email": "",
        }
        name_to_ids[normalize_name(row.get("full_name", ""))].append(eid)

    # 2. Load Contractors
    contractors = read_csv("hr/contractors.csv")
    contractor_email_to_id = {}
    for row in contractors:
        cid = row["contractor_id"].strip()
        a_end = parse_date_flex(row.get("access_end", ""))
        a_start = parse_date_flex(row.get("access_start", ""))
        w_email = normalize_email(row.get("work_email", ""))
        is_expired = (a_end is not None and a_end < REVIEW_DATE)
        people[cid] = {
            "id": cid,
            "kind": "contractor",
            "full_name": row.get("full_name", "").strip(),
            "role": row.get("contractor_role", "").strip(),
            "is_leaver": False,
            "is_expired": is_expired,
            "exit_date": None,
            "access_end": a_end,
            "join_date": None,
            "access_start": a_start,
            "work_email": w_email,
        }
        if w_email:
            contractor_email_to_id[w_email] = cid
        name_to_ids[normalize_name(row.get("full_name", ""))].append(cid)

    # 3. Load Policies
    role_matrix = {}
    for row in read_csv("policy/role_matrix.csv"):
        jt = row["job_title"].strip().lower()
        role_matrix[jt] = row

    sod_rules = read_csv("policy/sod_rules.csv")
    sa_register = {}
    for row in read_csv("policy/service_accounts_register.csv"):
        key = (row["system"].strip().lower(), row["account"].strip().lower())
        sa_register[key] = row

    # 4. Load Exports
    directory = read_csv("exports/directory_accounts.csv")
    booking = read_csv("exports/booking_console_users.csv")
    finance = read_csv("exports/finance_users.csv")
    vpn_accounts = read_csv("exports/vpn_accounts.csv")
    vpn_sessions = read_csv("exports/vpn_sessions.csv")

    identity_map = []
    dir_user_to_person = {}
    dir_email_to_person = {}

    # Match Directory
    for row in directory:
        uname = row["username"].strip()
        atype = row.get("account_type", "").strip().lower()
        email = normalize_email(row.get("email", ""))
        eid = row.get("employee_id", "").strip()
        dname = row.get("display_name", "").strip()

        if atype != "user":
            identity_map.append(("directory", uname, "", "non_person"))
            continue

        pid, matched_by = "", "unmatched"
        if eid and eid in people:
            pid, matched_by = eid, "employee_id"
        elif email and email in contractor_email_to_id:
            pid, matched_by = contractor_email_to_id[email], "contractor_email"
        else:
            norm = normalize_name(dname)
            matches = name_to_ids.get(norm, [])
            if len(matches) == 1:
                pid, matched_by = matches[0], "name"

        identity_map.append(("directory", uname, pid, matched_by))
        if pid:
            dir_user_to_person[uname.lower()] = pid
            if email:
                dir_email_to_person[email] = pid

    # Match Booking Console
    booking_map = {}
    for row in booking:
        lemail = row["login_email"].strip()
        utype = row.get("user_type", "").strip().lower()
        norm_e = normalize_email(lemail)

        if utype != "staff":
            identity_map.append(("booking_console", lemail, "", "non_person"))
            continue

        pid, matched_by = "", "unmatched"
        if norm_e in dir_email_to_person:
            pid, matched_by = dir_email_to_person[norm_e], "directory_email"
        elif norm_e in contractor_email_to_id:
            pid, matched_by = contractor_email_to_id[norm_e], "contractor_email"

        identity_map.append(("booking_console", lemail, pid, matched_by))
        booking_map[lemail.lower()] = (pid, matched_by)

    # Match Finance
    finance_map = {}
    for row in finance:
        ucode = row["user_code"].strip()
        utype = row.get("type", "").strip().lower()
        if utype != "named":
            identity_map.append(("finance", ucode, "", "non_person"))
            continue

        pid, matched_by = "", "unmatched"
        # Convert GCL0042 -> GCL-0042
        m = re.match(r"^([A-Za-z]+)(\d+)$", ucode)
        cand = f"{m.group(1).upper()}-{m.group(2)}" if m else ucode
        if cand in people:
            pid, matched_by = cand, "user_code"
        elif ucode in people:
            pid, matched_by = ucode, "user_code"

        identity_map.append(("finance", ucode, pid, matched_by))
        finance_map[ucode.lower()] = (pid, matched_by)

    # Match VPN
    vpn_map = {}
    for row in vpn_accounts:
        uname = row["username"].strip()
        pid, matched_by = "", "unmatched"
        if uname.lower() in dir_user_to_person:
            pid, matched_by = dir_user_to_person[uname.lower()], "vpn_username"
        identity_map.append(("vpn", uname, pid, matched_by))
        vpn_map[uname.lower()] = (pid, matched_by)

    # Save identity_map.csv
    with open(BASE_DIR / "identity_map.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["system", "account", "person_id", "matched_by"])
        w.writerows(identity_map)

    # Index VPN sessions
    sessions_by_user = defaultdict(list)
    for s in vpn_sessions:
        u = s["username"].strip().lower()
        st_ist = parse_utc_to_ist(s.get("start_utc", ""))
        sessions_by_user[u].append((st_ist, s))

    findings = []
    fid_counter = 1

    def add_finding(ftype, rule_ref, system, account, pid, severity, evidence, action):
        nonlocal fid_counter
        findings.append({
            "finding_id": f"F-{fid_counter:03d}",
            "finding_type": ftype,
            "rule_ref": rule_ref,
            "system": system,
            "account": account,
            "person_id": pid,
            "severity": severity,
            "evidence": evidence,
            "action": action,
        })
        fid_counter += 1

    # Track active roles per person for SoD
    person_roles = defaultdict(list)  # pid -> list of (system, role, account)
    start_here_rows = []  # For START-HERE.md table

    # Build lookup for matched_by
    id_lookup = {(sys_n, acc.lower()): pid for sys_n, acc, pid, _ in identity_map}

    # --- CHECK DIRECTORY ---
    for row in directory:
        uname = row["username"].strip()
        atype = row.get("account_type", "").strip().lower()
        enabled = row.get("enabled", "").strip().upper() == "TRUE"
        last_ist = parse_utc_to_ist(row.get("last_logon_utc", ""))
        created_ist = parse_utc_to_ist(row.get("created_utc", ""))
        pid = id_lookup.get(("directory", uname.lower()), "")

        if atype != "user":
            if enabled:
                sa = sa_register.get(("directory", uname.lower()))
                if not sa:
                    add_finding("UNREGISTERED_SERVICE", "AR-7", "directory", uname, "", "Medium",
                                f"Enabled {atype} account '{uname}' is not in service_accounts_register.csv.",
                                "Register with an owner within 5 working days, or disable. In finance, replace the shared login with named accounts.")
                else:
                    owner_id = sa.get("owner_employee_id", "").strip()
                    owner = people.get(owner_id)
                    if not owner or owner["is_leaver"]:
                        add_finding("ORPHANED_OWNER", "AR-8", "directory", uname, owner_id, "Medium",
                                    f"Registered {atype} account '{uname}' owner '{owner_id}' is a leaver or missing.",
                                    "Assign a new owner within 5 working days.")
            continue

        if not pid:
            if enabled:
                add_finding("UNMATCHED_ACCOUNT", "AR-6", "directory", uname, "", "High",
                            f"Enabled directory account '{uname}' could not be matched to a single person.",
                            "Disable within 1 working day unless an owner is found and recorded.")
            continue

        p = people[pid]
        cutoff = None
        if p["is_leaver"]:
            cutoff = datetime.combine(p["exit_date"], time(23, 59, 59), tzinfo=IST)
            if enabled:
                add_finding("LEAVER_ENABLED", "AR-1", "directory", uname, pid, "High",
                            f"{p['full_name']} ({pid}) left on {p['exit_date']} but directory account '{uname}' is still enabled.",
                            "Disable within 1 working day.")
                start_here_rows.append((p["full_name"], "directory", f"Leaver (exit {p['exit_date']}) account '{uname}' still enabled", "Disable within 1 working day"))
            if last_ist and last_ist > cutoff:
                add_finding("POST_EXIT_ACTIVITY", "AR-2", "directory", uname, pid, "Critical",
                            f"Directory logon for {p['full_name']} ({pid}) at {last_ist.strftime('%Y-%m-%d %H:%M IST')} after exit date {p['exit_date']}.",
                            "Escalate to the Security Lead today as a possible incident. Disable all of the person's accounts. Keep all logs. Do not contact the former employee.")
            continue

        if p["is_expired"]:
            cutoff = datetime.combine(p["access_end"], time(23, 59, 59), tzinfo=IST)
            if enabled:
                add_finding("CONTRACTOR_EXPIRED", "AR-3", "directory", uname, pid, "High",
                            f"Contractor {p['full_name']} ({pid}) access ended {p['access_end']} but directory account '{uname}' is still enabled.",
                            "Disable within 1 working day and tell the sponsor.")
                start_here_rows.append((p["full_name"], "directory", f"Expired contractor (ended {p['access_end']}) account '{uname}' still enabled", "Disable within 1 working day and tell the sponsor"))
            if last_ist and last_ist > cutoff:
                add_finding("POST_EXIT_ACTIVITY", "AR-2", "directory", uname, pid, "Critical",
                            f"Directory logon for contractor {p['full_name']} ({pid}) at {last_ist.strftime('%Y-%m-%d %H:%M IST')} after access_end {p['access_end']}.",
                            "Escalate to the Security Lead today as a possible incident. Disable all of the person's accounts. Keep all logs. Do not contact the former employee.")
            continue

        # Dormant (AR-5)
        if enabled:
            created_d = created_ist.date() if created_ist else None
            if (last_ist is None or last_ist < DORMANT_CUTOFF_IST) and (created_d is not None and created_d < NEW_ACCOUNT_CUTOFF):
                last_str = last_ist.strftime("%Y-%m-%d %H:%M IST") if last_ist else "never"
                add_finding("DORMANT", "AR-5", "directory", uname, pid, "Low",
                            f"Enabled directory account '{uname}' last logon: {last_str} (created {created_d}).",
                            "Ask the manager to confirm the need; disable if there is no reply in 10 working days.")

    # --- CHECK BOOKING CONSOLE ---
    for row in booking:
        lemail = row["login_email"].strip()
        utype = row.get("user_type", "").strip().lower()
        status = row.get("status", "").strip()
        enabled = status.lower() in ("active", "locked")
        roles = [r.strip() for r in row.get("roles", "").split(";") if r.strip()]
        last_ist = parse_booking_ist(row.get("last_login_ist", ""))
        pid = id_lookup.get(("booking_console", lemail.lower()), "")

        if utype != "staff":
            if enabled:
                sa = sa_register.get(("booking_console", lemail.lower()))
                if not sa:
                    add_finding("UNREGISTERED_SERVICE", "AR-7", "booking_console", lemail, "", "Medium",
                                f"Enabled {utype} account '{lemail}' is not in service_accounts_register.csv.",
                                "Register with an owner within 5 working days, or disable. In finance, replace the shared login with named accounts.")
                else:
                    owner_id = sa.get("owner_employee_id", "").strip()
                    owner = people.get(owner_id)
                    if not owner or owner["is_leaver"]:
                        add_finding("ORPHANED_OWNER", "AR-8", "booking_console", lemail, owner_id, "Medium",
                                    f"Registered {utype} account '{lemail}' owner '{owner_id}' is a leaver or missing.",
                                    "Assign a new owner within 5 working days.")
            continue

        if not pid:
            if enabled:
                add_finding("UNMATCHED_ACCOUNT", "AR-6", "booking_console", lemail, "", "High",
                            f"Enabled booking_console account '{lemail}' could not be matched to a single person.",
                            "Disable within 1 working day unless an owner is found and recorded.")
            continue

        p = people[pid]
        if p["is_leaver"]:
            cutoff = datetime.combine(p["exit_date"], time(23, 59, 59), tzinfo=IST)
            if enabled:
                add_finding("LEAVER_ENABLED", "AR-1", "booking_console", lemail, pid, "High",
                            f"{p['full_name']} ({pid}) left on {p['exit_date']} but booking_console account '{lemail}' is {status}.",
                            "Disable within 1 working day.")
            if last_ist and last_ist > cutoff:
                add_finding("POST_EXIT_ACTIVITY", "AR-2", "booking_console", lemail, pid, "Critical",
                            f"Booking console login for {p['full_name']} ({pid}) at {last_ist.strftime('%Y-%m-%d %H:%M IST')} after exit date {p['exit_date']}.",
                            "Escalate to the Security Lead today as a possible incident. Disable all of the person's accounts. Keep all logs. Do not contact the former employee.")
            continue

        if p["is_expired"]:
            cutoff = datetime.combine(p["access_end"], time(23, 59, 59), tzinfo=IST)
            if enabled:
                add_finding("CONTRACTOR_EXPIRED", "AR-3", "booking_console", lemail, pid, "High",
                            f"Contractor {p['full_name']} ({pid}) access ended {p['access_end']} but booking_console account '{lemail}' is {status}.",
                            "Disable within 1 working day and tell the sponsor.")
            if last_ist and last_ist > cutoff:
                add_finding("POST_EXIT_ACTIVITY", "AR-2", "booking_console", lemail, pid, "Critical",
                            f"Booking console login for contractor {p['full_name']} ({pid}) at {last_ist.strftime('%Y-%m-%d %H:%M IST')} after access_end {p['access_end']}.",
                            "Escalate to the Security Lead today as a possible incident. Disable all of the person's accounts. Keep all logs. Do not contact the former employee.")
            continue

        if enabled:
            for r in roles:
                person_roles[pid].append(("booking_console", r, lemail))
            # Dormant AR-5
            ref_d = p["join_date"] if p["kind"] == "employee" else p["access_start"]
            if (last_ist is None or last_ist < DORMANT_CUTOFF_IST) and (ref_d is not None and ref_d < NEW_ACCOUNT_CUTOFF):
                last_str = last_ist.strftime("%Y-%m-%d %H:%M IST") if last_ist else "never"
                add_finding("DORMANT", "AR-5", "booking_console", lemail, pid, "Low",
                            f"Enabled booking_console account '{lemail}' ({status}) last login: {last_str} (start date {ref_d}).",
                            "Ask the manager to confirm the need; disable if there is no reply in 10 working days.")
            # Excess Role AR-4
            mat = role_matrix.get(p["role"].lower())
            if mat:
                allowed_raw = mat.get("booking_console", "").strip()
                if allowed_raw.lower() == "none":
                    add_finding("EXCESS_ROLE", "AR-4", "booking_console", lemail, pid, "Medium",
                                f"Role '{p['role']}' allows no booking_console access, but holds roles: {', '.join(roles)}.",
                                "Remove the extra roles within 5 working days.")
                else:
                    allowed = {x.strip().lower() for x in re.split(r"[;|,]", allowed_raw) if x.strip()}
                    excess = [r for r in roles if r.lower() not in allowed]
                    if excess:
                        add_finding("EXCESS_ROLE", "AR-4", "booking_console", lemail, pid, "Medium",
                                    f"Role '{p['role']}' has excess booking_console roles: {', '.join(excess)}.",
                                    "Remove the extra roles within 5 working days.")

    # --- CHECK FINANCE ---
    for row in finance:
        ucode = row["user_code"].strip()
        utype = row.get("type", "").strip().lower()
        enabled = row.get("active", "").strip().upper() == "Y"
        roles = [r.strip() for r in row.get("roles", "").split("|") if r.strip()]
        last_ist = parse_utc_to_ist(row.get("last_login", ""))
        pid = id_lookup.get(("finance", ucode.lower()), "")

        if utype != "named":
            if enabled:
                if utype == "shared":
                    add_finding("UNREGISTERED_SERVICE", "AR-7", "finance", ucode, "", "Medium",
                                f"Shared login '{ucode}' is enabled in finance (shared logins are never allowed in finance).",
                                "Register with an owner within 5 working days, or disable. In finance, replace the shared login with named accounts.")
                else:
                    sa = sa_register.get(("finance", ucode.lower()))
                    if not sa:
                        add_finding("UNREGISTERED_SERVICE", "AR-7", "finance", ucode, "", "Medium",
                                    f"Enabled {utype} account '{ucode}' is not in service_accounts_register.csv.",
                                    "Register with an owner within 5 working days, or disable. In finance, replace the shared login with named accounts.")
                    else:
                        owner_id = sa.get("owner_employee_id", "").strip()
                        owner = people.get(owner_id)
                        if not owner or owner["is_leaver"]:
                            add_finding("ORPHANED_OWNER", "AR-8", "finance", ucode, owner_id, "Medium",
                                        f"Registered {utype} account '{ucode}' owner '{owner_id}' is a leaver or missing.",
                                        "Assign a new owner within 5 working days.")
            continue

        if not pid:
            if enabled:
                add_finding("UNMATCHED_ACCOUNT", "AR-6", "finance", ucode, "", "High",
                            f"Enabled finance account '{ucode}' could not be matched to a single person.",
                            "Disable within 1 working day unless an owner is found and recorded.")
            continue

        p = people[pid]
        if p["is_leaver"]:
            cutoff = datetime.combine(p["exit_date"], time(23, 59, 59), tzinfo=IST)
            if enabled:
                add_finding("LEAVER_ENABLED", "AR-1", "finance", ucode, pid, "High",
                            f"{p['full_name']} ({pid}) left on {p['exit_date']} but finance account '{ucode}' is active.",
                            "Disable within 1 working day.")
            if last_ist and last_ist > cutoff:
                add_finding("POST_EXIT_ACTIVITY", "AR-2", "finance", ucode, pid, "Critical",
                            f"Finance login for {p['full_name']} ({pid}) at {last_ist.strftime('%Y-%m-%d %H:%M IST')} after exit date {p['exit_date']}.",
                            "Escalate to the Security Lead today as a possible incident. Disable all of the person's accounts. Keep all logs. Do not contact the former employee.")
            continue

        if p["is_expired"]:
            cutoff = datetime.combine(p["access_end"], time(23, 59, 59), tzinfo=IST)
            if enabled:
                add_finding("CONTRACTOR_EXPIRED", "AR-3", "finance", ucode, pid, "High",
                            f"Contractor {p['full_name']} ({pid}) access ended {p['access_end']} but finance account '{ucode}' is active.",
                            "Disable within 1 working day and tell the sponsor.")
            if last_ist and last_ist > cutoff:
                add_finding("POST_EXIT_ACTIVITY", "AR-2", "finance", ucode, pid, "Critical",
                            f"Finance login for contractor {p['full_name']} ({pid}) at {last_ist.strftime('%Y-%m-%d %H:%M IST')} after access_end {p['access_end']}.",
                            "Escalate to the Security Lead today as a possible incident. Disable all of the person's accounts. Keep all logs. Do not contact the former employee.")
            continue

        if enabled:
            for r in roles:
                person_roles[pid].append(("finance", r, ucode))
            ref_d = p["join_date"] if p["kind"] == "employee" else p["access_start"]
            if (last_ist is None or last_ist < DORMANT_CUTOFF_IST) and (ref_d is not None and ref_d < NEW_ACCOUNT_CUTOFF):
                last_str = last_ist.strftime("%Y-%m-%d %H:%M IST") if last_ist else "never"
                add_finding("DORMANT", "AR-5", "finance", ucode, pid, "Low",
                            f"Enabled finance account '{ucode}' last login: {last_str} (start date {ref_d}).",
                            "Ask the manager to confirm the need; disable if there is no reply in 10 working days.")
            mat = role_matrix.get(p["role"].lower())
            if mat:
                allowed_raw = mat.get("finance", "").strip()
                if allowed_raw.lower() == "none":
                    add_finding("EXCESS_ROLE", "AR-4", "finance", ucode, pid, "Medium",
                                f"Role '{p['role']}' allows no finance access, but holds roles: {', '.join(roles)}.",
                                "Remove the extra roles within 5 working days.")
                else:
                    allowed = {x.strip().lower() for x in re.split(r"[;|,]", allowed_raw) if x.strip()}
                    excess = [r for r in roles if r.lower() not in allowed]
                    if excess:
                        add_finding("EXCESS_ROLE", "AR-4", "finance", ucode, pid, "Medium",
                                    f"Role '{p['role']}' has excess finance roles: {', '.join(excess)}.",
                                    "Remove the extra roles within 5 working days.")

    # --- CHECK VPN ---
    for row in vpn_accounts:
        uname = row["username"].strip()
        enabled = row.get("enabled", "").strip().lower() == "yes"
        group = row.get("group", "").strip()
        created_d = parse_date_flex(row.get("created_on", ""))
        pid = id_lookup.get(("vpn", uname.lower()), "")
        user_sess = sessions_by_user.get(uname.lower(), [])

        if not pid:
            if enabled:
                add_finding("UNMATCHED_ACCOUNT", "AR-6", "vpn", uname, "", "High",
                            f"Enabled VPN account '{uname}' could not be matched to a single person.",
                            "Disable within 1 working day unless an owner is found and recorded.")
            continue

        p = people[pid]
        if p["is_leaver"]:
            cutoff = datetime.combine(p["exit_date"], time(23, 59, 59), tzinfo=IST)
            if enabled:
                add_finding("LEAVER_ENABLED", "AR-1", "vpn", uname, pid, "High",
                            f"{p['full_name']} ({pid}) left on {p['exit_date']} but VPN account '{uname}' is enabled.",
                            "Disable within 1 working day.")
                start_here_rows.append((p["full_name"], "vpn", f"Leaver (exit {p['exit_date']}) VPN '{uname}' still enabled", "Disable within 1 working day"))
            post_sess = [(st, s) for st, s in user_sess if st and st > cutoff]
            if post_sess:
                st_first, s_first = sorted(post_sess, key=lambda x: x[0])[0]
                add_finding("POST_EXIT_ACTIVITY", "AR-2", "vpn", uname, pid, "Critical",
                            f"{len(post_sess)} VPN session(s) for {p['full_name']} ({pid}) after exit date {p['exit_date']}. Earliest: {st_first.strftime('%Y-%m-%d %H:%M IST')} (IP {s_first.get('client_ip','')}).",
                            "Escalate to the Security Lead today as a possible incident. Disable all of the person's accounts. Keep all logs. Do not contact the former employee.")
            continue

        if p["is_expired"]:
            cutoff = datetime.combine(p["access_end"], time(23, 59, 59), tzinfo=IST)
            if enabled:
                add_finding("CONTRACTOR_EXPIRED", "AR-3", "vpn", uname, pid, "High",
                            f"Contractor {p['full_name']} ({pid}) access ended {p['access_end']} but VPN account '{uname}' is enabled.",
                            "Disable within 1 working day and tell the sponsor.")
                start_here_rows.append((p["full_name"], "vpn", f"Expired contractor (ended {p['access_end']}) VPN '{uname}' still enabled", "Disable within 1 working day and tell the sponsor"))
            post_sess = [(st, s) for st, s in user_sess if st and st > cutoff]
            if post_sess:
                st_first, s_first = sorted(post_sess, key=lambda x: x[0])[0]
                add_finding("POST_EXIT_ACTIVITY", "AR-2", "vpn", uname, pid, "Critical",
                            f"{len(post_sess)} VPN session(s) for contractor {p['full_name']} ({pid}) after access_end {p['access_end']}. Earliest: {st_first.strftime('%Y-%m-%d %H:%M IST')} (IP {s_first.get('client_ip','')}).",
                            "Escalate to the Security Lead today as a possible incident. Disable all of the person's accounts. Keep all logs. Do not contact the former employee.")
            continue

        if enabled:
            if group:
                person_roles[pid].append(("vpn", group, uname))
            if (not user_sess) and (created_d is not None and created_d < NEW_ACCOUNT_CUTOFF):
                add_finding("DORMANT", "AR-5", "vpn", uname, pid, "Low",
                            f"Enabled VPN account '{uname}' has no sessions since 1 September 2026 (created {created_d}).",
                            "Ask the manager to confirm the need; disable if there is no reply in 10 working days.")
            mat = role_matrix.get(p["role"].lower())
            if mat:
                allowed_raw = mat.get("vpn", "").strip()
                if allowed_raw.lower() == "none":
                    add_finding("EXCESS_ROLE", "AR-4", "vpn", uname, pid, "Medium",
                                f"Role '{p['role']}' allows no VPN access, but holds group '{group}'.",
                                "Remove the extra roles within 5 working days.")
                else:
                    allowed = {x.strip().lower() for x in re.split(r"[;|,]", allowed_raw) if x.strip()}
                    if group and group.lower() not in allowed:
                        add_finding("EXCESS_ROLE", "AR-4", "vpn", uname, pid, "Medium",
                                    f"Role '{p['role']}' has excess VPN group: {group}.",
                                    "Remove the extra roles within 5 working days.")

    # --- CHECK SOD RULES ---
    for rule in sod_rules:
        rid = rule["rule_id"].strip()
        sys_a, role_a = rule["system_a"].strip().lower(), rule["role_a"].strip().lower()
        sys_b, role_b = rule["system_b"].strip().lower(), rule["role_b"].strip().lower()
        for pid, held in person_roles.items():
            p = people[pid]
            if p["is_leaver"] or p["is_expired"]:
                continue
            acc_a = [acc for s, r, acc in held if s == sys_a and r.lower() == role_a]
            acc_b = [acc for s, r, acc in held if s == sys_b and r.lower() == role_b]
            if acc_a and acc_b:
                sys_col = sys_a if sys_a == sys_b else f"{sys_a}+{sys_b}"
                if sys_a == sys_b:
                    acc_col = acc_a[0]
                else:
                    # booking login first if involved
                    if sys_a == "booking_console":
                        acc_col = f"{acc_a[0]};{acc_b[0]}"
                    elif sys_b == "booking_console":
                        acc_col = f"{acc_b[0]};{acc_a[0]}"
                    else:
                        acc_col = f"{acc_a[0]};{acc_b[0]}"
                add_finding("SOD_CONFLICT", rid, sys_col, acc_col, pid, "High",
                            f"{p['full_name']} ({pid}) holds both '{role_a}' ({sys_a}) and '{role_b}' ({sys_b}).",
                            "Remove one of the two roles, or record a signed exception with a compensating control.")

    # Save findings.csv
    fieldnames = ["finding_id", "finding_type", "rule_ref", "system", "account", "person_id", "evidence", "severity", "action"]
    with open(BASE_DIR / "findings.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(findings)

    # Save START-HERE summary
    with open(BASE_DIR / "START-HERE-SUMMARY.md", "w", encoding="utf-8") as f:
        f.write("# Task 2: Quarterly User Access Review\n\n")
        f.write("| person | system | problem | what to do |\n")
        f.write("|---|---|---|---|\n")
        for person, sys_n, prob, todo in start_here_rows:
            f.write(f"| {person} | {sys_n} | {prob} | {todo} |\n")
        f.write("\n## Message to IT Team\n\n")
        f.write("Hi IT team,\n\n")
        f.write("I completed the Q3 2026-27 User Access Review (as of 30 November 2026). The most urgent items are any **post-exit activity** and **enabled accounts for leavers and expired contractors** listed above, as they allow unauthorized access to company systems and should be disabled within 1 working day (with post-exit activity escalated to the Security Lead immediately while preserving logs).\n\n")
        f.write("Please let me know once these are actioned or if you need any details.\n")

    print(f"Done! Generated identity_map.csv ({len(identity_map)} rows), findings.csv ({len(findings)} rows), and START-HERE-SUMMARY.md.")


if __name__ == "__main__":
    main()