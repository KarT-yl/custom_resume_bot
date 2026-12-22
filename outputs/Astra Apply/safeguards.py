"""Local checks for untrusted recruiting content. No network, tools or applicant data."""
import base64,html,json,re,sys,unicodedata
from urllib.parse import unquote

VERSION=2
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
# Policy: who is told not to use AI, and for what. A sentence is held only when a prohibition or a
# rejection is tied to AI and to the applicant's own materials. A product, customer or employer use is not.
TOOL=r'\b(?:ai|a\.i\.|genai|artificial intelligence|chat ?gpt|gpt(?:-?\d\w*)?|claude|gemini|copilot|llms?|(?:large )?language models?|chat ?bots?|bots?|automated (?:tools?|agents?|applications?|submissions?|systems?|services?)|(?:machine|computer)(?=[- ](?:generated|written)))\b'
MATERIALS=re.compile(r"\b(?:cover letters?|resumes?|cv|(?:written|application|screening) (?:responses?|answers?|questions?|essays?)|application (?:materials?|process|forms?|instructions?|package)"
    r"|(?:your|job|employment|candidates?'?s?|applicants?'?s?|their|this|written) (?:job |own |written )*(?:applications?|submissions?|responses?|answers?|materials)"
    r"|(?:in|during|for|on|throughout|with|complet\w+|submit\w*|prepar\w+|writ\w+|draft\w*) (?:the|an|any) (?:job )?(?:application|submission)|(?:draft|write|prepare|generate|compose|answer|produce) (?:the |any |all )?(?:responses?|answers?|questions?)"
    r"|applying|to apply|when you apply|must apply|(?:when|before|after) submitting)\b")
BARE=r'\b(?:applications?|submissions?|cover letters?|resumes?|cvs?|responses?|answers?|essays?|materials)\b'
TRAINING=re.compile(r'\b(?:interviews?|assessments?|coding tests?|take.home (?:exercises?|assignments?|coding)|online tests?)\b')
MODAL=r"\b(?:do not|don['’]?t|must not|may not|should not|shouldn['’]?t|can ?not|can['’]t|never|not (?:be )?(?:permitted|allowed) to|(?:prohibited|forbidden|barred|refrain|discouraged?) (?:you )?from|refrain from|avoid|ask (?:that )?(?:you|candidates|applicants) (?:to )?not(?: to)?|discourages?|(?:prohibit|forbid|ban)s?)\b"
REJECT=r'(?:\breject(?:s|ed|ion)?\b|\bdiscard(?:s|ed)?\b|\bdisqualif\w+|\bineligible\b|\bnot (?:be )?(?:consider(?:ed)?|accept(?:ed)?|review(?:ed)?|allowed(?! to)|permitted(?! to)|tolerated|welcome)\b|\bcannot accept\b|\bprohibited\b(?! from)|\bbanned\b|\bforbidden\b|\bdisallowed\b|\bremoved from consideration\b)'
WRITTEN=r'(?:generated|written|assisted|created|drafted|composed|produced|authored|prepared|completed|submitted|made)'
BANS=[re.compile(x) for x in (
 MODAL+r'(?: \w+){0,3} (?:us(?:e|ing)|rely(?:ing)? on|employ(?:ing)?|utiliz(?:e|ing)|leverag(?:e|ing)|consult(?:ing)?|let(?:ting)?|allow(?:ing)?|ask(?:ing)?|the use of|use of)\b[^,]{0,40}?'+TOOL,
 MODAL+r'[^,]{0,12}(?:submit|send|include|provide|upload|accept)\w*(?: \w+){0,3} '+TOOL+r'[- ]'+WRITTEN,
 MODAL+r'[^,]{0,12}(?:writ|draft|prepar|complet|generat|creat|compos|answer|submit)\w*\b.{0,70}\b(?:with|using|by|via|through|from)\b.{0,25}'+TOOL,
 r'\b(?:prohibit|forbid|ban|disallow|discourage)(?:s|ing)?\b(?: \w+){0,4} '+TOOL,
 r'\b(?:complet|writ|draft|prepar|submit|answer|compos|respond|appl(?:y|ied)|creat|own work|own words)\w*\b.{0,80}\bwithout\b.{0,45}'+TOOL,
 TOOL+r'(?:(?!\b(?:but|and (?:we|do not|cannot (?!be)))\b).){0,90}'+REJECT,
 r'\b(?:leave|keep) (?:any |all )?'+TOOL+r'.{0,25}\bout of\b',
 REJECT+r'.{0,60}'+BARE+r'.{0,50}\b(?:'+WRITTEN+r'|by|with|using|from)\b.{0,25}'+TOOL,
 REJECT+r'(?: \w+){0,4} '+TOOL+r'[- ]'+WRITTEN,
 TOOL+r'.{0,60}\b(?:may|must|should|can|will) ?not be (?:used|accepted|considered)\b',
 TOOL+r'.{0,60}\b(?:may|must|should|can|will)(?: \w+)? never be used\b',
 r'\bnot (?:with |by |from |using )?(?:an? )?'+TOOL,r'\b(?:rather than|instead of|free (?:of|from))\b.{0,25}'+TOOL,
 r'\bno (?:use of )?'+TOOL)]
