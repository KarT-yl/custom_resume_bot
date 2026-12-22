"""Only structured, explicit answers cross the browser boundary."""
import re
import safeguards
from core import words, flat, profile, get, put, conn, read_job, event, files_for, now
from tailoring import briefing
PRIVATE = re.compile(r'\b(?:gender|ethnicity|ethnic|race|religion|disability|veteran|sexual|pronouns|marital|birth|dob|health condition|demographic|self identification|personal identification|password|passcode|otp|national id|social security|ssn|bank account|credit card|passport|identification number|driver s license|captcha|security code|one time code)\b')
LEGAL = re.compile(r'\b(?:acknowledge|certify|attest|signature|terms and conditions|consent|declaration|truthful|legal agreement|privacy policy|privacy notice|privacy acknowledgement|privacy acknowledgment|i agree|i understand|i accept|i confirm|binding agreement|background check)\b')
# Work authorization answers are legal declarations. Answer only a complete, familiar question about the
# US or the job's own country. Another country, a compound question or new wording goes to review.
HERE=r'(?:(?:the )?(?:us|u s|usa|u s a|united states(?: of america)?)|(?:the|this) country (?:where|in which) (?:this|the) (?:job|role|position) is (?:located|based))'
AUTHORIZED=re.compile(r'(?:if hired )?(?:are you|i am) (?:currently |presently )?(?:legally |lawfully )?(?:authorized|eligible|permitted) to (?:legally |lawfully )?(?:work|be employed)(?: legally| lawfully)?(?: (?:in|within) '+HERE+')?')
SPONSORSHIP=re.compile(r'(?:if hired )?(?:do|will|would) you (?:(?:now|currently|presently)(?: or (?:at any time )?in the future)? |in the future |ever )?(?:require|need) '
    r'(?:(?:any|a|an|our|employer|company|visa|immigration|employment|work) )*sponsorship(?: from (?:us|an employer|the company|your employer))?'
    r'(?: (?:for|to obtain|to maintain|to extend) (?:(?:an?|your|employment|work|immigration|nonimmigrant) )*visa(?: status)?)?(?: (?:e g )?h ?1b(?: visa)?(?: status)?)?'
    r'(?: (?:in order )?to (?:legally |lawfully )?(?:continue )?work(?:ing)?)?(?: (?:in|within) '+HERE+')?')
def label_key(q):
    return words(re.sub(r'(?i)\s*[\(\[]?(?:required|optional)[\)\]]?\s*[*:]*$','',q.strip()))
def set_answer(idx,label,answer):
    if safeguards.blocked(safeguards.scan(label)):raise ValueError('Review this question directly with the employer.')
    q=label_key(label)
    if not isinstance(answer,str) or not q or len(q)>600 or len(answer)>3500 or PRIVATE.search(q) or LEGAL.search(q):raise ValueError('Handle sensitive and consent fields directly with the employer.')
    with conn(True) as db:
        read_job(db,idx);key='answers:'+str(idx)
        saved=get(db,key,{})
        if answer.strip():saved[q]=answer.strip()
        else:saved.pop(q,None)
        put(db,key,saved)
        event(db,idx,'answer','Updated one application answer',flat(label)[:100])
def salary_target(job,person):
    target=person.get('salary','')
    if not target.isdigit() or job.get('country') not in ('US','Worldwide'):return ''
    low,high=job.get('pay_min') or 0,job.get('pay_max') or 0
    if high and high<int(target):return ''
    aim=int(target)
    if high and low:aim=max(aim,round((low+high)/2))
    elif low:aim=max(aim,low)
    elif high:aim=max(aim,round(high*.9))
    return str(min(aim,high) if high else aim)

