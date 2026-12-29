"""The triage pipeline: VULN-POLICY.md sections 4 to 11."""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

from . import cvss, feeds, purl, sbom, versions

PLAN_DATE = date(2026, 12, 1)
SLA_DAYS = {"P1": 7, "P2": 30, "P3": 90, "P4": 180}

FINDINGS_COLUMNS = [
    "app", "component", "ecosystem", "installed_version", "advisory_id", "aliases", "cvss_score",
    "severity_band", "exploitation", "exposure", "criticality", "vex_status", "priority", "ticket_id",
    "ticket_action", "first_detected", "due_date", "overdue",
]
CLOSE_COLUMNS = ["ticket_id", "app", "component", "advisory_id", "reason"]
UPGRADE_COLUMNS = [
    "app", "component", "ecosystem", "installed_version", "target_version", "advisories_fixed",
    "highest_priority", "major_upgrade",
]


def _in_range(ecosystem: str, version: str, rg: dict) -> bool:
    intro = rg.get("introduced")
    if intro and intro != "0":
        if versions.compare(ecosystem, version, intro) < 0:
            return False
    fixed = rg.get("fixed")
    if fixed:
        if versions.compare(ecosystem, version, fixed) >= 0:
            return False
    last_aff = rg.get("last_affected")
    if last_aff:
        if versions.compare(ecosystem, version, last_aff) > 0:
            return False
    return True


def is_affected(advisory: dict, ecosystem: str, package: str, version: str) -> bool:
    if advisory.get("withdrawn"):
        return False
    if advisory.get("ecosystem") != ecosystem:
        return False
    if versions.normalise_name(ecosystem, advisory.get("package", "")) != versions.normalise_name(ecosystem, package):
        return False
    if version in advisory.get("versions", []):
        return True
    for rg in advisory.get("ranges", []):
        if _in_range(ecosystem, version, rg):
            return True
    return False


def exploitation(
    group_ids: list[str],
    exploited_rows: list[dict],
    maturity_rows: list[dict],
    plan_date: date = PLAN_DATE,
) -> str:
    """Return 'active', 'poc' or 'none'."""
    id_set = set(group_ids)
    for row in exploited_rows:
        if row.get("advisory_id") in id_set:
            d_str = row.get("date_added", "").strip()
            if not d_str or date.fromisoformat(d_str) <= plan_date:
                return "active"
    for row in maturity_rows:
        if row.get("advisory_id") in id_set:
            if row.get("maturity", "").strip().lower() in {"poc", "weaponized", "active"}:
                return "poc"
    return "none"


def vex_decision(
    app: str,
    ecosystem: str,
    package: str,
    version: str,
    group_ids: list[str],
    statements: list[dict],
) -> str:
    """Return 'not_affected', 'invalid', 'affected', 'under_investigation' or 'none'."""
    id_set = set(group_ids)
    norm_pkg = versions.normalise_name(ecosystem, package)
    matched = []
    for st in statements:
        if st.get("app") and st["app"] != app:
            continue
        vid = st.get("vulnerability", {}).get("name") if isinstance(st.get("vulnerability"), dict) else st.get("vulnerability")
        if vid not in id_set:
            continue
        products = st.get("products", [])
        if products:
            hit = False
            for prod in products:
                pid = prod.get("@id", prod) if isinstance(prod, dict) else prod
                if isinstance(pid, str) and pid.startswith("pkg:"):
                    pp = purl.parse_purl(pid)
                    if (
                        pp["ecosystem"] == ecosystem
                        and versions.normalise_name(ecosystem, purl.package_name(pp)) == norm_pkg
                        and (pp["version"] is None or versions.compare(ecosystem, pp["version"], version) == 0)
                    ):
                        hit = True
                        break
            if not hit:
                continue
        matched.append(st)
    if not matched:
        return "none"
    st = matched[-1]
    status = st.get("status", "none")
    if status == "not_affected":
        if st.get("justification"):
            return "not_affected"
        return "invalid"
    return status


