'use strict';
// Workday job URLs can gain a locale or an application step, never another board or requisition.
function workdayUrl(u,job) {
 const [,board,ref]=job.binding, [host,tenant,site]=board.split('/');
 if(!host||!tenant||!site||host!==u.hostname||!host.endsWith('.myworkdayjobs.com')||
    !ref.startsWith('/job/')||/[?#\\]|%2f|%5c|%2e/i.test(ref+u.pathname))return false;
 const path=u.pathname.replace(/^\/[a-z]{2}-[A-Z]{2}\//,'/').replace(/\/$/,'');
 const posting='/'+site+ref.replace(/\/$/,'');
 return path===posting || (path.startsWith(posting+'/') &&
    /^\/apply(?:\/(?:applyManually|myInformation|myExperience|applicationQuestions\d*|voluntaryDisclosures|selfIdentify|review))?$/i.test(path.slice(posting.length)));
}
const groupSelector={
 experience:'[data-automation-id="workExperienceSection"],[data-automation-id="workExperience"],[data-automation-id="workExperiencePanel"]',
 education:'[data-automation-id="educationSection"],[data-automation-id="education"],[data-automation-id="educationPanel"]'
};
const widgets='button[aria-haspopup="listbox"],button[aria-haspopup="true"][data-automation-id],button[role=combobox],[role=combobox]:not(input,button,select):not(:has(input))';
const anchors={
 experience:'input[data-automation-id="jobTitle"],input[id$="--jobTitle"],input[name$="--jobTitle"],[data-fkit-id$="--jobTitle"] input',
 education:'input[data-automation-id="school"],input[data-automation-id="schoolName"],input[id$="--school"],input[id$="--schoolName"],[data-automation-id="formField-school"] input,[data-fkit-id$="--schoolName"] input,[data-fkit-id$="--school"] input'
};
async function describe(page,initial) {
 return page.evaluate(({initial,widgets,anchors,groupSelector})=>{
  const visible=e=>!!e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden';
  const clean=s=>(s||'').replace(/\s+/g,' ').trim();
  const field=e=>e.closest('[data-automation-id^=formField-]');
  const caption=e=>clean((field(e)?.querySelector('legend,[data-automation-id=formLabel]')||field(e)?.querySelector('label'))?.innerText);
  const aid=e=>e.getAttribute('data-automation-id')||'';
  const list=Array.from(document.querySelectorAll('input,select,textarea'));
  const buttons=Array.from(document.querySelectorAll(widgets));
  for(const [index,el] of buttons.entries()){
   if(!visible(el)||el.disabled||el.getAttribute('aria-disabled')==='true'||!field(el)&&!el.matches('[aria-haspopup=listbox],[role=combobox]'))continue;
   const label=caption(el)||el.getAttribute('aria-label')||aid(el);
   initial.push({index,type:'menu',name:el.name||el.id||aid(el),id:el.id,label,required:/[*✱]/.test(label)||el.getAttribute('aria-required')==='true',options:[]});
  }
  const known={
   jobTitle:'title',companyName:'company',location:'location',roleDescription:'description',currentlyWorkHere:'current',
   school:'school',schoolName:'school',degree:'degree',fieldOfStudy:'major',firstYearAttended:'start.year',lastYearAttended:'end.year'
  };
  const sectionAnchors=Object.fromEntries(Object.entries(anchors).map(([k,v])=>[k,Array.from(document.querySelectorAll(v)).filter(visible)]));
  for(const x of initial){
   if(x.type==='manual'||x.type==='choice')continue;
   const el=(x.type==='menu'?buttons:list)[x.index];
   const wrapper=field(el), key=aid(wrapper||el).replace(/^formField-/,'');
   const fkit=wrapper?.getAttribute('data-fkit-id')||'';
   const parts=[aid(el),el.id,el.name,key,fkit].filter(Boolean).map(t=>t.split('--').pop());
   const label=caption(el);
   if(label && x.type!=='radio' && (!el.labels?.length||x.type==='menu'))x.label=label;
   if(!x.name)x.name=aid(el)||key;
   if(x.type==='file' && /resume|cover letter/i.test(label))x.label=label;
   if(x.type==='file' && /^resumeAttachments--attachments$/i.test(fkit))x.label='Resume';
   if(x.type==='file' && !/resume|cover letter|curriculum vitae/i.test(x.label) &&
      el.closest('[data-automation-id=resumeSection],[data-automation-id=resumeUpload]'))x.label='Resume';
   if(x.type==='radio'&&label&&wrapper?.querySelector('legend,[data-automation-id=formLabel]'))x.label=clean(wrapper.querySelector('legend,[data-automation-id=formLabel]').innerText);
   x.required=!!(x.required||/[*✱]/.test(label)||wrapper?.matches('[aria-required=true]')||wrapper?.querySelector('[data-automation-id=required]'));
   x.combo=!!(x.combo||aid(el)==='monikerSearchBox'||(el.matches('input')&&el.closest('[data-automation-id=selectinput],[data-automation-id=multiselectInputContainer]')));
   if(x.type==='radio'&&!el.name&&!el.id&&fkit)x.name=fkit;
   if(x.type==='text'&&el.getAttribute('role')==='spinbutton')x.combo=false;
   const section=['experience','education'].find(k=>el.closest(groupSelector[k])||
       (k==='experience'?/workExperience[-_0-9]/i:/education[-_0-9]/i).test(el.id+' '+el.name+' '+fkit));
   if(!section)continue;
   let column=parts.map(k=>known[k]).find(Boolean);
   const date=parts.join(' ').match(/(startDate|endDate|firstYearAttended|lastYearAttended)[ -]+(?:dateSection)?(Month|Year)/i);
   if(date)column=(/^(start|first)/i.test(date[1])?'start':'end')+'.'+date[2].toLowerCase();
   if(!column){
    if(x.type!=='file'){x.section=section;x.column='';x.row=0}
    continue;
   }
   if(x.type==='checkbox'&&column==='current'&&!/^(?:i )?currently work here[ *]*$/i.test(x.label))column='';
   const ids=sectionAnchors[section];
   let row=ids.filter(a=>a===el||a.contains(el)||!!(a.compareDocumentPosition(el)&Node.DOCUMENT_POSITION_FOLLOWING)).length-1;
   // A field before the first anchor or outside a known record must never use the general profile.
   Object.assign(x,{section,column,row});
  }
  return initial.sort((a,b)=>Number(!/^country(?: region)?[ *]*$/i.test(a.label))-Number(!/^country(?: region)?[ *]*$/i.test(b.label)));
 },{initial,widgets,anchors,groupSelector});
}
async function expand(page,profile,check) {
 for(const section of ['experience','education']){
  const rows=profile[section]||[];
  const anchor=page.locator(anchors[section]).filter({visible:true});
  const groups=page.locator(groupSelector[section]).filter({visible:true});
  const direct=section==='experience'?'addWorkExperience':'addEducation';
  const add=page.locator('[data-automation-id="'+direct+'"]').or(groups.getByRole('button',{name:/^add(?: another)?(?: work experience| education)?$/i})).filter({visible:true});
  const count=await anchor.count();
  if(!count&&!await add.count())continue;
  if(!rows.length||count>rows.length)throw Error('Check the existing '+section+' records against your saved history.');
  for(let i=count;i<rows.length;i++){
   await check();
   if(await add.count()!==1||!await add.isEnabled()||!await add.evaluate(b=>b.tagName==='BUTTON'&&(!b.form||b.type==='button')&&/^add(?: another)?(?: work experience| education)?$/i.test(b.innerText.trim())))throw Error('Check the '+section+' Add button.');
   await add.click();
   await anchor.nth(i).waitFor({state:'visible',timeout:3500}).catch(()=>{});
   if(await anchor.count()!==i+1)throw Error('Check the new '+section+' row.');
  }
 }
}
module.exports={workdayUrl,describe,expand,widgets};
