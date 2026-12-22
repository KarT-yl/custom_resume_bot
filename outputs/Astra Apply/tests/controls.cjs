'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('playwright');
const {validUrl,fields,sameForm}=require('../engine/browser.cjs');
const {signedAttachment,ashbyStorage,verificationRequest}=require('../engine/browser.cjs');
const {confirmed}=require('../engine/browser.cjs');
assert(confirmed.test('Your application was successfully submitted.'));
assert(!confirmed.test('Your application was not submitted.'));
assert(!confirmed.test('Your application was successfully uploaded.'));
const {describe}=require('../engine/workday.cjs');
const {workdayEntry,handoff,stage,readyFile,waitForAttachment}=require('../engine/steps.cjs');
const crypto=require('node:crypto'),fs=require('node:fs'),path=require('node:path'),os=require('node:os');
(async()=>{
 const attachment={active:true,buffer:Buffer.from('offline sample')};
 const transfer={
  url:()=> 'https://'+ashbyStorage+'/sample?X-Amz-Algorithm=AWS4-HMAC-SHA256&X-Amz-Signature='+'a'.repeat(64),
  redirectedFrom:()=>null,isNavigationRequest:()=>false,method:()=>'PUT',postDataBuffer:()=>attachment.buffer
 };
 assert(await signedAttachment(transfer,attachment));
 assert(!await signedAttachment(transfer,{...attachment,active:false}));
 assert(!await signedAttachment(transfer,{...attachment,buffer:Buffer.from('other document')}));
 assert(!await signedAttachment({...transfer,url:()=>transfer.url().replace(ashbyStorage,'example.org')},attachment));
 assert(!await signedAttachment({...transfer,url:()=>transfer.url().split('?')[0]},attachment));
 assert(!await signedAttachment({...transfer,redirectedFrom:()=>transfer},attachment));
 const service='https://www.recaptcha.net/recaptcha/enterprise/';
 const check={...transfer,url:()=>service+'check',method:()=>'POST',resourceType:()=>'xhr',
  frame:()=>({parentFrame:()=>({}),url:()=>service+'anchor'}),headers:()=>({})};
 assert(verificationRequest(check));
 assert(!verificationRequest({...check,headers:()=>({'content-type':'multipart/form-data'})}));
 assert(!verificationRequest({...check,frame:()=>({parentFrame:()=>null})}));
 assert(!verificationRequest({...check,url:()=>'https://example.org/recaptcha/enterprise/check'}));
 const host='demo.wd1.myworkdayjobs.com', ref='/job/TX/Analyst_123';
 const job={binding:['Workday',host+'/demo/External',ref],role:'Sample Analyst'};
 const url='https://'+host+'/en-US/External'+ref;
 const local=fs.mkdtempSync(path.join(os.tmpdir(),'Astra-control-'));
 try {
  const resume=path.join(local,'resume.pdf');
  fs.writeFileSync(resume,'%PDF-1.4\nOffline test only');
  const fileHashes={resume:crypto.createHash('sha256').update(fs.readFileSync(resume)).digest('hex')};
  const payload={resume,fileHashes,mode:'authorized'};
  assert.equal(readyFile(payload,'resume').name,'resume.pdf');
  fs.appendFileSync(resume,'changed');
  assert.throws(()=>readyFile(payload,'resume'),/changed/);
  assert.throws(()=>readyFile(payload,'portfolio'),/Unrecognized/);
  fs.unlinkSync(resume);
 }finally{fs.rmdirSync(local)}
 for(const part of ['', '/apply','/apply/applyManually','/apply/review','/apply/myInformation','/apply/applicationQuestions2']){
  assert(validUrl(url+part,job));assert(validUrl(url.replace('/en-US','')+part,job));
 }
 for(const bad of [url+'4',url+'/apply/other',url.replace('External','Other'),url.replace('demo.','different.'),
  url.replace('https:','http:'),url.replace('https://','https://other@'),url.replace('.com/','.com:999/'),
  url.replace('TX','NY'),url.replace('TX','a%2Fb'),url.replace('123','124')+'/apply']){
  assert.equal(validUrl(bad,job),false,bad);
 }
 console.log('OK · exact job binding, step URLs, attachment bytes and changed files');
 const browser=await chromium.launch({channel:'msedge',headless:true});
 try{
  const ctx=await browser.newContext({offline:true,serviceWorkers:'block',acceptDownloads:false});
  const page=await ctx.newPage();
  const requests=[];await ctx.route('**/*',r=>{requests.push(r.request().method());return r.abort()});
  const p={job,url,deadline:Date.now()+10000};
  await page.setContent('<h1>Sample Analyst</h1><a href="'+url+'5/apply">Apply</a><a aria-label="Apply for this job" href="'+url+'/apply">Apply</a>');
  assert.equal(await workdayEntry(page,p,validUrl),url+'/apply');
  await page.locator('a').last().evaluate(e=>e.remove());
  assert.equal(await workdayEntry(page,p,validUrl),'');
  await page.setContent('<input type=password value="test-only"><p>Sign in</p>');
  for(const action of ['stop','ok','close']){
   const answer=handoff(page,{...p,deadline:Date.now()+6000},'Test sign-in');
   let panel;
   for(let i=0;i<60&&!panel;i++){
    panel=browser.contexts().find(c=>c!==ctx)?.pages()[0];
    if(!panel)await page.waitForTimeout(50);
   }
   assert(panel);
   await panel.locator('#show').waitFor({timeout:3000});
   assert.equal(await panel.evaluate(()=>window.opener),null);
   assert(!/test-only/.test(await panel.content()));
   await panel.locator('#ok').evaluate(b=>b.click());
   await page.waitForTimeout(300);
   assert(!panel.isClosed(),'untrusted DOM click ignored');
   await panel.locator('#show').click();
   await page.waitForTimeout(300);
   if(action==='close')await panel.close();
   else await panel.locator('#'+action).click();
   assert.equal(await answer,action==='ok');
   assert.equal(browser.contexts().length,1);
  }
  assert.equal(await handoff(page,{...p,deadline:Date.now()-1},'Expired'),false);
  console.log('OK · separate control window, stop, resume, close, manual-only input and timeout');
  await page.setContent('<div aria-current=step>Step 2 of 6 My Experience</div>'+
   '<section data-automation-id="workExperienceSection">'+
   '<div data-fkit-id="workExperience-0--jobTitle" data-automation-id="formField-jobTitle"><label>Job Title *</label><input data-automation-id="jobTitle"></div>'+
   '<div data-fkit-id="workExperience-0--companyName" data-automation-id="formField-companyName"><label>Company *</label><input></div>'+
   '<div data-fkit-id="workExperience-0--startDate" data-automation-id="formField-startDate"><input data-automation-id="startDate-dateSectionMonth" role=spinbutton></div>'+
   '</section><div data-fkit-id="resumeAttachments--attachments" data-automation-id="formField-attachments"><input type=file></div>'+
   '<section data-automation-id="educationSection"><div data-fkit-id="education--school" data-automation-id="formField-school"><label>School</label><input type=search data-automation-id="monikerSearchBox"></div></section>');
  assert.equal(await stage(page),'My Experience');
  const form=await describe(page,await fields(page));
  assert.deepEqual(form.map(x=>x.column),['title','company','start.month',undefined,'school']);
  assert.equal(form[3].label,'Resume');assert.equal(form[4].combo,true);
  assert.equal(form[0].required,true);assert.equal(form[1].row,0);
  const copy=JSON.parse(JSON.stringify(form));copy[1].row=1;
  assert(!sameForm(copy,form));
  const prefix=crypto.randomUUID(),suffix=crypto.randomUUID();
  const radio={type:'radio',label:'Work authorization',required:true,option:'Yes',name:prefix+'_'+suffix};
  const refreshed={...radio,name:crypto.randomUUID()+'_'+suffix};
  assert(sameForm([radio],[refreshed],true));
  assert(!sameForm([radio],[refreshed]));
  for(const change of [{label:'Changed'},{required:false},{option:'No'},{name:prefix+'_'+crypto.randomUUID()}])
   assert(!sameForm([radio],[{...refreshed,...change}],true));
  assert(!sameForm([radio,radio],[refreshed,radio],true));
  await page.setContent('<p>sample.pdf failed to upload</p>');
  await assert.rejects(waitForAttachment(page,{accepted:true},'sample.pdf'),/attachment failure/);
  await page.setContent('<p>sample.pdf</p>');
  await assert.rejects(waitForAttachment(page,{},'sample.pdf',50),/No completed/);
  await waitForAttachment(page,{accepted:true},'sample.pdf');
  await page.setContent('<div data-field-path="track"><fieldset class="ashby-application-form-input-radio-group">'+
   '<label class="ashby-application-form-question-title _required_example_1">Track</label>'+
   '<label><input name="track" type="radio">Sales</label><label><input name="track" type="radio">Product</label></fieldset></div>');
  const track=await fields(page);
  assert.deepEqual(track.map(x=>[x.label,x.option,x.required]),[['Track','Sales',true],['Track','Product',true]]);
  assert.deepEqual(requests,[]);
  console.log('OK · page stage, Workday field groups, dates, typeahead, résumé and no external requests');
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