def priority(exploitation_level: str, exposure: str, band: str, criticality: str) -> int:
    """Return 1, 2, 3 or 4."""
    internet = exposure.lower() == "internet"
    if exploitation_level == "active":
        p = 1 if internet else 2
    elif exploitation_level == "poc" and internet and band in {"critical", "high"}:
        p = 1
    elif band == "critical":
        p = 1 if internet else 2
    elif band == "high":
        p = 2 if internet else 3
    elif band == "medium":
        p = 3 if internet else 4
    else:
        p = 4
    if criticality.lower() == "mission-critical" and p > 1:
        p -= 1
    return p


def ticket_decision(ticket: dict | None, plan_date: date = PLAN_DATE) -> tuple[str, date | None]:
    """Return (ticket_action, first_detected) for an actionable finding."""
    if ticket is None:
        return "NEW", plan_date
    status = ticket.get("status", "").strip().lower()
    opened = date.fromisoformat(ticket["opened_on"]) if ticket.get("opened_on") else plan_date
    if status == "open":
        return "EXISTING", opened
    if status == "fixed":
        return "REOPEN", plan_date
    if status == "risk_accepted":
        exc_until = date.fromisoformat(ticket["exception_until"]) if ticket.get("exception_until") else None
        if exc_until and exc_until >= plan_date:
            return "EXCEPTION_ACTIVE", opened
        return "EXCEPTION_EXPIRED", plan_date
    return "EXISTING", opened


def _major_version(ecosystem: str, v: str) -> int:
    s = v.strip().lstrip("v")
    if ecosystem == "osdeb" and ":" in s:
        s = s.split(":", 1)[1]
    digits = []
    for ch in s:
        if ch.isdigit():
            digits.append(ch)
        else:
            break
    return int("".join(digits)) if digits else 0


def upgrade_target(
    ecosystem: str,
    package: str,
    installed: str,
    releases: list[str],
    advisories_for_package: list[dict],
) -> str | None:
    candidates = []
    for r in releases:
        try:
            if versions.compare(ecosystem, r, installed) <= 0:
                continue
            if versions.is_prerelease(ecosystem, r):
                continue
        except Exception:
            continue
        candidates.append(r)
    candidates.sort(key=lambda x: _cmp_key(ecosystem, x))
    for cand in candidates:
        still_vuln = any(is_affected(adv, ecosystem, package, cand) for adv in advisories_for_package)
        if not still_vuln:
            return cand
    return None


def _cmp_key(ecosystem: str, v: str):
    if ecosystem == "pyreg":
        return versions._pep440_key(v)
    if ecosystem == "jsreg":
        na, pa = versions._semver_parts(v)
        return (na, 1 if not pa else 0, tuple(int(x) if x.isdigit() else x for x in pa))
    return versions._deb_split(v)


