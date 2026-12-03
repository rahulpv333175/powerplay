import base64,json,struct,urllib.request
from pathlib import Path

def as_svg(data):
 if data.startswith(b'\x89PNG\r\n\x1a\n'):
  width,height=struct.unpack('>II',data[16:24])
  return f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {width} {height}"><image width="{width}" height="{height}" preserveAspectRatio="xMidYMid meet" xlink:href="data:image/png;base64,{base64.b64encode(data).decode()}"/></svg>\n'.encode()
 if b'<svg' not in data:raise ValueError('Expected an SVG or PNG team logo.')
 return data

if __name__=='__main__':
 for code,url in json.loads(Path('app/icons/teams/sources.json').read_text()).items():
  data=as_svg(urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=20).read())
  Path('app/icons/teams/'+code+'.svg').write_bytes(data)
  print(code,len(data))
