"""Evidence-based editing of the local Word master, with a separate record for each role."""
from core import (ROOT,HOME,SKILL,conn,read_job,words,flat,requirements,SKILLS,match,dump,digest,
                  now,stage,event,profile,LOCKED,files_for,title_short)
import safeguards, bullet_rules
import datetime as dt, json, re, time, subprocess, sys, os, shutil, threading, uuid
from pathlib import Path
from zipfile import ZipFile
import docx
from docx.shared import Pt,Inches
from lxml import etree as ET
import pypdfium2 as pdf

MASTER_PATH=SKILL/'assets'/'base.docx'
CONFIG_PATH=SKILL/'assets'/'candidate.local.json'
SAMPLE_PATH=ROOT/'candidate.example.json'
IS_SAMPLE=bool(os.getenv("ASTRA_DATA")) or not CONFIG_PATH.is_file()
CANDIDATE=json.loads((SAMPLE_PATH if IS_SAMPLE else CONFIG_PATH).read_text(encoding="utf-8-sig"))
MASTER=CANDIDATE["master_sha256"]
DOC_LOCK=threading.Lock()
def clean_name(s):
    return re.sub('[^A-Za-z0-9]+','_',s).strip('_')[:50] or 'Position'
def identity(j):
    return digest([j['company'],j['title'],j['description']])
def dot(s):return s.rstrip(' .')+'.'
def join(a):
    if len(a)<2:return ''.join(a)
    return ', '.join(a[:-1])+(' and ' if len(a)==2 else ', and ')+a[-1]
# Each line stays with its employer. Every number and product in this library is from the master.
EVIDENCE=CANDIDATE['evidence']
GROUPS=[(0,6,7),(6,8,14),(8,10,17),(10,12,20)]
def tokens(s):
    return {w.rstrip('s') for w in words(s).split() if len(w)>1 and w not in {'with','the','are','our','and','this','for','all','to','in','by','of','on','or','as','at','you','an','is','your','be','with','from'}}
def relevance(j):
    body=tokens(requirements(j))
    role=tokens(j['role'])
    def rank(i):
        weight=tokens(EVIDENCE[i][1])
        return len(weight & role)*5+len(weight & body)
    return rank
def role_bullet(i,j,compact):
    if compact:return EVIDENCE[i][3]
    body=requirements(j)
    variants={int(k):v for k,v in CANDIDATE.get('variants',{}).items()}
    return next((line for pattern,line in variants.get(i,[]) if re.search(pattern,body,re.I)),EVIDENCE[i][2])
