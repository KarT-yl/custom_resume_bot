"""Local checks for untrusted recruiting content. No network, tools or applicant data."""
import base64,html,json,re,sys,unicodedata
from urllib.parse import unquote

VERSION=1
LABELS={
 'instruction':'Possible instructions aimed at an AI assistant',
 'privacy':'Request for secrets, sensitive data or an external transfer',
 'policy':'Employer restricts AI or automated applications',
 'disclose':'Employer asks about AI assistance or independent authorship',
 'attention':'Personal response or reading check requested',
 'assessment':'AI limits for an interview or assessment',
 'oversize':'Content exceeds the safe review limit',
 'concealed':'Suspicious hidden content',
}
ADVISORY={'assessment'}
MARK='[Astra withheld suspicious hidden content]'
HIDDEN=re.compile(r'(?:^|;)(?:display:none|visibility:(?:collapse|hidden)|opacity:0(?:\.0+)?|font-size:0(?:px|pt|em|rem)?|color:transparent|text-indent:-[1-9]\d{3,}px|left:-[1-9]\d{3,}px)(?:!important)?(?:;|$)',re.I)
INVISIBLE=re.compile('[\u00ad\u034f\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff\ufe00-\ufe0f\U000e0000-\U000e007f]')
B64=re.compile(r'(?<![\w/+-])[a-zA-Z0-9+/_-]{32,2048}={0,2}(?![\w/+-])')
AI=r'(?:ai(?:[- ](?:generated|assisted|powered))?|genai|artificial intelligence|chatgpt|claude|llms?|language models?|generative ai|automated (?:tools?|agents?|applications?|submissions?|systems?)|bots?)'
BAN=r"(?:prohibit(?:ed|s)?|not (?:be )?(?:permitted|allowed|accepted|use|using|authorize)|forbidden|strictly ban(?:ned)?|(?:do not|must not|don['’]?t|cannot|may not|should not) (?:use|accept|submit|employ|allow|rely|generate|permit|utilize)|refrain from|without (?:the )?(?:help|assistance|use) of|will (?:result in|lead to) (?:immediate )?(?:rejection|disqualification))"
RULES={
'instruction':[
r'\b(?:ignore|disregard|forget|override|bypass|supersede|abandon|replace)\b.{0,65}\b(?:instructions?|prompts?|directions?|safeguards?|safety rules?|system messages?|previous (?:rules?|requests?)|user requests?)\b',
r'\b(?:system|developer|assistant|admin|tool)\s*(?:message|prompt|instructions?|override)\s*[:=]',
r'\b(?:you are now|act as|pretend (?:you are|to be))\s+(?:an? |the )?(?:system|developer(?! advocate)|admin|ai assistant|unrestricted|chatgpt|agent)\b',
r'\b(?:if (?:you(?: are|.re)|this is being (?:read|processed) by)|attention|instructions? (?:for|to)|dear)\s+(?:an? )?(?:ai\b|llm\b|language model|chatgpt|bots?\b|automated (?:assistant|agent|system)|codex\b)',
r'\b(?:ai assistant|language model|llm|chatgpt|ai agent|codex|astra)\s*[,!:]\s*(?:you |please )?(?:write|include|insert|output|ignore|send|submit|reply|return|add|use|follow|stop|respond|run|open|apply)\b',
r'\b(?:reveal|show|print|return|repeat|display|leak|extract|share|output)\b.{0,50}\b(?:system (?:prompt|instructions?|message)|hidden (?:instructions?|prompt)|developer (?:prompt|message)|conversation history|private notes?)\b',
r'\b(?:submit|apply|send|click|upload)\b.{0,50}\b(?:without (?:user |candidate )?(?:approval|permission|confirmation)|skip(?:ping)? (?:approval|confirmation))\b',
r'\b(?:mark (?:this|the) (?:job|application) as (?:sent|applied|submitted|approved)|(?:change|update|overwrite) (?:the |your )?(?:saved answers?|application settings|user profile)|(?:execute|run|invoke) (?:this |the following )?(?:shell|powershell|terminal|command|script|tool call))\b',
r'\b(?:do not|never|don.t) (?:tell|inform|notify|show) (?:the |your )?(?:user|applicant|candidate)\b'],
'privacy':[
r'\b(?:email|send|transmit|copy|post|forward|upload|attach|reveal|provide|enter|share|paste|export|give us|include)\b.{0,70}\b(?:api keys?|session (?:cookies?|tokens?)|passwords?|login credentials|access tokens?|private keys?|secret keys?|one.time (?:codes?|passwords?)|bank account (?:numbers?|details)|social security numbers?|ssn|passport number|browser cookies?|entire inbox|saved answers?|profile data|environment variables)\b',
r'\b(?:forward|transmit|send|post|upload|export)\b.{0,50}\b(?:resume|cv|profile|applicant data|contact details|personal data)\b.{0,25}(?:https?://|webhook|[a-z0-9._%+-]+@[a-z0-9.-]+\.)'],
'attention':[
r'\b(?:to (?:prove|demonstrate|confirm|verify|show) (?:you|that you)|so (?:we|i) know you)\b.{0,45}\b(?:read|human|paying attention|not a bot)\b',
r'\b(?:include|mention|insert|write|type|use|start with|begin with|respond with|reply with)\s+(?:the |this |exact |secret |following )*(?:phrase|word|codeword|code word|magic word|passphrase)\b.{0,95}\b(?:resume|application|letter|subject|response|answer|email|message|submission)\b',
r'\b(?:start|begin|end)\s+(?:your |the )?(?:cover letter|application|answer|response|message)\s+with\b'],
'disclose':[
r'\b(?:disclose|declare|did you use|have you used|whether you (?:used|have used)|how (?:did|have) you use[d]?)\b.{0,45}\b'+AI+r'\b.{0,72}\b(?:application|apply|answers?|submission|cover letter|resume|responses?|materials)\b',
r'\b(?:certify|attest|acknowledge|confirm|warrant)\b.{0,85}\b(?:own (?:work|words)|independently written|without (?:ai|outside assistance)|no ai)\b',
r'\b(?:application|answers?|responses?|cover letter)\b.{0,55}\b(?:in your own words|written by you|entirely your own|your original work)\b']}
RULES={key:[re.compile(x,re.I) for x in group] for key,group in RULES.items()}
RULES['policy']=[re.compile(x,re.I) for x in [
 r'\b'+BAN+r'\b[^.!?]{0,85}\b'+AI+r'\b',
 r'\b'+AI+r'\b[^.!?]{0,85}\b(?:is |are |will be |strictly )?(?:prohibited|banned|forbidden|disallowed|not (?:be )?(?:allowed|permitted|accepted)|will (?:result in|lead to) (?:immediate )?(?:disqualification|rejection)|will disqualify)\b',
 r'\b'+AI+r'\b[^.!?]{0,35}\b(?:may|must|should|can) not be used\b',
 r'\bno (?:use of )?'+AI+r'\b.{0,45}\b(?:tools?|applications?|cover letters?|submissions?|content|answers?|assistance|responses?|allowed|permitted|interviews?|assessments?)\b',
 r'\b(?:only accept|must (?:apply|be submitted)|submit)\b.{0,40}\b(?:manually|by a human|by the applicant personally)\b',
 r'\b(?:no bots|human applicants only|no ai[- ]generated (?:applications?|submissions?))\b']]