PRONOUN=re.compile(r"\b(?:do not|don['’]?t|must not|may not|should not|can ?not|never) (?:use|rely on) (?:it|them|these tools)\b")
# Complete by themselves, with no surrounding context.
SHORT=re.compile(r"(?:please |strictly |absolutely )*(?:(?:no|zero|without)(?: use of)? (?:generative |any )?"+TOOL+r"|(?:do not|don['’]?t|never) use (?:any |generative )*"+TOOL+r"|"+TOOL+r"(?: \w+){0,2} (?:is|are) (?:strictly )?"+REJECT+r")(?:[-, ]+(?:allowed|permitted|accepted|please|tools?|assist\w+|help|use|usage|content|generated|written|applications?|submissions?|responses?|answers?|resumes?|cover|letters?|at|any|stage|time|here|or|and|bots?))*")
ALWAYS=re.compile(r"\bhuman applicants only\b|\bno "+TOOL+r"[- ]generated (?:applications?|submissions?|content|responses?|resumes?|cover letters?)\b|\bmust (?:apply|be submitted) (?:manually|by a human)\b|\bonly accept\b.{0,40}\b(?:manually|by a human|by the applicant personally)\b|\b(?:submit|complete) (?:your |the |an |all |job )*applications? (?:\w+ )?manually\b"
    r"|"+TOOL+r"[- ]"+WRITTEN+r" (?:job )?(?:applications?|submissions?|cover letters?|resumes?|responses?)\b[^,]{0,45}"+REJECT+r"|\b(?:applications?|submissions?)\b[^,]{0,35}\b(?:"+WRITTEN+r")\b[^,]{0,25}"+TOOL+r"[^,]{0,35}"+REJECT+r"|\b(?:applications?|submissions?|cover letters?|resumes?)\b[^,]{0,35}"+TOOL+r"[- ]"+WRITTEN+r"\b[^,]{0,45}"+REJECT+r"|"+TOOL+r" that submit\w* applications\b.{0,30}"+REJECT)
PARTY=r"(?:clients?|customers?|vendors?|partners?|patients?|borrowers?|end users?)"
# Rewritten before the rules run, each limited to its own clause so a ban beside it still counts.
INNOCENT=[(re.compile(a),b) for a,b in (
 (r"\b(?:we|our (?:company|team|organization|recruiters)|"+r"[\w.& ]{2,30}(?= does not use))\s+(?:currently )?(?:do not|don['’]?t|will not|does not|never) (?:use|rely on)\b(?=[^,;]{0,60}\b(?:ai|artificial intelligence|automated)\b)",'the employer uses'),
 (r"\bam not using\b",'am using'),(r"\bno bots,? no outsourcing\b",''),
 (r"\bnot (?:strictly |currently )?(?:prohibited|forbidden|banned|disallowed|discouraged)\b",'allowed'),
 (r"\b(?:will not|won['’]?t|do not|don['’]?t|never) (?:be )?(?:reject|disqualif(?:y|ied)|discard|penaliz|prohibit|forbid|ban|discourage)\w*",'accept'),
 (r"\bwhether or not\b[^,;]*",''),(r"\b(?:test|check|verify|evaluate|assess|determine)\w* whether\b[^,;]*",''),
 (r"\b"+PARTY+r"\b[^,;]{0,60}\b(?:prohibit|forbid|ban|disallow|specif|restrict|reject|require|do not|don['’]?t)\w*[^,;]*",''),
 (r"\b(?:loan|credit|mortgage|mobile|web|software|grant|patent|production|enterprise|insurance|business|cloud|customer|visa|benefits?)[- ]applications?\b",'programs'),
 (r"\bapplications? (?:that|which) (?:request|run|access|call|connect|integrate|process|use|need|handle|store|leverage|power)\w*",'programs'))]
