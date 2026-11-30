import json,urllib.request
from pathlib import Path
for code,url in json.loads(Path("app/icons/teams/sources.json").read_text()).items():
 data=urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"}),timeout=20).read()
 assert b"<svg" in data
 Path("app/icons/teams/"+code+".svg").write_bytes(data)
 print(code,len(data))
