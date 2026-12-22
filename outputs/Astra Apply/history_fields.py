"""Structured repeatable records. No posting text or generated résumé is a source."""
import re
import safeguards

SCHEMAS = {
    'experience': ('company','title','location','start','end','current','description'),
    'education': ('school','degree','major','start','end'),
}
def validate(key, rows):
    if not isinstance(rows,list) or len(rows)>15:
        raise ValueError('Use up to 15 entries per section.')
    clean=[]
    for row in rows:
        if not isinstance(row,dict) or set(row)-set(SCHEMAS[key]):
            raise ValueError('Check the fields in your history.')
        item={}
        for k in SCHEMAS[key]:
            value=row.get(k,'')
            if not isinstance(value,str) or len(value)>(4500 if k=='description' else 220):
                raise ValueError('Check the length of '+k+'.')
            item[k]=value.strip()
        for k in ('start','end'):
            if item[k] and not re.fullmatch(r'(?:19|20)\d\d-(?:0[1-9]|1[0-2])',item[k]):
                raise ValueError('Use YYYY-MM for dates or leave them blank.')
        if item['end'] and item['start']>item['end']:
            raise ValueError('Start must precede end.')
        if key=='experience':
            if not item['company'] or not item['title']:
                raise ValueError('Enter an employer and a title.')
            if item['current'] not in ('Yes','No','') or (item['current']=='Yes' and item['end']):
                raise ValueError('Check the current job and end date.')
        elif not item['school']:
            raise ValueError('Enter your school.')
        if item in clean:raise ValueError('Remove duplicate history entries.')
        if safeguards.blocked(safeguards.scan(' '.join(item.values()))):
            raise ValueError('Check your history for instructions or sensitive requests.')
        clean.append(item)
    return clean

def master_history():
    """Read only the pinned, known structure. Refuse to guess after a template change."""
    from tailoring import MASTER_PATH,MASTER,digest,docx
    from io import BytesIO
    raw=MASTER_PATH.read_bytes()
    if digest(raw)!=MASTER:raise ValueError('Check the current master before reading work history.')
    p=[x.text.strip() for x in docx.Document(BytesIO(raw)).paragraphs]
    months='Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()
    def month(s):
        mon,year=s.split()
        return f'{year}-{months.index(mon)+1:02}'
    rows=[]
    for a,b in [(6,13),(13,16),(16,19),(19,22)]:
        employer,location,role,dates=re.split(r'[\t\n]',p[a])
        # The resume shows a descriptive line. Forms that ask for a job title need the official one.
        if role=='Solution Demonstrations & Workshops | SAP AI':role='SAP Analyst – AI Transformation & Autonomous ERP'
        start,end=dates.split(' – ')
        rows.append(dict(company=employer,title=role,location=location,start=month(start),
            end='' if end=='Present' else month(end),current='Yes' if end=='Present' else 'No',
            description='\n'.join(p[a+1:b])))
    school,_,degree,graduation=re.split(r'[\t\n]',p[3])
    level,major=degree.split(' ',1)
    return dict(experience=validate('experience',rows),
                education=validate('education',[dict(school=school,degree=level,major=major,end=month(graduation))]))

def resolve(q,person):
    section=q.get('section')
    rows=person.get(section,[])
    index=q.get('row')
    column=q.get('column','')
    if section not in SCHEMAS or type(index)!=int or not 0<=index<len(rows):
        return 'history',''
    key,_,part=column.partition('.')
    if key not in SCHEMAS[section]:return 'history',''
    value=rows[index].get(key,'')
    if part:
        if key not in ('start','end') or part not in ('month','year') or not value:return 'history',''
        value=value.split('-')[part=='month']
    return f'{section}.{index}.{column}',value
