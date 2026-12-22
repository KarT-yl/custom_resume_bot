'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {spawnSync}=require('node:child_process');
const wd=require('./workday.cjs');
const finalName=/^(submit( (my |your )?application)?|send application)$/i;
const nextName=/^(?:save (?:and|&) continue|next(?: step)?|continue|review(?: my| your)? application|continue to review)$/i;
const reviewName=/^(?:review(?: (?:my |your )?application)?|application review|review and submit)$/i;
const explicitTerms=/\bby (?:clicking|selecting|pressing|submitting|sending|applying)(?:[^.!?\n]{0,150})\b(?:agree|certify|acknowledge|consent|attest|confirm|accept|authorize|affirm)\b/i;
const errorText=/could not submit|unable to submit|submission failed|not (?:been )?(?:submitted|received)|unsuccessful|failed to submit|unable to (?:save|process)|error submitting/i;
const inputSelector='input,select,textarea';
const clean=s=>String(s||'').replace(/\s+/g,' ').trim();
const key=x=>JSON.stringify([x.section,x.row,x.column,x.name,x.label,x.type,x.type==='radio'?null:x.id]);
function exposed(xs) {
 return xs.map(({label,required,type,options,name,option,combo,section,row,column})=>({
  label,required,type,options,name,option:type==='radio'?option:undefined,combo:!!combo,section,row,column
 }));
}
async function stage(page) {
 return page.evaluate(()=>{
  const visible=e=>!!e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden';
  for(const selector of ['[data-automation-id=progressBarActiveStep]','[aria-current=step]','[data-automation-id=applyFlowPageTitle]','main h2','form h2','h1']){
    const node=Array.from(document.querySelectorAll(selector)).find(e=>visible(e)&&e.innerText.trim());
    if(node)return node.innerText.replace(/^(?:current step[:\s]*)?(?:step\s*)?\d+(?:\s*(?:of|\/)\s*\d+)?[\s:.–-]*/i,'').replace(/\s+/g,' ').trim().slice(0,100);
  }
  return '';
 });
}
async function workdayEntry(page,p,validUrl) {
 const candidates=page.locator('a[href]').filter({visible:true,hasText:/^\s*apply(?: now)?\s*$/i});
 for(let i=0;i<await candidates.count();i++){
  const href=await candidates.nth(i).evaluate(a=>a.href);
  if(!href||!validUrl(href,p.job))continue;
  const u=new URL(href);
  if(/\/apply\/?$/i.test(u.pathname)&&!u.search&&!u.hash)return href;
 }
 return '';
}
// The control tab is in a separate, offline context. Only a human can operate it in live mode.
async function handoff(page,p,reason) {
 const browser=page.context().browser();
 const isolated=await browser.newContext({offline:true,serviceWorkers:'block',acceptDownloads:false});
 try{
  const tab=await isolated.newPage();
  await tab.setContent('<!doctype html><meta charset=utf-8><title>Crew Apply • Your turn</title><style>body{font:18px/1.55 system-ui;color:#ecf4ff;background:#081525;max-width:650px;margin:9vh auto;padding:30px}b{color:#76ecd0}button{padding:15px 20px;border:0;border-radius:12px;cursor:pointer;font:inherit;margin:12px 8px 0 0;background:#76ecd0}button+button{background:#26394b;color:white}</style><b>ASTRA APPLY &nbsp; / &nbsp; YOUR TURN</b><h1></h1><p></p><p>Open the employer tab and complete this step yourself. Stay on this job. Leave Submit untouched. Then return to this tab and choose Resume. Closing this window stops Crew Apply.</p><button id=show>Show employer tab</button><button id=ok>Resume Crew Apply</button><button id=stop>Stop</button><script>document.onclick=e=>{if(e.isTrusted)document.body.dataset.action=e.target.id||""}</script>');
  await tab.locator('h1').evaluate((n,v)=>n.innerText=v,reason);
  await tab.locator('p').first().evaluate((n,v)=>n.innerText=v,p.job.role+' · '+new URL(p.url).hostname);
  await tab.bringToFront();
  const end=Math.min(p.deadline,Date.now()+225000);
  while(Date.now()<end&&!page.isClosed()){
   if(tab.isClosed())return false;
   const action=await tab.evaluate(()=>{let a=document.body.dataset.action;delete document.body.dataset.action;return a});
   if(action==='show')await page.bringToFront();
   if(action==='stop')return false;
   if(action==='ok'){await page.bringToFront();return true}
   await tab.waitForTimeout(250);
  }
  return false;
 }catch{
  // A closed employer tab or control window is always a stop.
  return false;
 }finally{await isolated.close().catch(()=>{})}
}
function choose(options,value,a,norm,pick){
 const exact=pick(options,value);
 if(exact)return exact;
 const matches=options.filter(o=>{
  const n=norm(o);
  if(a.key==='dial'&&value==='+1')return /^united states( of america)? 1( united states)?$/.test(n)||/^1 united states( of america)?$/.test(n);
  if(a.key==='location')return n.startsWith(norm(value)+' ')&&/united states|usa/i.test(o);
  if(a.key.endsWith('.degree')&&norm(value)==='b sc')return /^(?:bachelor of science|bachelors degree|bachelor s degree)(?: bs| b sc)?$/.test(n);
  return false;
 });
 return matches.length===1?matches[0]:null;
}
function valueSame(actual,v,key,type) {
 if(type==='tel'||key==='phone')return actual.replace(/\D/g,'').replace(/^1(?=\d{10}$)/,'')===v.replace(/\D/g,'').replace(/^1(?=\d{10}$)/,'');
 if(key.endsWith('.month'))return Number(actual)===Number(v);
 return clean(actual)===clean(v);
}
function readyFile(p,k) {
 if(!['resume','letter'].includes(k))throw Error('Unrecognized attachment.');
 const file=p[k];
 if(!file||!fs.existsSync(file))throw Error('Required attachment unavailable.');
 const buffer=fs.readFileSync(file);
 const pdf=path.extname(file).toLowerCase()==='.pdf'&&buffer.subarray(0,5).equals(Buffer.from('%PDF-'));
 if((p.mode==='authorized'||p.fileHashes) && (!pdf||
     crypto.createHash('sha256').update(buffer).digest('hex')!==p.fileHashes?.[k]))throw Error('Attachment changed after preparation.');
 return {name:path.basename(file),buffer,mimeType:pdf?'application/pdf':'text/plain'};
}
async function run(env){
 const {p,page,simulated,demo,live,inspect,kind,result,stop,body,validUrl,fields,sameForm,mappings,contentCheck,hasGate,outsideDestination,captcha,already,confirmed,norm,pick,markClick}=env;
 const workday=kind==='Workday';
 const read=async()=>{const f=await fields(page);return workday?wd.describe(page,f):f};
 const wait=async()=>page.waitForTimeout(simulated?25:525);
 const button=name=>page.getByRole('button',{name}).filter({visible:true});
 const final=()=>button(finalName);
 const next=()=>button(nextName);
 const trace=result.steps=[];
 const attachments=new Set();
 let email=false,manualCount=0,entry='',advanced=0;
 const seen=new Set();
 const assertBound=()=>{
  if((!simulated||demo)&&!validUrl(page.url(),p.job))throw Error('This page is no longer bound to the selected job.');
  if(live&&Date.now()>=p.deadline)throw Error('Authorization expired.');
 };
 function verifyReservation(){
  if(!live)return;
  assertBound();
  if(!p.attempt||spawnSync(p.python,['-B',path.join(__dirname,'check_attempt.py')],{
    input:JSON.stringify(p.attempt),encoding:'utf8',timeout:9000,windowsHide:true
  }).status!==0)throw Error('Authorization, answers, documents or job status changed. Review this application.');
 }
 async function check(){
  assertBound();
  if(await hasGate(page))throw Error('Employer verification or sign-in required before data entry.');
  if(await outsideDestination(page))throw Error('Review an external form destination before entering details.');
 }
 async function scan(xs){
  const guard=await contentCheck(page,p,exposed(xs));
  result.safety=[...new Set([...(result.safety||[]),...guard.codes])];
  if(guard.blocked){result.fields=[];throw Error('Security review needed. '+guard.message)}
 }
 async function verifyPage(){
  await check();
  const text=await body();
  if(explicitTerms.test(text))throw Error('The employer requires a personal acknowledgement. Review this step directly.');
  if(captcha.test(text))throw Error('Identity check or login required.');
  if(already.test(text)||/continue (?:your |my )?application|resume (?:your |my )?application/i.test(text))throw Error('Prior or unfinished application. Verify the employer status first.');
  if(confirmed.test(text))throw Error('Existing confirmation text, verify manually.');
  if(/no longer (?:available|accepting)|job (?:has been )?closed|job has expired|job (?:was |is )?not found/i.test(text))throw Error('Position appears closed.');
  if(/(?:start|complete|begin) (?:the |your |an )?(?:assessment|online test)|timed assessment/i.test(text))throw Error('Complete the employer assessment directly.');
  const xs=await read();
  await scan(xs);
  return xs;
 }
 async function human(reason){
  if(p.skipInput){result.privateStep=true;return false}
  if(!live||manualCount++>=4)return false;
  result.privateStep=true;
  const ok=await handoff(page,p,reason);
  if(!ok)return false;
  await wait();assertBound();
  if(await hasGate(page))return false;
  verifyReservation();result.privateStep=false;
  return true;
 }
 async function enter(){
  const content=await body();
  if((!simulated||demo)&&(!norm(p.job.role)||!norm(content).includes(norm(p.job.role))))throw Error('The title on the application differs from the posting.');
  const xs=await verifyPage();
  if(workday&&(!simulated||demo))entry=await workdayEntry(page,p,validUrl);
  if(demo&&!entry)throw Error('Sample application link was not detected.');
  result.entry=entry;
  result.fields=entry?[]:exposed(xs);
  if(live&&((p.entry||'')!==entry||!sameForm(p.expectedFields,result.fields,kind==='Ashby')))throw Error('The public form changed. Inspect the current questions before entering details.');
  if(inspect) {
   result.status=(workday?entry:xs.length)?'inspected':'attention';
   result.detail=entry?'Verified the Workday job and its application link. Sign-in and later steps are checked during an authorized run.':
    workday?'Unable to verify a job-specific Workday Apply link. Check the employer page.':xs.length?'Read public controls':'No public form found. Sign-in or a second step may be required.';
   return false;
  }
  verifyReservation();
  if(entry){
   assertBound();
   result.draft=true;
   const response=await page.goto(entry,{waitUntil:'domcontentloaded',timeout:25000});
   if(!response?.ok())throw Error('The employer did not open the application.');
   const startStep=page.locator('[data-automation-id="progressBarActiveStep"]:visible,[aria-current="step"]:visible,input[type=password]:visible,input[autocomplete="one-time-code"]:visible')
    .or(page.getByRole('button',{name:/^apply manually$/i})).or(page.getByRole('link',{name:/^apply manually$/i}));
   await startStep.first().waitFor({state:'visible',timeout:12000}).catch(()=>{});
   await wait();
   for(let n=0;n<3;n++){
    const content=await body();
    if(await hasGate(page)||captcha.test(content)||/\/(?:login|signin)(?:\/|$)/i.test(new URL(page.url()).pathname)){
     if(!await human('Sign in or verify your identity'))throw Error('Employer sign-in or verification required.');
     continue;
    }
    await verifyPage();
    const manual=page.getByRole('button',{name:/^apply manually$/i}).or(page.getByRole('link',{name:/^apply manually$/i}));
    if(!await manual.count()&&await workdayEntry(page,p,validUrl)===entry)
     throw Error('Workday returned to the posting. Check the application status before continuing.');
    if(await manual.count()!==1)break;
    if(!await manual.evaluate(el=>el.tagName==='A'||!el.form||el.type==='button'))throw Error('Check the application start control.');
    if(await manual.evaluate(el=>el.tagName==='A')&&!validUrl(await manual.evaluate(el=>el.href),p.job))throw Error('Check the employer application link.');
    await manual.click();await wait();
    await page.locator('[data-automation-id=progressBarActiveStep],input[type=password],input[required]').first().waitFor({state:'visible',timeout:5000}).catch(()=>{});
   }
  }
  return true;
 }

 const locator=x=>page.locator(x.type==='menu'?wd.widgets:inputSelector).nth(x.index);
 async function identity(x){
  const el=locator(x);
  if(!await el.count()||!await el.evaluate((e,f)=>{
   const name=e.name||e.id||(e.type==='radio'&&e.closest('[data-fkit-id]')?.getAttribute('data-fkit-id'))||e.closest('.ashby-application-form-field-entry')?.getAttribute('data-field-path')||e.getAttribute('data-automation-id')||e.closest('[data-automation-id^=formField-]')?.getAttribute('data-automation-id')?.replace(/^formField-/,'')||'';
   return name===f.name&&e.id===f.id;
  },x))throw Error('The form changed. Check the current fields.');
  return el;
 }
 async function fillOne(x,a,xs){
  const v=a.value,choosing=options=>choose(options,v,a,norm,pick);
  if(x.type==='choice'){
   const value=choosing(x.options);
   if(!value)return false;
   const group=page.locator('.ashby-application-form-field-entry').nth(x.index);
   if(await group.getAttribute('data-field-path')!==x.name)throw Error('The choice field changed.');
   const opts=group.locator('.ashby-application-form-input-yesno button[data-option]');
   const opt=opts.nth(x.options.indexOf(value));
   if(await opts.count()!==2||!await opt.evaluate((b,v)=>(!b.form||b.type==='button')&&b.dataset.option===v.toLowerCase()&&b.innerText.trim()===v&&b.hasAttribute('aria-pressed'),value))throw Error('Check the employer choice.');
   if(await opt.getAttribute('aria-pressed')!=='true')await opt.click();
   return await opt.getAttribute('aria-pressed')==='true';
  }
  if(x.type==='manual')return false;
  const el=await identity(x);
  if(x.type==='checkbox'){
   if(!/^experience\.\d+\.current$/.test(a.key)||!['Yes','No'].includes(v))return false;
   if(v==='No'&&await el.isChecked())throw Error('Review the existing current employer.');
   await el.setChecked(v==='Yes');
   return await el.isChecked()===(v==='Yes');
  }
  if(x.type==='radio'){
   if(!x.name)return false;
   const group=xs.filter(y=>y.type==='radio'&&y.name===x.name);
   if(group.some(y=>y.label!==x.label))throw Error('Multiple questions share a radio group.');
   const eligible=group.filter(y=>norm(y.option)===norm(v));
   if(eligible.length!==1)return false;
   const target=await identity(eligible[0]);
   await target.check();return target.isChecked();
  }
  if(x.type==='select'){
   const label=choosing(x.options);
   if(!label||x.options.filter(o=>o===label).length!==1)return false;
   if(await el.evaluate(e=>e.multiple))return false;
   await el.selectOption({label});
   return await el.evaluate((e,l)=>e.selectedOptions.length===1&&e.selectedOptions[0].text.trim()===l,label);
  }
  if(x.type==='file'){
   const file=readyFile(p,a.key);
   const accepts=(await el.getAttribute('accept')||'').toLowerCase().split(',').map(v=>v.trim()).filter(Boolean);
   if(accepts.length&&!accepts.some(v=>[file.mimeType,path.extname(file.name).toLowerCase(),'*/*',file.mimeType.split('/')[0]+'/*'].includes(v)))throw Error('This employer requires a different attachment format. Review the document.');
   if(attachments.has(a.key))throw Error('Review the duplicate attachment field.');
   if(await el.evaluate(e=>!!e.files?.length))throw Error('Check the existing attachment.');
   if(live&&kind==='Ashby'){
    env.upload.active=true;
    env.upload.buffer=file.buffer;
    env.upload.accepted=false;
    try{
     await el.setInputFiles(file);
     await waitForAttachment(page,env.upload,file.name);
    }finally{env.upload.active=false;delete env.upload.buffer}
   }else await el.setInputFiles(file);
   const kept=await el.evaluate((e,n)=>e.files?.length===1&&e.files[0].name===n.name&&e.files[0].type===n.type&&e.files[0].size===n.size,{name:file.name,type:file.mimeType,size:file.buffer.length}).catch(()=>false);
   if(!kept&&!await page.getByText(file.name,{exact:true}).count())throw Error('Could not confirm the attachment.');
   attachments.add(a.key);return true;
  }
  if(x.combo||x.type==='menu'){
   if(!x.required&&['school','degree'].includes(a.key)&&!workday)return false;
   if(x.type==='menu'&&await el.evaluate(b=>b.form&&b.type==='submit'))throw Error('Unexpected menu action.');
   if(x.type==='menu'&&choosing([clean(await el.innerText())]))return true;
   await el.click();
   if(x.type!=='menu'&&await el.isEditable())await el.fill(v);
   const opts=page.locator('[role=option]:visible,[role=listbox] li:visible:not(:has([role=option])):not([role=option])');
   await opts.first().waitFor({state:'visible',timeout:simulated?500:3000}).catch(()=>{});
   const labels=(await opts.allInnerTexts()).map(clean);
   const label=choosing(labels);
   if(!label||labels.filter(o=>o===label).length!==1){await page.keyboard.press('Escape');throw Error('Check the options for '+x.label)}
   const opt=opts.nth(labels.indexOf(label));
   if(clean(await opt.innerText())!==label||await opt.evaluate(b=>b.closest('a[href],button[type=submit]')!==null))throw Error('The selected option changed.');
   await opt.click();
   await page.waitForTimeout(simulated?10:175);
   const selected=await el.evaluate(e=>[e.value,e.innerText,e.getAttribute('aria-valuetext'),
      ...Array.from(e.closest('[data-automation-id^=formField-],.select__control,[class*="-control"]')?.querySelectorAll('[data-automation-id=selectedItem],[class*="singleValue"],[class*=single-value]')||[]).map(n=>n.innerText)].filter(Boolean)).catch(()=>[]);
   if(!selected.some(s=>[norm(label),norm(v)].includes(norm(s))))throw Error('Could not verify the selection for '+x.label);
   return true;
  }
  if(!['text','email','tel','url','textarea','number','date','month'].includes(x.type))return false;
  const before=await el.inputValue();
  if(before&&!valueSame(before,v,a.key,x.type))throw Error('Review the prefilled value for '+x.label);
  if(!before){
   if(x.section&&/\.(?:month|year)$/.test(a.key)&&await el.getAttribute('role')==='spinbutton'){
    await el.click();await el.press('ControlOrMeta+a');await el.pressSequentially(v);
   }else await el.fill(v);
   await el.blur();
  }
  const actual=await el.inputValue();
  if(!valueSame(actual,v,a.key,x.type))throw Error('Check the value of '+x.label);
  return true;
 }
 async function fillStage(title,xs){
  const done=new Map(),ignored=new Set();
  for(let n=0;n<14;n++){
   if(xs.length>220)throw Error('Too many controls. Review this application.');
   const answers=mappings(p,xs),missing=[];
   const targets=new Set();
   const known=new Set();
   let changed=false;
   for(const [i,x] of xs.entries()){
    const id=key(x),a=answers[i];
    if(known.has(id)&&x.type!=='radio')throw Error('Ambiguous repeated field. Check '+x.label);
    known.add(id);
    if(x.section&&x.row<0)throw Error('Check the history entry order.');
    if(done.has(id)||ignored.has(id))continue;
    if(!a.value||x.type==='manual'||(x.type==='checkbox'&&!a.key.endsWith('.current'))){
     if(x.required)missing.push(x);
     continue;
    }
    if(x.type==='radio'&&targets.has(id))continue;
    targets.add(id);
    if(!simulated)await check();
    if(!simulated||x.type==='radio'||x.type==='checkbox'||x.combo||['select','menu','choice','file'].includes(x.type)){
     const current=await read();
     if(!sameForm(exposed(current),exposed(xs))){changed=true;break}
    }
    const filled=await fillOne(x,a,xs);
    if(!filled){
     if(x.required)missing.push(x);else ignored.add(id);
     continue;
    }
    done.set(id,a);
    if(a.key==='email'&&vEmail(a.value))email=true;
    result.answers.push({step:title,label:x.label,key:a.key,value:x.type==='file'?path.basename(p[a.key]):a.value});
    if(['select','menu','checkbox','choice','radio','file'].includes(x.type)||x.combo){
     await page.waitForTimeout(simulated?10:220);
     const current=await read();
     if(!sameForm(exposed(current),exposed(xs))){changed=true;break}
    }
   }
   await wait();
   const after=await verifyPage();
   if(changed||!sameForm(exposed(xs),exposed(after))){
    for(const x of xs)if(done.has(key(x))&&x.required&&x.type!=='file'&&!after.some(y=>key(y)===key(x)))throw Error('A required answer disappeared during filling.');
    xs=after;continue;
   }
   if(missing.length){
    const labels=[...new Set(missing.map(x=>x.label||'Unknown required control'))];
    if(!live||missing.some(x=>x.type==='file'||x.type==='manual'||x.section))throw Error('Needs an answer: '+labels.join(' · ').slice(0,480));
    if(!await human('Complete the unanswered fields on this page'))throw Error('Required fields need your input.');
    const current=await verifyPage();
    if(await stage(page)!==title||!sameForm(exposed(current),exposed(xs)))throw Error('Page changed during manual review. Check this draft.');
    for(const x of missing){
     if(!await answered(x))throw Error('A required field is still blank.');
     ignored.add(key(x));
    }
    xs=current;continue;
   }
   for(const x of after){
    const a=done.get(key(x));
    if(x.required&&!a&&!ignored.has(key(x)))throw Error('Unresolved required field.');
    if(!a)continue;
    if(x.type==='radio'){
     const matching=after.find(y=>key(y)===key(x)&&norm(y.option)===norm(a.value));
     if(!matching||!await locator(matching).isChecked())throw Error('A radio selection changed.');
    }else if(x.type==='checkbox'){
     if(await locator(x).isChecked()!==(a.value==='Yes'))throw Error('A checkbox changed.');
    }else if(x.type==='select'||x.type==='menu'){
     const label=x.type==='menu'?await locator(x).innerText():await locator(x).evaluate(e=>e.selectedOptions[0]?.text);
     if(!choose([label],a.value,a,norm,pick))throw Error('An employer selection changed.');
    }else if(x.type==='file'){
     if(!await locator(x).evaluate((e,n)=>e.files?.[0]?.name===n,path.basename(p[a.key]))&&!await page.getByText(path.basename(p[a.key]),{exact:true}).count())throw Error('The attachment was removed.');
    }else if(!x.combo&&x.type!=='choice'&&!valueSame(await locator(x).inputValue(),a.value,a.key,x.type))throw Error('A filled answer changed.');
   }
   if(await page.locator('input:invalid,select:invalid,textarea:invalid,[aria-invalid=true]:visible,[data-automation-id=errorMessage]:visible').count())throw Error('An employer field failed validation.');
   return after;
  }
  throw Error('The form kept changing. Review the conditional questions.');
 }
 const vEmail=value=>Boolean(value&&p.profile.email&&value.trim().toLowerCase()===p.profile.email.trim().toLowerCase());
 async function answered(x){
  const el=await identity(x);
  return el.evaluate(e=>{
   if(e.type==='checkbox')return e.checked;
   if(e.type==='radio')return Array.from(document.querySelectorAll('input[type=radio]')).some(v=>v.name===e.name&&v.checked);
   if(e.tagName==='BUTTON')return !!e.innerText&&!/^select|^choose/i.test(e.innerText.trim());
   return !!e.value?.trim()&&e.validity?.valid;
  });
 }

 async function advance(title,xs){
  const go=next();
  if(await go.count()!==1||!await go.isEnabled()||await final().count())throw Error('No unambiguous next step.');
  if(!title||reviewName.test(title)||(!xs.length&&!/disclosure|self.identification/i.test(title)))throw Error('Check this step before continuing.');
  if(await go.evaluate(b=>b.matches('[formaction],a[href]')||b.form?.target==='_blank'||/submitApplication/i.test(b.getAttribute('data-automation-id')||'')))throw Error('Check the next step destination.');
  verifyReservation();
  const before=await verifyPage();
  if(!sameForm(exposed(xs),exposed(before))||title!==await stage(page))throw Error('Page changed before advancing.');
  assertBound();
  await go.click();
  advanced++;result.draft=true;
  for(let i=0;i<(simulated?7:30);i++){
   await page.waitForTimeout(simulated?30:310);
   if(await hasGate(page))return;
   const nextTitle=await stage(page);
   if(nextTitle&&nextTitle!==title){await wait();return}
   if(await page.locator('[aria-invalid=true]:visible,[data-automation-id=errorMessage]:visible').count())break;
  }
  throw Error('No verified transition to a new step. Check the employer draft.');
 }
 async function finish(xs,title){
  if(!attachments.has('resume'))throw Error('Resume upload missing.');
  const text=await body();
  if(advanced||workday&&!p.controls){
   if(!advanced||!reviewName.test(title))throw Error('No distinct review step. Inspect the application.');
   if(!p.profile.email||!(text.match(/[\w.!#$%&'*+\/=?^_`{|}~-]+@[\w.-]+\.[a-z]{2,}/ig)||[]).some(vEmail))throw Error('Confirm the account email on the review page.');
   for(const file of attachments)if(!text.includes(path.basename(p[file])))throw Error('Check the attachment on the review page.');
   if(!norm(p.job.role)||!norm(text).includes(norm(p.job.role)))throw Error('Review page has a different role.');
   result.reviewed=true;
  }else if(!email)throw Error('A recognizable application email field is required.');
  if(await final().count()!==1||!await final().isEnabled()||await next().count())throw Error('No single enabled final submission control. Review the next step.');
  verifyReservation();
  const current=await verifyPage();
  if(!sameForm(exposed(current),exposed(xs))||title!==await stage(page))throw Error('The form changed at final review.');
  if(await final().evaluate(b=>b.matches('a[href]')||b.form?.target==='_blank'||b.form&&new URL(b.formAction||b.form.action,location.href).origin!==location.origin&&location.href!=='about:blank'))throw Error('Unexpected submission destination.');
  if(uploadFailure.test(await body()))throw Error('The employer reported an attachment failure. Submission stopped.');
  for(const k of attachments)readyFile(p,k);
  if(live){
   assertBound();
   if(!p.marker||!p.shot||p.mode!=='authorized')throw Error('No authorized proof location.');
   fs.writeFileSync(p.marker,JSON.stringify({time:Date.now(),steps:trace}),{flag:'wx'});
  }else if(!simulated||(demo?page.url()!==p.url+'/apply/applyManually':page.url()!=='about:blank'))throw Error('No permission to submit.');
  markClick();
  await final().click({timeout:7000});
  try{
   await page.waitForFunction(rx=>new RegExp(rx,'i').test(document.body.innerText),
    confirmed.source+'|problem verifying this submission|failed to upload|verification failed',{timeout:simulated?650:20000});
   await wait();
   const receipt=await body();
   if(/problem verifying this submission|verification failed/i.test(receipt))
    return stop('Employer verification failed. Review the employer response before retrying.');
   if(uploadFailure.test(receipt))return stop('Employer reported an attachment error after submission. Check the receipt.');
   if(already.test(receipt)||errorText.test(receipt)||!confirmed.test(receipt)||await hasGate(page)||await final().count())return stop('Employer response unclear. Do not retry.');
   if(live&&new URL(page.url()).origin!==new URL(p.url).origin)return stop('Unverified confirmation host.');
   await scan([]);
   if(p.shot)await page.screenshot({path:p.shot,timeout:6000});
   result.status=simulated?'simulated':'confirmed';
   result.detail=simulated?'Offline simulation passed. No application sent.':receipt.match(confirmed)[0];
   if(simulated)result.receipt=await page.evaluate(()=>window.receipt);
   return result;
  }catch{return stop('No clear confirmation after the click. Check before retrying.')}
 }
 if(!await enter())return result;
 for(let turn=0;turn<14;turn++){
  if(await hasGate(page)||captcha.test(await body())){
   if(!await human('Complete the employer verification'))throw Error('Employer verification required.');
  }
  let xs=await verifyPage();
  const title=await stage(page);
  if(seen.has(norm(title)))throw Error('The employer returned to a previous step. Check the draft.');
  seen.add(norm(title));
  const item={title:title||'Application',fields:xs.length,filled:0};
  trace.push(item);
  if(workday&&!p.controls&&/experience|education|employment history/i.test(title)){
   await wd.expand(page,p.profile,verifyPage);
   xs=await verifyPage();item.fields=xs.length;
  }
  if(workday&&entry&&!advanced&&!/my information|personal information|contact information/i.test(title))throw Error('Check the first Workday step and any existing employer draft.');
  if(!advanced&&!xs.length)throw Error('No visible application form.');
  if(!advanced&&!await next().count()){
   const maps=mappings(p,xs);
   if(!maps.some(a=>a.key==='email'&&a.value)||!maps.some(a=>a.key==='resume'))throw Error('A recognizable application email field and resume upload are required.');
  }
  if(!advanced&&await next().count()&&!mappings(p,xs).some(x=>['first','last','name','email'].includes(x.key)&&x.value))throw Error('No recognizable candidate information on the first step.');
  const before=result.answers.length;
  if(!email&&p.profile.email){
   const addresses=await page.locator('input[type=email][readonly],input[type=email][disabled],[data-automation-id=email]').evaluateAll(es=>es.map(e=>e.value||e.innerText).filter(Boolean));
   if(addresses.some(a=>a.includes('@')&&!vEmail(a)))throw Error('Employer account email differs from your profile.');
   email=addresses.some(vEmail);
  }
  if(advanced&&reviewName.test(title)&&await next().count())throw Error('Unexpected review navigation.');
  if(!xs.length&&advanced&&!reviewName.test(title)&&!/disclosure|self.identification/i.test(title))throw Error('Unsupported application step.');
  if(await page.locator('[aria-required=true]:visible').evaluateAll(es=>es.some(e=>!e.matches('input,textarea,select,button,[role=combobox]')&&!e.querySelector('input,select,textarea,button,[role=combobox]'))))throw Error('A required control needs manual review.');
  const after=await fillStage(title,xs);
  item.filled=result.answers.length-before;
  if(await next().count()){await advance(title,after);continue}
  return finish(after,title);
 }
 throw Error('Application exceeded the step limit. Review the draft.');
}
const uploadFailure=/failed to upload|upload (?:has )?failed|could not upload|unable to upload|file too large|file exceeds the maximum/i;
async function waitForAttachment(page,upload,name,timeout=15000){
 const deadline=Date.now()+timeout;
 while(Date.now()<deadline){
  if(upload.error)throw Error(upload.error);
  const text=await page.locator('body').innerText();
  if(uploadFailure.test(text))throw Error('The employer reported an attachment failure. Submission stopped.');
  if(upload.accepted&&text.includes(name)&&!/\buploading\b/i.test(text))return;
  await page.waitForTimeout(150);
 }
 throw Error('No completed attachment transfer. Submission stopped.');
}
module.exports={run,stage,workdayEntry,handoff,readyFile,choose,waitForAttachment};
