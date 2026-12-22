'use strict';
// Browser worker. Standard input only. Simulation uses a disconnected context and synthetic identity.
const path=require('node:path'), fs=require('node:fs'), {spawnSync}=require('node:child_process');
const {chromium}=require('playwright');
const norm=s=>String(s||'').toLowerCase().normalize('NFKD').replace(/[^a-z0-9]+/g,' ').trim();
const hosts={
 Greenhouse:['job-boards.greenhouse.io','boards.greenhouse.io'],
 Lever:['jobs.lever.co'], Ashby:['jobs.ashbyhq.com'], SmartRecruiters:['jobs.smartrecruiters.com']
};
function validUrl(input,job) {
 const u=new URL(input), [kind,slug,ref]=job.binding;
 if(u.protocol!=='https:' || u.port || u.username || u.password) return false;
 if(kind==='Workday') return require('./workday.cjs').workdayUrl(u,job);
 if(!hosts[kind]?.includes(u.hostname))return false;
 const parts=u.pathname.split('/').filter(Boolean);
 if(parts[0]!==slug)return false;
 if(kind==='Greenhouse')return parts.length===3 && parts[1]==='jobs'&&parts[2]===ref;
 if(kind==='SmartRecruiters')return parts.length===2 && (parts[1]===ref||parts[1]?.startsWith(ref+'-'));
 if(kind==='Lever')return parts[1]===ref && (parts.length===2 || parts.length===3 && parts[2]==='apply');
 if(kind==='Ashby')return parts[1]===ref && (parts.length===2 || parts.length===3 && parts[2]==='application');
 return false;
}
function fixture(kind, test) {
 const txt=(name,label,type='text',required=true)=>'<label>'+label+'<input name="'+name+'" type="'+type+'" '+(required?'required':'')+'></label>';
 const fullname=({
  Lever:txt('name','Full name'),
  Ashby:'<div class="ashby-application-form-question-entry"><div class="ashby-application-form-question-title">Your full name *</div><input name="_systemfield_name" required></div>',
  Workday:'<div><label for="given">Given name</label><input id="given" name="first_name" required><label for="surname">Family name</label><input id="surname" name="last_name" required></div>',
  SmartRecruiters:'<input name="first_name" aria-label="First name" required><span id="last">Last name</span><input name="last_name" aria-labelledby="last" required>',
  Greenhouse:txt('first_name','First Name')+txt('last_name','Last Name')
 })[kind];
 const unknown=test==='unknown'?txt('unanswered','How many years have you used ABAP?'):'';
 const challenge=test==='frameGate'?'<iframe title="CAPTCHA check" srcdoc="<p>Test only</p>"></iframe>':test==='challenge'?'<h2>Verify you are human</h2>':test==='login'?'<h2>Sign in to apply</h2>':'';
 const consent=test==='consent'?txt('legal','I certify this information is accurate','checkbox'):'';
 const branching=test==='branch'?'<input id="branch" aria-label="Explain your permit status" hidden>':'';
 const duplicate=test==='duplicate'?'<p>You have already applied for this role.</p>':'';
 const extra=test==='ambiguous'?'<button type="submit">Submit</button>':test==='unrecognized'?txt('extra','Upload your professional license','file'):'';
 const submitText=kind==='Lever'?'Submit application':kind==='SmartRecruiters'?'Submit':'Submit Application';
 return '<!doctype html><meta charset=utf-8><p>Offline simulation · synthetic profile</p><h1>Sample Analyst</h1>'+challenge+duplicate+
 (test==='foreignAction'?'<form action="https://other.example.test/fake">':'<form>')+fullname+txt('email','Email','email')+txt('phone','Phone','tel')+txt('linkedin','LinkedIn URL','url')+
 '<label>Will you require sponsorship?<select required name=sponsorship><option value="">Choose</option><option>Yes</option><option>No</option></select></label>'+
 '<fieldset><legend>Are you authorized to work in the US?</legend><label><input type=radio name=authorized value=Yes required>Yes</label><label><input type=radio name=authorized value=No>No</label></fieldset>'+
 '<label>Why are you interested in this role?<textarea name=why required></textarea></label>'+
 txt('resume','Resume/CV','file')+txt('cover','Cover Letter','file',false)+
 unknown+consent+branching+extra+'<button type=submit>'+submitText+'</button></form>'+
 '<script>const f=document.querySelector("form");f.onchange=()=>{let b=document.querySelector("#branch");if(b){b.hidden=false;b.required=true}};f.onsubmit=e=>{e.preventDefault();const data=new FormData(f);window.receipt=Object.fromEntries([...data.entries()].map(([k,v])=>[k,v.name||v]));document.body.innerHTML="'+(test==='uncertain'?'Waiting for a simulated receipt':'Offline simulation only. Application submitted successfully. Thank you for applying.')+'"};</script>';
}
function rehearsal(controls){
 // Reconstruct plain HTML controls from labels only. No employer URLs, scripts or values.
 const escape=x=>String(x||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');
 const names=new Map();
 const fields=controls.slice(0,160).map((q,i)=>{
  const t=q.type,label=escape(q.label||'Unlabeled question');
  const id='field'+i,required=q.required?' required':'';
  const hint='<label for="'+id+'">'+label+'</label>';
  const attr=' id="'+id+'" name="'+id+'"'+required;
  if(t==='radio'){
   if(!names.has(q.name))names.set(q.name,'radio'+i);
   return '<fieldset><legend>'+label+'</legend><label><input type="radio" name="'+names.get(q.name)+'" value="'+escape(q.option)+'"'+required+'>'+escape(q.option)+'</label></fieldset>'
  }
  if(t==='choice'){
   const options=(q.options||[]).map(x=>'<button type="button" aria-pressed="false" data-option="'+escape(x.toLowerCase())+'" onclick="this.setAttribute(&quot;aria-pressed&quot;,&quot;true&quot;)">'+escape(x)+'</button>').join('');
   return '<div class="ashby-application-form-field-entry" data-field-path="'+id+'"><label class="ashby-application-form-question-title'+(q.required?' _required_test':'')+'">'+label+'</label><div class="ashby-application-form-input-yesno">'+options+'<input type="checkbox" tabindex="-1" hidden name="'+id+'"></div></div>';
  }
  if(t==='manual')return '<div class="ashby-application-form-field-entry"><label class="ashby-application-form-question-title'+(q.required?' _required_test':'')+'">'+label+'</label></div>';
  if(t==='textarea')return hint+'<textarea'+attr+'></textarea>';
  if(t==='select')return hint+'<select'+attr+'><option value="">Choose</option>'+(q.options||[]).slice(0,250).map(v=>'<option>'+escape(v)+'</option>').join('')+'</select>';
  const type=['email','file','text','date','number','tel','url','checkbox'].includes(t)?t:'text';
  return hint+'<input type="'+type+'"'+attr+'>'
 }).join('<br>');
 return '<!doctype html><meta charset=utf-8><h1>Offline rehearsal</h1><form>'+fields+'<button type=submit>Submit Application</button></form><script>document.querySelector("form").onsubmit=e=>{e.preventDefault();document.body.innerHTML="Offline rehearsal only. Application submitted successfully."}</script>';
}
async function fields(page) {
 return await page.locator('input,select,textarea').evaluateAll(list=>{
  const text=x=>(x?.innerText||x?.textContent||'').trim().replace(/\s+/g,' ');
  const entries=[...document.querySelectorAll('.ashby-application-form-field-entry')];
  const heading=g=>g?.querySelector('.ashby-application-form-question-title');
  function mandatory(g) {
   const title=heading(g);
   if(!title)return g?.getAttribute('aria-required')==='true';
   return g.getAttribute('aria-required')==='true'||title.matches('[aria-required=true],.required,[class*="_required_"]')||
    /[✱*]/.test(text(title))||[title,...title.children].some(el=>/[✱*]/.test(getComputedStyle(el,'::after').content));
  }
  const matched=new Set();
  const standard=list.map((el,index)=>{
   const type=(el.tagName==='SELECT'?'select':el.type||el.tagName).toLowerCase();
   if(type==='search'&&!el.closest('[data-automation-id^=formField-]'))return;
   if(['hidden','submit','button','reset','image'].includes(type)||el.disabled||el.readOnly||el.closest('.ashby-application-form-input-yesno'))return;
   const entry=el.closest('.ashby-application-form-field-entry,fieldset.ashby-application-form-input-radio-group');
   if(type!=='file' && (!el.getClientRects().length || getComputedStyle(el).visibility==='hidden'||el.getAttribute('aria-hidden')==='true'&&el.tabIndex===-1))return;
   const group=el.closest('fieldset,[role=radiogroup],.application-question,.field-wrapper,.application-additional,.ashby-application-form-question-entry');
   const labelled=(el.getAttribute('aria-labelledby')||'').split(' ').map(k=>text(document.getElementById(k))).join(' ').trim();
   const source=el.labels?.[0];
   const labelText=x=>{if(!x)return '';const y=x.cloneNode(true);y.querySelectorAll('input,textarea,select,button,script,style').forEach(a=>a.remove());return (y.textContent||'').trim().replace(/\s+/g,' ')};
   const own=labelText(source)||el.getAttribute('aria-label')||labelled;
   const question=labelText(group?.querySelector('legend,.application-label,.ashby-application-form-question-title,[data-automation-id="formLabel"]'));
   const alternate=labelText(el.parentElement?.querySelector('label'))||el.placeholder||el.name||el.id||'';
   let label=(type==='radio'?question||el.name:own||question||alternate).trim();
   if(entry&&type==='radio'&&heading(entry)){
    label=text(heading(entry))||question||label;
    matched.add(entry);
   }
   if(entry&&type!=='radio'&&!/consent/i.test(el.name)){
    matched.add(entry);
    if(!own&&!question&&heading(entry))label=text(heading(entry));
   }
   if(type==='file'&&!/passport|license|transcript|certificate/i.test(label)&&/resume|cover_letter|coverletter/i.test(el.name+' '+el.id))label=/cover/i.test(el.name+' '+el.id)?'Cover letter':'Resume';
   if(el.name==='location'&&/^current location/i.test(label))label='Current location';
   return {index,type:type==='search'?'text':type,label:label.slice(0,620),name:el.name||el.id||entry?.getAttribute('data-field-path')||'',option:own||el.value,
     required:el.required||el.getAttribute('aria-required')==='true'||/[✱*]/.test(label)||mandatory(entry)||!!group?.querySelector('[aria-required=true]'),
     accept:el.accept||'',combo:el.getAttribute('role')==='combobox',id:el.id,
     options:type==='select'?[...el.options].map(o=>o.text.trim()):[]};
  }).filter(Boolean);
  for(const [index,g] of entries.entries()){
   if(!g.getClientRects().length||getComputedStyle(g).visibility==='hidden')continue;
   const buttons=[...g.querySelectorAll('.ashby-application-form-input-yesno button[data-option]')];
   if(!buttons.length&&(matched.has(g)||!mandatory(g)))continue;
   const title=text(heading(g)),help=text(g.querySelector('.ashby-application-form-question-description'));
   const label=(title+(help&&buttons.length?' — '+help:'')).trim().slice(0,620);
   const name=g.getAttribute('data-field-path')||heading(g)?.htmlFor||'';
   const supported=buttons.length===2&&name&&['yes','no'].every(v=>buttons.some(b=>b.dataset.option===v&&text(b).toLowerCase()===v&&b.hasAttribute('aria-pressed')&&(!b.form||b.type==='button')));
   standard.push({index,type:supported?'choice':'manual',name,id:name,label:label||'Additional required question',required:mandatory(g),options:buttons.map(text)})
  }
  return standard
 });
}
async function hasGate(page){
 const selector=['iframe[src*="recaptcha" i]','iframe[src*="hcaptcha" i]','iframe[src*="challenges.cloudflare" i]',
   'iframe[title*="captcha" i]','iframe[title*="security challenge" i]','.cf-turnstile','.g-recaptcha','.h-captcha',
   'input[autocomplete="one-time-code"]','input[type=password]'].map(s=>s+':visible').join(',');
 return (await page.locator(selector).count())>0
}
async function outsideDestination(page){
 return page.evaluate(()=>{
  for(const element of document.querySelectorAll('form[action],button[formaction],input[formaction]')){
   const raw=element.getAttribute('formaction')||element.getAttribute('action');
   if(!raw)continue;
   try{
    const target=new URL(raw,document.baseURI);
    if(target.protocol!=='https:'||target.origin!==location.origin||target.username||target.password)return true
   }catch{return true}
  }
  return false
 })
}
function sameForm(a,b,ashbyReload=false){
 if(ashbyReload&&Array.isArray(a)&&Array.isArray(b)&&a.length===b.length){
  // Preserve the question UUID and group membership. Only the render prefix varies.
  const group=/^([a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12})_([a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12})$/i;
  const forward=new Map(),reverse=new Map();
  let inconsistent=false;
  b=b.map((field,index)=>{
   const prior=a[index];
   if(field.type!=='radio'||prior.type!=='radio'||!field.label||!field.option)return field;
   const old=group.exec(prior.name),current=group.exec(field.name);
   if(!old||!current||old[2]!==current[2])return field;
   if(forward.has(old[1])&&forward.get(old[1])!==current[1]||
      reverse.has(current[1])&&reverse.get(current[1])!==old[1])inconsistent=true;
   forward.set(old[1],current[1]);
   reverse.set(current[1],old[1]);
   return {...field,name:prior.name};
  });
  if(inconsistent)return false;
 }
 // Ashby gives optional disclosure groups a new UUID per page load.
 // Compare all question semantics and retain the raw name for browser interaction.
 const stable=x=>x.type==='radio'&&!x.required&&x.name?
  x.name.replace(/^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}(?=__systemfield_(?:eeoc_(?:gender|race|veteran_status)|data_consent_ack)$)/i,''):x.name;
 const shape=items=>items.map(x=>[x.type,stable(x),x.label,!!x.required,x.options||[],x.option||'',!!x.combo,x.section,x.row,x.column]);
 return Array.isArray(a)&&Array.isArray(b)&&JSON.stringify(shape(a))===JSON.stringify(shape(b))
}
async function contentCheck(page,p,questions){
 // No answers, profile, session state or files go to the text scanner.
 const data=await page.evaluate(()=>{
  const hidden=[];
  const walk=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT|NodeFilter.SHOW_COMMENT);
  let node,limit=0;
  while((node=walk.nextNode())){
   const parent=node.parentElement;
   if(!parent||parent.closest('script,style,noscript,svg,textarea,option'))continue;
   const t=node.nodeValue?.trim();
   if(!t)continue;
   const css=getComputedStyle(parent);
   if(node.nodeType===8||!parent.getClientRects().length||css.visibility==='hidden'||css.opacity==='0'||css.fontSize==='0px'||css.color==='rgba(0, 0, 0, 0)'||parent.closest('[hidden],[aria-hidden=true]')){
     hidden.push(t);limit+=t.length;if(limit>180000)break;
   }
  }
  return {content:document.body.innerText.slice(0,180001),concealed:hidden.join('\n').slice(0,180001)};
 });
 data.content+='\n'+questions.map(q=>[q.label,q.name,...(q.options||[])].join(' ')).join('\n');
 const r=spawnSync(p.python,['-B',path.join(__dirname,'..','safeguards.py')],{input:JSON.stringify(data),encoding:'utf8',timeout:8000,windowsHide:true});
 if(r.status!==0)throw new Error('Local content checks unavailable. Review this application.');
 return JSON.parse(r.stdout);
}
function mappings(p,fields) {
 const input=JSON.stringify({profile:p.profile,job:p.job,brief:p.brief,local:p.local||{},fields});
 const r=spawnSync(p.python,[path.join(__dirname,'map_fields.py')],{input,encoding:'utf8',windowsHide:true,timeout:15000});
 if(r.status!==0)throw new Error('Local answer resolver failed');
 return JSON.parse(r.stdout);
}
const captcha=/verify (?:that )?you are (?:a )?human|security check required|complete the captcha|verify your identity|enter (?:your |a )?verification code|sign in to apply/i;
const already=/you (?:have |[’']ve )?already applied|application (?:has )?already (?:been )?(?:sent|received|submitted)/i;
const confirmed=/thank you for (?:applying|your application)|application (?:successfully )?(?:submitted|received)(?: successfully)?|your application (?:was|has been) (?:successfully )?(?:sent|submitted|received)\b|we(?:'ve| have) received your application/i;
function pick(values,v){
 const exact=values.filter(x=>norm(x)===norm(v));
 if(exact.length===1)return exact[0];
 const long=values.filter(x=>norm(v)==='united states'&&/^united states( of america)?( 1)?$/.test(norm(x)));
 return long.length===1?long[0]:null;
}
const ashbyStorage='ashbyhq-infra-prd-main-app-uploaded-files-us-east-1.s3.us-east-1.amazonaws.com';
// Let the employer's embedded verification frame communicate with its own service.
// Interactive challenges still stop the worker. Never forward application files here.
function verificationRequest(req){
 const url=new URL(req.url());
 if(url.origin!=='https://www.recaptcha.net'||url.username||url.password||
    !url.pathname.startsWith('/recaptcha/enterprise/')||req.method()!=='POST'||
    req.isNavigationRequest()||req.redirectedFrom()||!['fetch','xhr'].includes(req.resourceType()))return false;
 const frame=req.frame();
 return !!frame.parentFrame()&&frame.url().startsWith('https://www.recaptcha.net/recaptcha/enterprise/')&&
  !/multipart|octet-stream|application\/pdf/i.test(req.headers()['content-type']||'');
}
async function signedAttachment(req,upload){
 const url=new URL(req.url());
 if(!upload.active||!upload.buffer?.length||url.origin!=='https://'+ashbyStorage||
    url.username||url.password||req.redirectedFrom()||req.isNavigationRequest())return false;
 const bytes=req.postDataBuffer();
 if(!bytes)return false;
 if(req.method()==='PUT'){
  return bytes.equals(upload.buffer)&&url.searchParams.get('X-Amz-Algorithm')==='AWS4-HMAC-SHA256'&&
   /^[0-9a-f]{64}$/i.test(url.searchParams.get('X-Amz-Signature')||'');
 }
 const type=req.headers()['content-type'];
 if(req.method()!=='POST'||!/^multipart\/form-data;/i.test(type)||bytes.length>upload.buffer.length+65536)return false;
 try{
  const form=await new Response(bytes,{headers:{'Content-Type':type}}).formData();
  const files=[...form.values()].filter(value=>typeof value!=='string');
  const params=new Map([...form].map(([key,value])=>[key.toLowerCase(),value]));
  return files.length===1&&files[0]===form.get('file')&&params.has('key')&&params.has('policy')&&
   /^[0-9a-f]{64}$/i.test(params.get('x-amz-signature')||'')&&
   Buffer.from(await files[0].arrayBuffer()).equals(upload.buffer);
 }catch{return false}
}
async function main(p) {
 const simulated=p.mode==='fixture', inspect=p.mode==='inspect', live=p.mode==='authorized';
 if(!simulated&&!inspect&&!live)throw new Error('No execution mode');
 if(live&&process.env.ASTRA_DATA)throw new Error('Test storage cannot submit applications');
 if(live&&(!p.permit||p.permit.length!==64||p.permit!==process.env.ASTRA_ONE_USE||Date.now()>p.deadline||!Number.isSafeInteger(p.deadline)))throw new Error('No current authorization');
 delete process.env.ASTRA_ONE_USE;
 if(!simulated&&!validUrl(p.url,p.job))throw new Error('Employer URL could not be verified');
 const kind=p.job.binding[0];
 const demo=simulated&&kind==='Workday'&&!p.controls&&p.scenario!=='login';
 if(demo){
  p.url='https://example.wd0.myworkdayjobs.com/Demo/job/Test/Sample_0';
  p.job.binding=['Workday','example.wd0.myworkdayjobs.com/example/Demo','/job/Test/Sample_0'];
 }
 const browser=await chromium.launch({channel:'msedge',headless:!live});
 let clicked=false;
 const result={status:'attention',detail:'',fields:[],answers:[],clicked:false};
 try{
  const ctx=await browser.newContext({offline:simulated,serviceWorkers:'block',acceptDownloads:false,viewport:{width:1280,height:960}});
  const page=await ctx.newPage();page.setDefaultTimeout(simulated?1500:4500);
  const stop=async detail=>{result.detail=detail;result.clicked=clicked;
   if(clicked)result.status='uncertain';
   if(p.shot&&!inspect&&!result.privateStep&&!await hasGate(page))await page.screenshot({path:p.shot,timeout:4000}).catch(()=>{});
   return result};
  const upload={active:false,error:''};
  page.on('response',response=>{
   const request=response.request();
   if(!upload.active||!['PUT','POST'].includes(request.method()))return;
   const bytes=request.postDataBuffer();
   if(!bytes?.includes(upload.buffer))return;
   if(!response.ok())upload.error='Attachment rejected by '+new URL(response.url()).hostname+' ('+response.status()+').';
   else upload.accepted=true;
  });
  await ctx.route('**/*',async route=>{
   const req=route.request(),u=new URL(req.url());
   if(demo&&req.method()==='GET'&&req.isNavigationRequest()){
    const html=req.url()===p.url?'<h1>Sample Analyst</h1><a aria-label="Apply for Sample Analyst" href="'+p.url+'/apply">Apply</a>':
     req.url()===p.url+'/apply'?'<h1>Sample Analyst</h1><a href="'+p.url+'/apply/applyManually">Apply Manually</a>':
     req.url()===p.url+'/apply/applyManually'?require('./demo-flow.cjs').fixture(kind,p.scenario):'';
    if(html)return route.fulfill({contentType:'text/html; charset=utf-8',body:html});
   }
   if(simulated||u.protocol!=='https:'||u.port||u.username||u.password)return route.abort();
   if(live&&Date.now()>=p.deadline)return route.abort();
   if(live&&kind==='Workday'&&u.origin!==new URL(p.url).origin){
    if(!['GET','HEAD','OPTIONS'].includes(req.method())||!/(^|\.)(myworkday\.com|myworkdaycdn\.com|workdaycdn\.com|workday\.com|myworkdayjobs\.com)$/.test(u.hostname))return route.abort();
   }
   if(req.isNavigationRequest()&&req.frame()===page.mainFrame()&&u.hostname!==new URL(p.url).hostname)return route.abort();
   if(inspect&&!['GET','HEAD','OPTIONS'].includes(req.method())){
    // Ashby renders public descriptions through two read-only queries. No mutations or form bodies.
    if(u.hostname!=='jobs.ashbyhq.com'||u.pathname!=='/api/non-user-graphql'||req.method()!=='POST')return route.abort();
    let op;try{op=req.postDataJSON()}catch{return route.abort()}
    if(!op||!['ApiJobPosting','ApiOrganizationFromHostedJobsPageName'].includes(op.operationName)||!/^\s*query\s/.test(op.query||'')||/\bmutation\b/i.test(op.query))return route.abort()
   }
   if(/^(?:localhost|127\.|10\.|192\.168\.|169\.254\.|172\.(?:1[6-9]|2\d|3[01])\.|\[)/.test(u.hostname)||u.hostname.endsWith('.local'))return route.abort();
   if(!['GET','HEAD','OPTIONS'].includes(req.method())&&!/(^|\.)(greenhouse\.io|lever\.co|ashbyhq\.com|smartrecruiters\.com|myworkdayjobs\.com)$/.test(u.hostname)){
    if(live&&kind==='Ashby'&&validUrl(page.url(),p.job)&&verificationRequest(req))return route.continue();
    if(live&&kind==='Ashby'&&u.hostname===ashbyStorage&&req.frame()===page.mainFrame()&&
       validUrl(page.url(),p.job)&&await signedAttachment(req,upload))return route.continue();
    if(upload.active&&['PUT','POST'].includes(req.method())&&req.postDataBuffer()?.includes(upload.buffer))
     upload.error='Attachment transfer blocked to '+u.hostname+'.';
    return route.abort();
   }
   return route.continue()
  });
  if(demo)await page.goto(p.url);
  else if(simulated)await page.setContent(p.controls?rehearsal(p.controls):
    kind==='Workday'||p.scenario==='multi'?require('./demo-flow.cjs').fixture(kind,p.scenario):fixture(kind,p.scenario));
  else{
   const resp=await page.goto(p.url,{waitUntil:'domcontentloaded',timeout:25000});
   if(!resp?.ok())return stop('Employer page unavailable ('+(resp?.status()||'unknown')+')');
   await page.locator('input, h1, h2').first().waitFor({state:'attached',timeout:7000}).catch(()=>{});
   if(!validUrl(page.url(),p.job))return stop('Employer link redirected. Review required.');
   if(kind==='Workday')await page.locator('a[href*="/apply"],[data-automation-id=jobPostingDescription]').first().waitFor({state:'attached',timeout:8500}).catch(()=>{});
   await page.waitForTimeout(1200);
  }
  const body=()=>page.locator('body').innerText({timeout:4000});
  return await require('./steps.cjs').run({
   p,page,simulated,demo,live,inspect,kind,result,stop,body,validUrl,fields,sameForm,mappings,contentCheck,hasGate,outsideDestination,captcha,already,confirmed,norm,pick,
   upload,markClick(){clicked=true;result.clicked=true}
  });
 }catch(e){
  result.status=clicked?'uncertain':'attention';result.clicked=clicked;
  result.detail=(result.privateStep?'Complete the employer step directly.':(e.message||String(e)).split('\n')[0].slice(0,240));return result
 }finally{await browser.close()}
}
if(require.main===module){
 const input=JSON.parse(fs.readFileSync(0,'utf8'));
 main(input).then(x=>process.stdout.write(JSON.stringify(x))).catch(e=>{process.stderr.write(e.message);process.exitCode=2});
}
module.exports={main,validUrl,fields,sameForm,signedAttachment,ashbyStorage,verificationRequest,confirmed};