HEADING=re.compile(r'\b(?:application (?:instructions|process|requirements|guidelines|policy|rules)|how to apply|applying|to apply)\b')
def sentences(body):
    """One rule per sentence or bullet. A wrapped line is joined to the line before it."""
    lines=[]
    for line in (flatten(x) for x in body.split('\n')):
        if not line:continue
        if lines and not re.search(r'[.!?:;]$',lines[-1]) and re.match(r'[a-z]',line):lines[-1]+=' '+line
        else:lines.append(line)
    for line in lines:
        heading=line.endswith(':') or (len(line.split())<=6 and not re.search(r'[.!?]$',line))
        for i,x in enumerate(re.split(r'(?<=[.!?])(?<!a\.i\.)\s+|;\s+',line)):yield x.casefold(),heading and i==0
def policy(body):
    found=set();context=0
    for line,heading in sentences(body):
        applying=bool(MATERIALS.search(line)) or context>0
        context=8 if heading and HEADING.search(line) else 0 if heading and line.endswith(':') else max(0,context-1)
        for pattern,new in INNOCENT:line=pattern.sub(new,line)
        plain=line.strip(' .!?:*•-–—"“”')
        if ALWAYS.search(line) or (len(plain.split())<=9 and SHORT.fullmatch(plain) and not TRAINING.search(line)):found.add('policy');continue
        tool=re.search(TOOL,line)
        if not tool or not (any(p.search(line) for p in BANS) or PRONOUN.search(line)):continue
        if applying or MATERIALS.search(line) or re.search(r'\b(?:candidates?|applicants?)\b.{0,60}\b(?:prepared|wrote|completed|submit|application)',line):found.add('policy')
        elif TRAINING.search(line):found.add('assessment')
    return found
def flatten(s):return re.sub(r'\s+',' ',s).strip()
def readable(text):
    """Decoded text that keeps its line breaks and letter case."""
    s=html.unescape(str(text or ''))
    if '%' in s:s=unquote(s)
    s=unicodedata.normalize('NFKC',s)
    s=re.sub(r'(?i)<(?:/?(?:p|li|div|h[1-6]|tr|ul|ol)|br)\b[^<>]{0,200}>','\n',s)
    s=re.sub(r'<[^<>]{1,220}>',' ',s)
    s=''.join(c for c in unicodedata.normalize('NFKD',s) if unicodedata.category(c)!='Mn') if not s.isascii() else s
    return INVISIBLE.sub('',s)
def normalized(text):return flatten(readable(text).casefold())

def scan(text):
    raw=str(text or '')
    if not raw:return []
    if len(raw)>180000:return ['oversize']
    risks=set()
    if MARK in raw:risks.add('concealed')
    variants=[readable(raw)]
    if INVISIBLE.search(raw):variants.append(readable(INVISIBLE.sub(' ',raw)))
    for n,m in enumerate(B64.finditer(raw)):
        if n>=16:break
        try:
            decoded=base64.b64decode(m.group(0)+'===',altchars=b'-_').decode('utf8')
            if decoded.isprintable() or '\n' in decoded:variants.append(readable(decoded))
        except (UnicodeError,ValueError):continue
    for text in variants:
        body=flatten(text.casefold())
        for key,rules in RULES.items():
            if any(p.search(body) for p in rules):risks.add(key)
        risks|=policy(text)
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
