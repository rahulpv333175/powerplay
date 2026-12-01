"""Build canonical player identity & display-name registry (tools/data/canonical-names.json)."""
import json
from pathlib import Path

OVERRIDES = {
    "13fc5c6d": "Digvesh Rathi",
    "5ffc0565": "Vipraj Nigam",
    "e3851766": "Kunal Rathore",
    "2d140b79": "Arshin Kulkarni",
    "60aa2db3": "Lhuan-dre Pretorius",
    "c1e53c3f": "Smaran Ravichandran",
    "5b7ab5a9": "Varun Chakaravarthy",
    "531f0278": "Krishmar Santokie",
    "c4487b84": "AB de Villiers",
    "b17e2f24": "KL Rahul",
    "4a8a2e3b": "MS Dhoni",
    "de8cce37": "VVS Laxman",
    "2e8994e7": "JP Duminy",
    "798cc28e": "KM Asif",
}


def is_abbrev(name):
    parts = (name or "").split()
    return len(parts) >= 2 and (len(parts[0]) <= 2 or parts[0].isupper())


def main():
    sim_path = Path("sim/data.json")
    sim = json.loads(sim_path.read_text(encoding="utf8"))

    by_pid = {}
    for k, c in sim["cards"].items():
        pid = c["id"]
        entry = by_pid.setdefault(pid, {"fulls": [], "names": set(), "seasons": set()})
        if c.get("full"):
            entry["fulls"].append((c["season"], c["full"]))
        if c.get("name"):
            entry["names"].add(c["name"])
        entry["seasons"].add(c["season"])

    registry = {}
    unresolved = []
    for pid, info in sorted(by_pid.items()):
        aliases = sorted({f for _, f in info["fulls"]} | info["names"])
        if pid in OVERRIDES:
            canonical = OVERRIDES[pid]
        else:
            # Prefer non-abbreviated full name from latest season
            non_abbr = [f for _, f in sorted(info["fulls"], reverse=True) if not is_abbrev(f)]
            canonical = non_abbr[0] if non_abbr else sorted(info["fulls"], reverse=True)[0][1]
            if is_abbrev(canonical):
                unresolved.append({"id": pid, "name": canonical, "seasons": sorted(info["seasons"])})
        registry[pid] = {
            "canonical": canonical,
            "aliases": sorted(set(aliases) | {canonical}),
            "seasons": sorted(info["seasons"]),
            "verified": pid in OVERRIDES or not is_abbrev(canonical),
        }

    # Update sim/data.json cards with canonical full & aliases (preserving c['name'] for sim playback)
    updated_cards = 0
    for k, c in sim["cards"].items():
        rec = registry.get(c["id"])
        if rec:
            if c.get("full") != rec["canonical"]:
                updated_cards += 1
            c["full"] = rec["canonical"]
            c["aliases"] = rec["aliases"]

    sim_path.write_text(json.dumps(sim, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    out = {"totalUniquePlayers": len(registry), "unresolvedCount": len(unresolved), "unresolved": unresolved, "players": registry}
    Path("tools/data/canonical-names.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf8")
    print(f"Canonical registry built: {len(registry)} unique players, {updated_cards} sim cards updated, {len(unresolved)} unresolved.")


if __name__ == "__main__":
    main()
