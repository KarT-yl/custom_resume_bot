"""Writing rules for hand-written resume bullets. prepare --custom refuses a draft that breaks them."""
import os,re,json
from pathlib import Path
FACTS=Path(os.getenv('CREW_FACTS') or Path.home()/'Documents/Job Agent/EXPERIENCE_BANK.md')
GROUPS=((7,12),(14,15),(17,18),(20,21))   # bullet paragraphs under each employer in the Word master
AI=re.compile(r'\b(AI|agents?|Joule|Claude|ChatGPT|Copilot|LLMs?|GenWizard|prompt\w*|Autonomous ERP)\b')
MIN_BULLETS,MIN_AI=3,4
def bullets(edits):
    """Every bullet by employer, extra ones included."""
    extra={int(k):v for k,v in (edits.get('extra') or {}).items()}
    return [[edits[f'{i}.0'] for i in range(a,b+1) if edits.get(f'{i}.0')]+[x for i in range(a,b+1) for x in extra.get(i,[])] for a,b in GROUPS]
def plain(s):return re.sub(r'\W+',' ',s).strip().lower()
def numbers(s):return {n.replace(',','').rstrip('.') for n in re.findall(r'\d[\d,.]*',s.replace('S/4HANA',''))}
def fact_numbers(path=FACTS):
    text=path.read_text(encoding='utf8') if path.is_file() else ''
    part=re.search(r'^## Numbers\b.*?$(.*?)(?=^## |\Z)',text,re.M|re.S)
    return numbers(part[1]) if part else set()
def used(vault,idx):
    """Bullets already written for other jobs."""
    out={}
    for f in Path(vault).glob('*/*/edits.json'):
        if f.parts[-3]==str(idx):continue
        try:groups=bullets(json.loads(f.read_text(encoding='utf8')))
        except (ValueError,OSError,TypeError):continue
        for b in sum(groups,[]):out[plain(b)]=f.parts[-3]
    return out
def problems(edits,master_text,vault,idx,facts=None):
    groups=bullets(edits);every=sum(groups,[]);found=[]
    if any(len(g)<MIN_BULLETS for g in groups):found.append(f'Give every employer at least {MIN_BULLETS} bullets (use "extra").')
    if sum(bool(AI.search(b)) for b in groups[0])<MIN_AI:found.append(f'Show AI work in at least {MIN_AI} bullets of the current job.')
    before=used(vault,idx)
    for b in every:
        if plain(b) in before:found.append(f'Already used for job {before[plain(b)]}: {b}')
    if len({plain(b) for b in every})<len(every):found.append('A bullet is repeated.')
    known=numbers(master_text)|(fact_numbers() if facts is None else facts)
    for b in every:
        if numbers(b)-known:found.append(f'Number not in the master or the fact file {sorted(numbers(b)-known)}: {b}')
    return found
def check(*a,**k):
    found=problems(*a,**k)
    if found:raise ValueError('Bullet rules: '+' | '.join(found))