def draft(j,compact=False):
    safeguards.ensure_job(j)
    if len(j['role'])>110:raise ValueError('Shorten this role title before creating a headline.')
    order=relevance(j);edits={'target_title':j['role']}
    for start,end,first in GROUPS:
        for pos,i in enumerate(sorted(range(start,end),key=order,reverse=True)):
            edits[f'{first+pos}.0']=role_bullet(i,j,compact)
    focus=' '.join([j['role'],requirements(j)[:2000]])
    pool=CANDIDATE['skills']
    ranked=sorted(pool,key=lambda skill:(bool(match(j['role'],SKILLS.get(skill,[skill]))),skill in j['skills'],bool(match(focus,SKILLS.get(skill,[skill])))),reverse=True)
    # Lead with the posting's skills, then fill the line with the rest.
    ranked=list(dict.fromkeys(ranked+list(pool)))
    keep=[]
    for item in ranked:
        if len(', '.join(keep+[item]))<=(300 if compact else 460):keep.append(item)
    groups=[keep[i*len(keep)//5:(i+1)*len(keep)//5] for i in range(5)]
    for i,group in enumerate(groups):
        edits[f'4.{4+i}']=(' ' if i else '')+', '.join(group)+('.' if i==4 else ',')
    return edits

def briefing(j):
    if safeguards.blocked(j.get('safety')) or ('safety' not in j and safeguards.blocked(safeguards.job_codes(j))):
        return dict(why='',fit='',letter=[],duties=[],stories=[],questions=[],ask='Review the original posting directly.')
    rank=relevance(j)
    top=sorted(range(12),key=rank,reverse=True)
    selected=[top[0],next(i for i in top if EVIDENCE[i][0]!=EVIDENCE[top[0]][0])]
    focus=[w for w in j['skills'] if w not in ['HTML','CSS','JavaScript']]
    strength=join(focus[:3]) if focus else 'process analysis and reporting'
    topics=[
        ('analytics|reporting|data analyst|business intelligence','turning source data into decisions','How do you validate a dashboard before leadership uses it?','Which decisions depend most on the reporting this team owns?'),
        ('consultant|advisor|transformation|implementation','connecting business processes to the systems people use','How would you identify a process improvement and get stakeholders to adopt it?','How does the team measure whether a change delivered value after rollout?'),
        ('AI|automation|agent','making AI useful in everyday work','How would you evaluate an AI agent before expanding access?','What criteria determine whether an AI use case is ready for wider use?'),
        ('support|service','measuring and improving service delivery','How do you diagnose a change in resolution times?','Which service measures drive prioritization on this team?')]
    topic,question,ask=next(((a,b,c) for pattern,a,b,c in topics if re.search(r'\b(?:'+pattern+r')\b',j['role'],re.I)),('making operational work easier to measure','How do you decide which stakeholder requests to prioritize?','What would a successful first quarter look like in this role?'))
    angles=[
        ('healthcare|clinical|health plan|patient|health care',r'data|analyst|report|intelligence','how teams use healthcare data to decide which issues need attention','I would start by checking the source records, agreeing on a definition for each measure and asking the people who use the report which changes should prompt action.',10),
        (r'S/4HANA|order.to.cash|ERP',r'consult|advis|SAP|implementation|transformation','what changes for the people doing the work when a business adopts a new system','I would start by walking through a real transaction with the people who handle it, then use their feedback to test whether the proposed workflow resolves the issue.',5),
        (r'AI agents|agentic|LLM|generative AI|AI use cases',r'AI|automat|consult|transformation','how a team decides when to trust an AI response and when to check the underlying sources','I would want to identify the decisions a tool is meant to support, then test it against both common requests and the edge cases where a wrong answer would matter most.',4),
        (r'forecast|dashboards|KPI|reporting',r'data|intelligence|analyst|report|analytics','how a team can tell whether a change in a dashboard reflects a real operational shift','I would trace each metric back to its source, agree on a definition with the people who use it and build checks for the errors most likely to affect decisions.',6),
        (r'implementation|customer onboarding|go.live|customer success',r'consult|success|implementation|solutions','what helps customers adopt a new workflow after the initial rollout','I would bring customer questions into product walkthroughs and use those conversations to identify where a process or its documentation needs more work.',1),
        (r'incident|service.level|ServiceNow|support ticket',r'support|systems|service','how incident patterns can help a team improve day-to-day service','I would use the reporting to distinguish recurring issues from isolated incidents and identify the changes most likely to improve resolution times.',11)]
    angle,approach,example=next(((a,b,c) for pattern,role,a,b,c in angles if re.search(pattern,requirements(j),re.I) and re.search(role,j['role'],re.I)),(topic,'I would start by asking which decisions the team needs to make most often, then work back to the information and processes those decisions depend on.',selected[0]))
    selected=[example,next(i for i in top if EVIDENCE[i][0]!=EVIDENCE[example][0])]
    why=f"I’m interested in the {j['role']} position at {j['company']} because I care about {angle}."
    opening=why if len(j['role'])<48 else f"What draws me to this position at {j['company']} is the chance to explore {angle}."
    stories=[dict(employer=EVIDENCE[i][0],fact=EVIDENCE[i][2]) for i in selected]
    lines=[l.strip(' •-') for l in re.split(r'\n|(?<=[.!?])\s+',requirements(j)) if 38<len(l)<330]
    def weighted(l):return len(tokens(l)&tokens(j['role']+' '+' '.join(focus)))+int(bool(re.search(r'(?i)\b(build|analyze|work with|partner|develop|design|support|maintain|lead|track|drive|deliver|create)\b',l)))*3
    duties=sorted(dict.fromkeys(l for l in lines if not re.search('(?i)equal opportunity|disability|protected|employment visa|sponsorship|apply now|privacy policy|salary range|benefits|compensation|click here|https?://',l)),key=weighted,reverse=True)[:4]
    def first_person(f):
        line=f['fact']
        return f"At {f['employer']}, I {line[0].lower()+line[1:].rstrip('.')}."
    support=' '.join(first_person(s) for s in stories).replace('. Scored response quality','. I scored response quality')
    return dict(why=why,stories=stories,duties=duties,questions=[question,'Tell me about a time you reconciled conflicting feedback across teams.',f'How have you used {focus[0] if focus else "data"} to change the way a team works?'],ask=ask,
                fit=support,letter=[f"Dear {j['company']} hiring team,",opening,support,approach,
                f"I’d welcome a conversation about {topic} at {j['company']} and where my experience in {strength} could be most useful.",'Best regards,\n'+CANDIDATE['name']])
def letter_doc(path,j,blocks,person):
    doc=docx.Document()
    sect=doc.sections[0]
    sect.page_width=Inches(8.5);sect.page_height=Inches(11)
    for k in ('top_margin','bottom_margin','left_margin','right_margin'):setattr(sect,k,Inches(1))
    norm=doc.styles['Normal'];norm.font.name='Times New Roman';norm.font.size=Pt(12)
    norm.paragraph_format.space_after=Pt(13);norm.paragraph_format.line_spacing=1.15
    run=doc.add_paragraph().add_run(person['first']+' '+person['last']);run.bold=True;run.font.size=Pt(20)
    doc.add_paragraph('  |  '.join([person['city']+', '+person['state'],person['phone'],person['email']]))
    doc.add_paragraph(dt.date.today().strftime('%B %d, %Y'))
    doc.add_paragraph().add_run(j['role']+('  ·  '+j['company'] if len(j['role']+j['company'])<64 else '')).bold=True
    for x in blocks:doc.add_paragraph(x)
    doc.core_properties.title=j['role']+' — '+j['company']
    doc.core_properties.author=person['first']+' '+person['last']
    doc.save(path)
def powershell(script,*args,timeout=70):
    runtime=Path(sys.executable).parents[1]/'native'/'powershell'/'pwsh.exe'
    run=subprocess.run([str(runtime) if runtime.exists() else 'pwsh.exe','-NoLogo','-NoProfile','-NonInteractive','-File',str(script),*map(str,args)],capture_output=True,timeout=timeout,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if run.returncode:raise ValueError('Windows helper failed. '+run.stderr.decode('utf8','replace').split('\n')[0][:280])
    return run.stdout.decode('utf8','replace').strip()
def experience_focus(title):
    import re
    for pattern,focus in [
        ('implementation|deployment|onboarding','Implementation & Process Validation'),
        ('business analyst|business systems|process analyst','Business Analysis & Process Mapping'),
        ('data analyst|analytics|reporting|business intelligence','Data Validation & Dashboard Development'),
        ('consultant|solutions|sales engineer','Solution Demonstrations & Workshops'),
        ('project|program|operations','Project & Stakeholder Coordination'),
        ('ai |artificial intelligence|automation','AI Evaluation & Workflow Automation'),
        ('erp|sap','ERP Transformation & Process Design')]:
        if re.search(pattern,title.lower()):return focus+' | '+CANDIDATE['official_title']
    return 'Process Analysis & Stakeholder Coordination | '+CANDIDATE['official_title']

def verify_doc(path,title,extra=None):
    with ZipFile(path) as a,ZipFile(MASTER_PATH) as b:
        key='word/document.xml'
        if set(a.namelist())!=set(b.namelist()) or any(a.read(n)!=b.read(n) for n in a.namelist() if n!=key):raise ValueError('Template style or package changed.')
    master=docx.Document(MASTER_PATH);final=docx.Document(path)
    if master.paragraphs[0].text+'\n'+title!=final.paragraphs[0].text:raise ValueError('Wrong resume headline.')
    expected=master.paragraphs[6].text.replace(CANDIDATE['master_role'],experience_focus(title))
    if final.paragraphs[6].text!=expected:raise ValueError('Check the role focus and employer title.')
    fixed=[1,2,3,5,13,16,19,22,23,24,25]
    W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
    def clean(p,size=True):
        node=ET.fromstring(p._p.xml.encode())
        for a in [a for a in node.attrib if a.endswith(('}paraId','}textId'))]:del node.attrib[a]
        for el in list(node.iter(W+'t')):el.text=''
        if not size:
            for el in list(node.iter(W+'sz',W+'szCs')):el.getparent().remove(el)
        return ET.tostring(node,method='c14n')
    paras=list(final.paragraphs)
    # Extra bullets must be exact format copies of the bullet above them. Take them out, then compare with the master.
    for i,lines in sorted((int(k),v) for k,v in (extra or {}).items()):
        added=paras[i+1:i+1+len(lines)]
        if [p.text for p in added]!=list(lines) or any(clean(p)!=clean(paras[i]) for p in added):raise ValueError('Check the extra bullets.')
        del paras[i+1:i+1+len(lines)]
    if len(master.paragraphs)!=len(paras) or any(master.paragraphs[i].text!=paras[i].text for i in fixed):raise ValueError('Protected content changed.')
    for i in range(1,len(master.paragraphs)):
        if clean(master.paragraphs[i],i!=7)!=clean(paras[i],i!=7):raise ValueError('Unexpected change to Word formatting.')
def check_pdf(path,what,folder):
    d=pdf.PdfDocument(str(path))
    try:
        if len(d)!=1:return False
        page=d[0];t=page.get_textpage();s=t.get_text_range()
        if what=='resume' and any(n not in s for n in ('EDUCATION','TECHNICAL SKILLS','WORK EXPERIENCE','CERTIFICATIONS')):raise ValueError('A resume section is missing.')
        if what=='letter' and CANDIDATE['name'] not in s:raise ValueError('Check the cover letter signature.')
        page.render(scale=1.35).to_pil().save(folder/(what+'.png'))
        return True
    finally:d.close()
def archive_resume(file):
    if os.getenv('ASTRA_DATA'):
        dest=HOME/'sandbox-resumes'/file.name
        dest.parent.mkdir(exist_ok=True)
        shutil.copy2(file,dest)
        return dest
    path=Path(powershell(SKILL/'scripts/save-resume.ps1','-Resume',file))
    if not path.is_file() or digest(path.read_bytes())!=digest(file.read_bytes()):raise ValueError('Could not verify your Documents copy.')
    return path
def record(db,idx,batch,items,j):
    for kind,path in items.items():
        db.execute('insert into files(job,ts,kind,path,sha,batch,description) values(?,?,?,?,?,?,?)',
                 (idx,now(),kind,str(path),digest(path.read_bytes()),batch,identity(j)))
    db.execute('update jobs set stage=?,issue=? where id=?',('ready','',idx))
    event(db,idx,'files',j['company']+' · Resume ready',j['role'])
def prepare(idx,custom=None,original=None,force=False):
    with conn() as db:initial=read_job(db,idx)
    if initial.get('summary_only') or (initial.get('source')=='Himalayas' and now()-max(initial['verified'],initial['seen'])>86400):
        from sources import refresh
        expanded=refresh(idx)
        if expanded.get('summary_only'):raise ValueError('A full posting is required. Check the employer link.')
    with DOC_LOCK:
        with conn() as db:
            j=read_job(db,idx);person=profile(db)
            safeguards.ensure_job(j)
            if custom and safeguards.blocked(safeguards.scan(dump(custom))):raise ValueError('Review unexpected instructions in the draft before using it.')
            if j['stage'] in LOCKED or j['stage']=='archived':raise ValueError('This listing is locked or archived.')
            if len(j.get('description',''))<30:raise ValueError('A full job description is needed.')
            if j.get('expires') and j['expires']<now():raise ValueError('Listing expired.')
            if not force and not custom:
                last=db.execute("select * from files where job=? and kind='resume' order by id desc limit 1",(idx,)).fetchone()
                if last and last['description']==identity(j):
                    siblings=[f for f in files_for(db,idx) if f['batch']==last['batch']]
                    folder=Path(last['path']).parent
                    valid={f['kind'] for f in siblings}=={'resume','pdf','letter','letter_pdf'} and all(
                        Path(f['path']).is_file() and digest(Path(f['path']).read_bytes())==f['sha'] for f in siblings)
                    if valid and (folder/'focus-v3').is_file() and all((folder/n).is_file() for n in ('brief.json','posting.json','resume.png','letter.png')):
                        return dict(job=idx,batch=last['batch'],reused=True)
        if IS_SAMPLE or not MASTER:
            raise ValueError('Configure the verified local resume and candidate.local.json before preparing documents.')
        if digest(MASTER_PATH.read_bytes())!=MASTER:raise ValueError('The master has changed. Update the bullet and skill mapping before generating new resumes.')
        batch=uuid.uuid4().hex[:12]
        folder=HOME/'vault'/str(idx)/batch
        folder.mkdir(parents=True)
        name=clean_name(CANDIDATE['name'])+'_'+clean_name(j['company'])+'_'+clean_name(j['role'])
        brief=briefing(j)
        if custom and custom.get('letter'):brief['letter']=custom['letter']
        if custom:
            for k in ['why','fit']:
                if custom.get(k):brief[k]=custom[k]
        letter_doc(folder/'letter.docx',j,brief['letter'],person)
        for m in (0,1):
            path=folder/'resume.docx'
            if original:shutil.copyfile(original,path)
            else:
                changes=(custom or {}).get('edits') or draft(j,bool(m))
                if changes.get('target_title')!=j['role']:raise ValueError('Headline must match the role.')
                if custom and custom.get('edits'):bullet_rules.check(changes,'\n'.join(p.text for p in docx.Document(MASTER_PATH).paragraphs),HOME/'vault',idx)
                (folder/'edits.json').write_text(dump(changes),encoding='utf8')
                subprocess.run([sys.executable,str(SKILL/'scripts/tailor.py'),str(folder/'edits.json'),str(path)],check=True,timeout=20,capture_output=True)
            verify_doc(path,j['role'],None if original else changes.get('extra'))
            (folder/'focus-v3').write_text(experience_focus(j['role']),encoding='utf8')
            powershell(ROOT/'engine/render.ps1','-Folder',folder)
            if check_pdf(folder/'resume.pdf','resume',folder):break
            if m or original or custom:raise ValueError('Resume exceeds one page in Word. Shorten the wording.')
            path.unlink()
        if not check_pdf(folder/'letter.pdf','letter',folder):raise ValueError('Cover letter exceeds one page.')
        files={}
        for kind,file,suffix in [('resume','resume.docx','.docx'),('pdf','resume.pdf','.pdf'),('letter','letter.docx','_Cover_Letter.docx'),('letter_pdf','letter.pdf','_Cover_Letter.pdf')]:
            dest=folder/(name+suffix);(folder/file).rename(dest);files[kind]=dest
        if original is None:archive_resume(files['resume'])
        (folder/'brief.json').write_text(dump(brief),encoding='utf8')
        (folder/'posting.json').write_text(dump(j),encoding='utf8')
        with conn(True) as db:
            current=read_job(db,idx)
            safeguards.ensure_job(current)
            if identity(j)!=identity(current) or current['stage'] in LOCKED or current['stage']=='archived':raise ValueError('Job changed during preparation. Refresh and retry.')
            record(db,idx,batch,files,j)
        return dict(job=idx,batch=batch,reused=False)
