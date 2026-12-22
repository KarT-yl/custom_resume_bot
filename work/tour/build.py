from pathlib import Path
import base64,zipfile
out=Path('../../outputs')
web=out/'Astra Apply/web'
page=Path('template.html').read_text(encoding='utf8').replace('@data@',Path('timings.json').read_text())
for k,path,mime in [('logo',web/'logo.svg','image/svg+xml'),('poster',Path('slide00.png'),'image/png')]+[(f,web/(f+'.woff2'),'font/woff2') for f in ['display','font']]:
 page=page.replace('@'+k+'@','data:'+mime+';base64,'+base64.b64encode(path.read_bytes()).decode())
(out/'Astra Apply Tour.html').write_text(page,encoding='utf8')
with zipfile.ZipFile(out/'Astra Apply Tour.zip','w') as z:
 for ext in ['html','mp4','srt']:
  p=out/('Astra Apply Tour.'+ext)
  z.write(p,p.name)
 for p in web.glob('*-LICENSE.txt'):
  z.write(p,p.name)