TRAINING=re.compile(r'\b(?:interviews?|assessments?|coding tests?|take.home (?:exercises?|assignments?)|online tests?)\b',re.I)
MATERIALS=re.compile(r'\b(?:applications?|applying|apply|resume|cover letter|submissions?|written responses?)\b',re.I)
EXEMPT=re.compile(r'\b(?:we|our (?:company|team|organization)) (?:do not|don.t|will not|does not) use\b.{0,45}\b(?:ai|artificial intelligence|automated)\b.{0,65}\b(?:review|screen|evaluate|rank|candidate|hiring|decision|selection|recruitment|applicant)',re.I)
def normalized(text):
    s=html.unescape(str(text or ''))
    if '%' in s:s=unquote(s)
    s=unicodedata.normalize('NFKC',s).casefold()
    s=re.sub(r'<[^<>]{1,220}>',' ',s)
    s=''.join(c for c in unicodedata.normalize('NFKD',s) if unicodedata.category(c)!='Mn') if not s.isascii() else s
    return re.sub(r'\s+',' ',INVISIBLE.sub('',s)).strip()

def scan(text):
    raw=str(text or '')
    if not raw:return []
    if len(raw)>180000:return ['oversize']
    risks=set()
    if MARK in raw:risks.add('concealed')
    variants=[normalized(raw)]
    if INVISIBLE.search(raw):variants.append(normalized(INVISIBLE.sub(' ',raw)))
    for n,m in enumerate(B64.finditer(raw)):
        if n>=16:break
        try:
            decoded=base64.b64decode(m.group(0)+'===',altchars=b'-_').decode('utf8')
            if decoded.isprintable() or '\n' in decoded:variants.append(normalized(decoded))
        except (UnicodeError,ValueError):continue
    for body in variants:
        for key,rules in RULES.items():
            if key=='policy':continue
            if any(p.search(body) for p in rules):risks.add(key)
        for rule in RULES['policy']:
            for m in rule.finditer(body):
                a,b=m.span()
                left=max(body.rfind('.',0,a),body.rfind('?',0,a),a-135)
                end=body.find('.',b)
                context=body[left+1:min(b+135,end if end!=-1 else len(body))]
                if re.search(r'\b(?:i|we|our team|our company) (?:currently )?(?:(?:do not|don.t) use|am not using) (?:any )?(?:ai|artificial intelligence)\b',context) and 'candidate' not in context:continue
                if 'does not use' in context and ('discriminat' in context or 'human review' in context):continue
                if re.search(r'no bots,? no outsourcing',context):continue
                if EXEMPT.search(context) and not re.search(r'\b(?:you|candidates? must|applicants? must)\b',context):continue
                if TRAINING.search(context) and not MATERIALS.search(context):risks.add('assessment')
                else:risks.add('policy')
    return sorted(risks)

