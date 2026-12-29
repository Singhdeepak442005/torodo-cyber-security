import csv
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median, stdev

sys.path.insert(0, str(Path("starter")))
import dnshunt

known = set()
with open("network/known_services.csv", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        known.add(r["domain"].strip().lower())

hq, hq_dmg = dnshunt.read_log("logs/dns-hq.jsonl.gz", dnshunt.parse_hq_line)
dep, dep_dmg = dnshunt.read_log("logs/dns-depots.log.gz", dnshunt.parse_depot_line)
print(f"Loaded HQ={len(hq)} (dmg={hq_dmg}), Depot={len(dep)} (dmg={dep_dmg})")

leases = dnshunt.Leases("network/dhcp_leases.csv", "network/assets.csv")

seen = set()
records = []
unmapped = 0
for r in hq + dep:
    qnorm = dnshunt.normalise_qname(r["qname"])
    ts_ist = r["ts"].astimezone(dnshunt.IST)
    key = (r["source"], r["ts"], r["client"], qnorm, r["qtype"], r["rcode"])
    if key in seen:
        continue
    seen.add(key)
    host = leases.host_at(r["client"], r["ts"]) or f"UNMAPPED:{r["client"]}"
    if host.startswith("UNMAPPED"):
        unmapped += 1
    dom = dnshunt.registered_domain(qnorm)
    records.append({
        "ts_ist": ts_ist,
        "host": host,
        "ip": r["client"],
        "qname": qnorm,
        "dom": dom,
        "qtype": r["qtype"],
        "rcode": r["rcode"],
        "resp_len": r["resp_len"],
        "source": r["source"],
    })

print(f"Deduplicated records: {len(records)}, unmapped IPs: {unmapped}")

print("\n=== H1: BEACONING CANDIDATES (unknown domains, >=40 queries) ===")
by_hd = defaultdict(list)
for r in records:
    by_hd[(r["host"], r["dom"])].append(r["ts_ist"])

for (host, dom), times in sorted(by_hd.items(), key=lambda x: -len(x[1])):
    if dom in known or len(times) < 40:
        continue
    times.sort()
    gaps = [(times[i] - times[i - 1]).total_seconds() for i in range(1, len(times))]
    med = median(gaps)
    sd = stdev(gaps) if len(gaps) > 1 else 0
    cv = sd / med if med > 0 else 999
    if cv < 1.5:
        nights = sum(1 for t in times if t.hour < 6 or t.hour >= 23)
        print(f"  {host:16s} {dom:30s} n={len(times):4d} med_gap={med:6.1f}s sd={sd:6.1f}s cv={cv:.2f} night={nights}  [{times[0]:%Y-%m-%d %H:%M} .. {times[-1]:%Y-%m-%d %H:%M}]")

print("\n=== H2: DGA / NXDOMAIN BY HOST (>30 NXDOMAIN) ===")
nx_by_host = defaultdict(list)
for r in records:
    if r["rcode"] == "NXDOMAIN" and r["dom"] not in known:
        nx_by_host[r["host"]].append(r)

for host, rows in sorted(nx_by_host.items(), key=lambda x: -len(x[1])):
    if len(rows) > 30:
        doms = {r["dom"] for r in rows}
        avg_ent = sum(dnshunt.shannon_entropy(d.split(".")[0]) for d in doms) / len(doms)
        print(f"  {host:16s} nx_count={len(rows):4d} unique_doms={len(doms):4d} avg_ent={avg_ent:.2f}")

print("\n=== H3: TUNNELLING CANDIDATES (unknown domains, >=10 unique qnames or TXT) ===")
by_dom = defaultdict(list)
for r in records:
    if r["dom"] not in known:
        by_dom[(r["host"], r["dom"])].append(r)

for (host, dom), rows in sorted(by_dom.items(), key=lambda x: -len({r["qname"] for r in x[1]})):
    uniq = {r["qname"] for r in rows}
    txt = sum(1 for r in rows if r["qtype"] == "TXT")
    max_len = max(len(q) for q in uniq)
    if len(uniq) >= 10 or (txt >= 10 and max_len >= 30):
        sample = max(uniq, key=len)
        print(f"  {host:16s} {dom:28s} n={len(rows):4d} uniq={len(uniq):4d} txt={txt:4d} max_len={max_len:3d}  sample={sample[:45]}")

print("\n=== H4: RARE DOMAINS (seen on only 1 host, unknown, <=10 queries) ===")
dom_hosts = defaultdict(set)
dom_rows = defaultdict(list)
for r in records:
    if r["dom"] not in known:
        dom_hosts[r["dom"]].add(r["host"])
        dom_rows[r["dom"]].append(r)

rare = [(d, list(h)[0], dom_rows[d]) for d, h in dom_hosts.items() if len(h) == 1 and len(dom_rows[d]) <= 10]
for d, host, rows in sorted(rare, key=lambda x: (x[1], x[2][0]["ts_ist"]))[:35]:
    print(f"  {host:16s} {d:32s} n={len(rows):2d} [{rows[0]["ts_ist"]:%Y-%m-%d %H:%M}] rcode={rows[0]["rcode"]}")
