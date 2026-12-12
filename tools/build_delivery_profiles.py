"""Build pooled residual scoring and bowling style from the pinned IPL archive."""
import collections, hashlib, json, sys, zipfile
from pathlib import Path

archive = Path(sys.argv[1])
expected = json.loads(Path("tools/data/simulation-evidence.json").read_text())["model"]["archiveSha256"]
assert hashlib.sha256(archive.read_bytes()).hexdigest() == expected
rows = collections.defaultdict(lambda: [0]*10)
with zipfile.ZipFile(archive) as source:
    for file in sorted(source.namelist()):
        if not file.endswith(".json"):
            continue
        match = json.loads(source.read(file))
        info = match["info"]
        year = info["dates"][0][:4]
        for inn in match["innings"]:
            if inn.get("super_over"):
                continue
            for over in inn["overs"]:
                phase = int(over["over"]>=6)+int(over["over"]>=15)
                for ball in over["deliveries"]:
                    ex = ball.get("extras", {})
                    r = ball["runs"]["batter"]
                    for discipline, offset in (("batter",0),("bowler",5)):
                        key = info["registry"]["people"][ball[discipline]]+":"+year
                        for group in (key, ("base",year,phase)):
                            row = rows[group]
                            row[offset] += 1
                            row[offset+1] += r==1
                            row[offset+2] += r==4
                            row[offset+3] += r==6
                            row[offset+4] += offset > 0 and bool(ex.get("wides"))
                            if offset:
                                row[4] += bool(ex.get("noballs"))
# Pool against season rates to avoid attributing era differences to individual style.
profiles = {}
for key, row in rows.items():
    if not isinstance(key,str):
        continue
    base = [sum(rows["base",key[-4:],p][j] for p in range(3)) for j in range(10)]
    def ratio(j, exposure, prior):
        rate = base[j]/base[exposure]
        return round(max(.45,min(1.9,(row[j]/rate+prior)/(row[exposure]+prior))),3)
    profiles[key] = [ratio(j,0,90) for j in (1,2,3)] + [ratio(j,5,120) for j in (7,8,9)] + [ratio(4,5,300)]
Path("sim/profiles-v3.mjs").write_text("export default "+json.dumps(profiles,sort_keys=True,separators=(",",":"))+";"+chr(10))