def _read_csv(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _write_csv(path: Path, columns: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns)
        w.writeheader()
        w.writerows(rows)


def run(kit: Path, out: Path) -> dict:
    """Read the kit, write out/findings.csv, out/tickets_to_close.csv, out/upgrade_plan.csv
    and out/summary.json. Return the summary dict."""
    out.mkdir(parents=True, exist_ok=True)

    opa = feeds.load_opa(kit / "advisories" / "opa-feed.json")
    sec = feeds.load_sec(kit / "advisories" / "sec-bulletins.csv")
    all_advs = opa + sec
    withdrawn_skipped = sum(1 for a in all_advs if a.get("withdrawn"))
    withdrawn_ids = {a["id"] for a in all_advs if a.get("withdrawn")}
    groups = feeds.alias_groups(all_advs)
    id_to_primary = {aid: primary for primary, members in groups.items() for aid in members}
    advs_by_primary: dict[str, list[dict]] = defaultdict(list)
    for adv in all_advs:
        advs_by_primary[id_to_primary[adv["id"]]].append(adv)

    exploited_rows = _read_csv(kit / "advisories" / "exploited.csv")
    maturity_rows = _read_csv(kit / "advisories" / "exploit_maturity.csv")
    assets = {r["app"]: r for r in _read_csv(kit / "assets.csv")}
    tickets = _read_csv(kit / "tickets" / "tickets_last_quarter.csv")
    releases_map: dict[tuple[str, str], list[str]] = defaultdict(list)
    for r in _read_csv(kit / "registry" / "releases.csv"):
        eco = r.get("ecosystem", "").strip()
        pkg = versions.normalise_name(eco, r.get("package", "").strip())
        ver = r.get("version", "").strip()
        if eco and pkg and ver:
            releases_map[(eco, pkg)].append(ver)

    vex_statements: list[dict] = []
    vex_dir = kit / "vex"
    if vex_dir.is_dir():
        for vf in sorted(vex_dir.glob("*.vex.json")):
            doc = json.loads(vf.read_text(encoding="utf-8"))
            app_hint = vf.name.replace(".vex.json", "")
            for st in doc.get("statements", []):
                st = dict(st)
                st.setdefault("app", app_hint)
                vex_statements.append(st)

    ticket_by_key: dict[tuple[str, str, str], dict] = {}
    for t in tickets:
        primary = id_to_primary.get(t["advisory_id"], t["advisory_id"])
        ticket_by_key[(t["app"], t["component"], primary)] = t

    findings: list[dict] = []
    actionable_ticket_ids: set[str] = set()
    vex_not_affected_ticket_ids: set[str] = set()
    upgrade_groups: dict[tuple[str, str, str, str], list[dict]] = defaultdict(list)
    components_total = 0
    unversioned_components: list[str] = []

    for app_name, asset in assets.items():
        sbom_path = kit / asset["sbom_file"]
        _, comps = sbom.load_components(sbom_path)
        components_total += len(comps)
        for comp in comps:
            if not comp.get("version"):
                unversioned_components.append(f"{app_name}:{comp.get('name', 'unknown')}")
                continue
            if not comp.get("purl"):
                continue
            pp = purl.parse_purl(comp["purl"])
            eco = pp["ecosystem"]
            pkg = purl.package_name(pp)
            inst_ver = pp["version"] or comp["version"]
            for primary, members in groups.items():
                padvs = advs_by_primary[primary]
                if not any(is_affected(a, eco, pkg, inst_ver) for a in padvs):
                    continue
                score: float | None = None
                for a in padvs:
                    if a.get("vector"):
                        sc = cvss.base_score(a["vector"])
                        if score is None or sc > score:
                            score = sc
                band = cvss.severity_band(score)
                expl = exploitation(members, exploited_rows, maturity_rows, PLAN_DATE)
                vex_st = vex_decision(app_name, eco, pkg, inst_ver, members, vex_statements)
                tk = ticket_by_key.get((app_name, pkg, primary))

                if vex_st == "not_affected":
                    prio_str = "-"
                    action = "NOT_AFFECTED"
                    first_det_str = ""
                    due_str = ""
                    overdue_str = "no"
                    if tk:
                        vex_not_affected_ticket_ids.add(tk["ticket_id"])
                else:
                    prio = priority(expl, asset["exposure"], band, asset["criticality"])
                    prio_str = f"P{prio}"
                    action, first_det = ticket_decision(tk, PLAN_DATE)
                    if action == "EXCEPTION_ACTIVE":
                        due = None
                    else:
                        due = first_det + timedelta(days=SLA_DAYS[prio_str]) if first_det else None
                    first_det_str = first_det.isoformat() if first_det else ""
                    due_str = due.isoformat() if due else ""
                    overdue_str = "yes" if (due is not None and due < PLAN_DATE) else "no"
                    if tk:
                        actionable_ticket_ids.add(tk["ticket_id"])
                    upgrade_groups[(app_name, pkg, eco, inst_ver)].append(
                        {"primary": primary, "priority": prio_str, "advs": padvs}
                    )

                aliases_sorted = sorted(m for m in members if m != primary)
                findings.append({
                    "app": app_name,
                    "component": pkg,
                    "ecosystem": eco,
                    "installed_version": inst_ver,
                    "advisory_id": primary,
                    "aliases": ";".join(aliases_sorted),
                    "cvss_score": "" if score is None else f"{score:.1f}",
                    "severity_band": band,
                    "exploitation": expl,
                    "exposure": asset["exposure"],
                    "criticality": asset["criticality"],
                    "vex_status": vex_st,
                    "priority": prio_str,
                    "ticket_id": tk["ticket_id"] if tk else "",
                    "ticket_action": action,
                    "first_detected": first_det_str,
                    "due_date": due_str,
                    "overdue": overdue_str,
                })

    findings.sort(key=lambda r: (r["app"], r["component"], r["installed_version"], r["advisory_id"]))

    close_rows = []
    for t in tickets:
        status = t.get("status", "").strip().lower()
        if status not in ("open", "risk_accepted"):
            continue
        tid = t["ticket_id"]
        if tid in actionable_ticket_ids:
            continue
        if tid in vex_not_affected_ticket_ids:
            reason = "vex_not_affected"
        elif t["advisory_id"] in withdrawn_ids:
            reason = "advisory_withdrawn"
        else:
            reason = "no_longer_present"
        close_rows.append({
            "ticket_id": tid,
            "app": t["app"],
            "component": t["component"],
            "advisory_id": t["advisory_id"],
            "reason": reason,
        })

    upgrade_rows = []
    for (app_name, pkg, eco, inst_ver), items in upgrade_groups.items():
        all_pkg_advs = [a for it in items for a in it["advs"]]
        target = upgrade_target(eco, pkg, inst_ver, releases_map.get((eco, pkg), []), all_pkg_advs)
        highest_p = min(it["priority"] for it in items)
        if target is None:
            target_str = "none"
            fixed_count = 0
            major_str = ""
        else:
            target_str = target
            fixed_count = len(items)
            major_str = "yes" if _major_version(eco, target) > _major_version(eco, inst_ver) else "no"
        upgrade_rows.append({
            "app": app_name,
            "component": pkg,
            "ecosystem": eco,
            "installed_version": inst_ver,
            "target_version": target_str,
            "advisories_fixed": str(fixed_count),
            "highest_priority": highest_p,
            "major_upgrade": major_str,
        })

    upgrade_rows.sort(key=lambda r: (r["app"], r["component"], r["installed_version"]))

    _write_csv(out / "findings.csv", FINDINGS_COLUMNS, findings)
    _write_csv(out / "tickets_to_close.csv", CLOSE_COLUMNS, close_rows)
    _write_csv(out / "upgrade_plan.csv", UPGRADE_COLUMNS, upgrade_rows)

    actionable = [r for r in findings if r["ticket_action"] != "NOT_AFFECTED"]
    summary = {
        "plan_date": PLAN_DATE.isoformat(),
        "apps": len(assets),
        "components_total": components_total,
        "unversioned_components": unversioned_components,
        "advisories_loaded": len(all_advs),
        "withdrawn_skipped": withdrawn_skipped,
        "findings_total": len(findings),
        "by_priority": {p: sum(1 for r in actionable if r["priority"] == p) for p in ("P1", "P2", "P3", "P4")},
        "not_affected_by_vex": len(findings) - len(actionable),
        "invalid_vex_statements": len({
            (r["app"], r["component"], r["installed_version"], r["advisory_id"])
            for r in findings if r["vex_status"] == "invalid"
        }),
        "overdue": sum(1 for r in actionable if r["overdue"] == "yes"),
        "tickets_to_close": len(close_rows),
        "by_app": {app: sum(1 for r in actionable if r["app"] == app) for app in assets},
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