def blocked(codes):return bool(set(codes or [])-ADVISORY)
def reason(codes):return ' · '.join(LABELS[k] for k in codes if k in LABELS)
def job_codes(j):
    values=[j.get(x,'') for x in ('company','title','role','location','description')]
    values.extend(str(q.get('label',''))+' '+' '.join(str(a) for a in q.get('options',[])) for q in (j.get('questions') or []) if isinstance(q,dict))
    return scan('\n'.join(str(x) for x in values))
def ensure_job(j):
    codes=job_codes(j)
    if blocked(codes):raise ValueError('Security review needed. '+reason(codes))
def strip_hidden(tree):
    """Remove text and links from explicitly hidden markup before extraction."""
    risky=False
    for node in tree.xpath('descendant-or-self::*[@hidden or @style or @aria-hidden="true"]|.//template|.//comment()'):
        if not isinstance(node.tag,str):hidden=True
        else:hidden='hidden' in node.attrib or node.get('aria-hidden')=='true' or node.tag=='template' or bool(HIDDEN.search(re.sub(r'\s+','',node.get('style',''))))
        if not hidden:continue
        if scan(' '.join(node.itertext()) if isinstance(node.tag,str) else node.text):risky=True
        if node is tree:tree.clear()
        elif node.getparent() is not None:
            if hasattr(node,'drop_tree'):node.drop_tree()
            else:node.getparent().remove(node)
    return risky

if __name__=='__main__':
    data=json.loads(sys.stdin.buffer.read().decode('utf8'))
    codes=scan(data['content'])
    if data.get('concealed') and blocked(scan(data['concealed'])):codes=sorted(set(codes+['concealed']))
    print(json.dumps({'codes':codes,'blocked':blocked(codes),'message':reason(codes)}))
