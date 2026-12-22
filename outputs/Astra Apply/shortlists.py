"""Named, immutable selections of document versions, including a portable review index."""
from pathlib import Path
from html import escape
from datetime import datetime
import io,json,re,zipfile
from core import ROOT, HOME, conn, read_job, digest, clean_url, get, put, event, now, flat

LABELS={'pdf':'Resume PDF','resume':'Resume Word','letter_pdf':'Letter PDF','letter':'Letter Word'}
def save(done, title='', guidance=None):
    """Commit a stable ordering. Never include private notes, stored answers or form data."""
    if not 1<=len(done)<=100 or len({x['job'] for x in done})!=len(done):
        raise ValueError('Choose between 1 and 100 distinct packages.')
    items=[];stamp=now()
    with conn(True) as db:
        for entry in done:
            idx=entry['job'];batch=entry['batch']
            j=read_job(db,idx)
            rows=db.execute('select kind from files where job=? and batch=?',(idx,batch)).fetchall()
            if len(rows)!=4 or set(LABELS)!={r[0] for r in rows}:raise ValueError('A package is incomplete.')
            note=(guidance or {}).get(idx,{})
            flags=j.get('flags',[])
            gaps=j.get('gaps',[])
            check=' · '.join(flags+(['Verify experience with '+', '.join(gaps[:4])] if gaps else []))
            source=note.get('url') or j.get('url','')
            if source:clean_url(source)  # Validate without stripping attribution.
            items.append(dict(job=idx,batch=batch,company=j['company'],role=j['role'],mode=j.get('mode',''),
                posted=j.get('posted'),source=note.get('source') or j.get('source',''),url=source,
                focus=flat(note.get('focus') or ', '.join(j.get('skills',[])[:5]))[:300],
                check=flat(note.get('check') or check or 'Verify the location, required experience and eligibility.')[:500]))
        title=flat(title)[:90] or datetime.fromtimestamp(stamp).strftime('%b %d · %I.%M %p')+' · '+str(len(items))+' roles'
        key=digest([title,items])[:16]
        if get(db,'shortlist:'+key):return key
        data=dict(id=key,title=title,created=stamp,items=items)
        put(db,'shortlist:'+key,data)
        event(db,None,'shortlist',title,str(len(items))+' application packages saved for review')
    return key

def recent(db):
    rows=db.execute("select v from config where k like 'shortlist:%' order by rowid desc")
    return [dict(id=x['id'],title=x['title'],created=x['created'],items=[
        {k:i[k] for k in ('job','batch','check','focus')} for i in x['items']])
        for x in (json.loads(r[0]) for r in rows)]

def archive(key):
    if not re.fullmatch('[0-9a-f]{16}',key):raise ValueError('Unknown shortlist.')
    out=io.BytesIO()
    with conn() as db,zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as z:
        data=get(db,'shortlist:'+key)
        if not data:raise ValueError('Shortlist unavailable.')
        cards=[]
        for n,item in enumerate(data['items'],1):
            idx=item['job'];batch=item['batch']
            records=db.execute('select * from files where job=? and batch=?',(idx,batch)).fetchall()
            files={r['kind']:r for r in records}
            if len(records)!=4 or set(files)!=set(LABELS):raise ValueError('Incomplete package.')
            stem=re.sub('[^a-zA-Z0-9]+',' ',item['company']).strip()[:32].strip() or 'Job'
            folder=f'{n:02d} {stem}'
            links=[]
            for kind,label in LABELS.items():
                record=files[kind]
                path=Path(record['path']).resolve()
                if not path.is_relative_to((HOME/'vault').resolve()) or not path.is_file():
                    raise ValueError('Missing file for job #'+str(idx))
                raw=path.read_bytes()
                if digest(raw)!=record['sha']:raise ValueError('Changed file for job #'+str(idx))
                ext='.pdf' if 'pdf' in kind else '.docx'
                if path.suffix.lower()!=ext:raise ValueError('Unexpected file format.')
                filetype='Cover_Letter' if kind.startswith('letter') else 'Resume'
                target=f"{folder}/{stem.replace(' ','_')}_{filetype}{ext}"
                z.writestr(target,raw)
                links.append(f'<a href="{escape(target)}" target="_blank" rel="noopener">{label}</a>')
            cards.append(card(n,item,links))
        html=(ROOT/'engine'/'review.html').read_text(encoding='utf8')
        tokens={'TITLE':escape(data['title']),'COUNT':str(len(cards)),'CARDS':'\n'.join(cards),
                'DATE':datetime.fromtimestamp(data['created']).strftime('%B %d, %Y')}
        z.writestr('Start here.html',re.sub(r'@@(\w+)@@',lambda m:tokens[m.group(1)],html))
    return 'Astra-Apply-'+key+'.zip',out.getvalue()

def card(n,j,links):
    posting=''
    if j.get('url'):
        clean_url(j['url'])
        posting=f'<a class="source" href="{escape(j["url"])}" target="_blank" rel="noopener noreferrer">{escape(j["source"])} ↗</a>'
    mode=escape(j.get('mode') or 'Unspecified')
    posted=datetime.fromtimestamp(j['posted']).strftime('%b %d, %Y') if j.get('posted') else 'Date unavailable'
    focus=f'<p>{escape(j["focus"])}</p>' if j.get('focus') else ''
    return f"""<article data-mode="{mode}" id="job-{j['job']}">
      <div class="num">{n:02d}</div><div class="role"><div class="meta"><b>{escape(j['company'])}</b><span>#{j['job']}</span></div>
      <h2>{escape(j['role'])}</h2><div class="sub">{mode} &nbsp;·&nbsp; {posted} &nbsp; {posting}</div></div>
      <div class="read">{focus}<p class="check">{escape(j['check'])}</p></div><div class="links">{''.join(links)}</div></article>"""