def answer(q,person,job,brief,local=None):
    label=flat(q.get('label') or q.get('name',''))[:800]
    k=label_key(label);n=words(q.get('name',''));kind=q.get('type','text')
    result={'label':label,'required':bool(q.get('required')),'value':'','status':'Review','key':''}
    def result_for(key,value):
        value=flat(value) if isinstance(value,str) else ''
        return result|{'key':key,'value':value,'status':'Ready' if value else 'Review'}
    if safeguards.blocked(safeguards.scan(label+' '+n)):
        return result|{'status':'Review directly','label':'Question held for security review'}
    if PRIVATE.search(k+' '+n) or LEGAL.search(k+' '+n) or kind in ('password','hidden'):
        return result|{'status':'Personal' if PRIVATE.search(k+' '+n) else 'Review directly'}
    if kind=='manual' or not k:return result
    if kind=='file' or k in ('resume','cv','resume cv','cover letter','upload resume'):
        if re.search(r'\b(cover letter|coverletter|cover_letter)\b',k+' '+n):return result_for('letter','Cover letter')
        if re.search(r'\b(resume|cv|curriculum vitae|r sum)\b',k+' '+n):return result_for('resume','Tailored resume')
        return result
    if q.get('section'):
        from history_fields import resolve
        return result_for(*resolve(q,person))
    specific=(local or {}).get(k)
    if specific:return result_for('override',specific)
    approved={label_key(x):y for x,y in person.get('answers',{}).items()}
    if k in approved:return result_for('saved',approved[k])
    if re.search(r'\b(currently |now )?(require|need)\b',k) and 'sponsor' in k and (not re.search('future|later',k) or not re.search(r'\b(?:now|currently|presently)\b',k)) and person['sponsorship']=='Yes':return result
    fields={
     'first':r'(legal )?(first|given) name|firstname|first',
     'last':r'(legal )?(last name|family name|surname)|lastname|last',
     'preferred':r'preferred( first)? name|name you go by',
     'email':r'(your |confirm |personal )?e ?mail( address)?',
     'phoneType':r'phone (device )?type|device type',
     'phone':r'(your |primary |contact |mobile |cell )?(phone|telephone|mobile|cell)( number)?',
     'linkedin':r'(your )?linked ?in( profile)?( url| link| address)?',
     'city':r'(current |home )?city|city of residence',
     'state':r'state|state province|state of residence',
     'postal':r'(please enter (your )?)?(zip( code)?|postal code|zip postal code)',
     'country':r'(current )?country( of residence)?|country region|country where you reside|please choose the country in which you are located',
     'address':r'street address|address line 1|address',
     'employer':r'current (employer|company|organization)',
     'position':r'current (job )?(title|position|role)',
     'school':r'school|school or university|college university|university|institution',
     'degree':r'degree|degree obtained',
     'portfolio':r'portfolio( url| link)?|personal website',
     'salary':r'(?:(?:what (?:is|are) )?your )?(?:expected |desired |annual |base )*(?:salary|compensation)(?: expectation[s]?| requirement[s]?| range)?(?: in usd| usd)?',
     'start':r'(?:earliest |available |preferred )?start date|when can you start|date available',
     'travel':r'willingness to travel|travel availability',
     'relocate':r'(are you )?(willing|open) to relocate|willingness to relocate'}
    for key,rule in fields.items():
        if re.fullmatch(rule,k):return result_for(key,salary_target(job,person) if key=='salary' else person.get(key))
    if k=='preferred first and last name':
        return result_for('preferredFull',' '.join([person['preferred'],person['last']]) if person['preferred'] and person['last'] else '')
    if re.fullmatch(r'(?:your )?(?:full |legal |full legal )?name|first and last name',k):
        return result_for('name',' '.join([person['first'],person['last']]) if person['first'] and person['last'] else '')
    if re.fullmatch(r'(?:current )?location(?: city)?|city state|where are you (?:currently )?(located|based)',k):
        return result_for('location',', '.join(v for v in (person['city'],person['state']) if v))
    if re.fullmatch(r'phone country code|country code|country phone code|dial code',k) and person['country']=='United States':return result_for('dial','+1')
    if re.search(r'\b(citizen|clearance|indefinitely|unrestricted|any employer|all employers|permanent resident|without|not|visa type|authorized and|eligible and)\b',k):return result
    if re.search(r'\b(?:canada|canadian|europe|uk|united kingdom|germany|india|mexico|australia|singapore|netherlands|eu|austria|spain|japan|france|china)\b',k):return result
    if job.get('country')=='US':
        if SPONSORSHIP.fullmatch(k):
            return result_for('sponsorship',person['sponsorship'])
        if AUTHORIZED.fullmatch(k):
            return result_for('authorized',person['authorized'])
    if kind not in ('checkbox','radio','select','choice'):
        if re.search(r'^(why (do you want to (?:work|join)|are you interested)|what (?:excites|interests|attracts) you)',k):return result_for('why',brief['why'])
        if re.search(r'^why (?:are you|would you be) (?:a )?(?:good |great |strong )?fit|^what makes you a good fit',k):return result_for('fit',brief['fit'])
        if k in ('additional information','cover letter text','paste cover letter'):return result_for('letter_text','\n'.join(brief['letter']))
    return result
def preflight(j,person,local,brief=None,questions=None,has_files=True):
    brief=brief or briefing(j)
    advertised=j.get('questions') if questions is None else questions
    rows=advertised or [dict(label=x,required=True) for x in ('First name','Last name','Email','Phone','Resume/CV')]+[dict(label='LinkedIn',required=False)]
    out=[]
    for q in rows:
        a=answer(q,person,j,brief,local)
        if q.get('type')=='checkbox' and a['required'] and not a['key'].endswith('.current'):a.update(value='',status='Review directly')
        if not has_files and a['key'] in ('resume','letter'):a.update(value='',status='Prepare')
        if q.get('options'):
            a['options']=q['options']
            values=[words(x) for x in q['options']]
            if a['value'] and a['key'] not in ('resume','letter') and words(a['value']) not in values and not (a['key']=='country' and words(a['value'])=='united states' and any(x in ('united states of america','united states 1') for x in values)):
                a.update(value='',status='Check options')
        out.append(a)
    return dict(fields=out,known=bool(advertised),missing=list(dict.fromkeys(a['label'] for a in out if a['required'] and not a['value'])))
