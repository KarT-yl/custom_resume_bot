const {chromium}=require('playwright'),fs=require('fs');
(async()=>{
const b=await chromium.launch({channel:'msedge',headless:true});
try{
const p=await b.newPage({viewport:{width:1370,height:900},deviceScaleFactor:1.5});
if(process.argv[2]=='docs'){
for(const name of ['paper','note']){
 await p.setViewportSize({width:750,height:965});
 await p.setContent('<style>body{font:17px/1.5 Georgia;margin:72px;color:#181c25}h1,h2{text-align:center;margin:0}h2{font-size:21px}small{display:block;text-align:center;margin:14px 0 36px}h3{font:700 16px Arial;border-bottom:1px solid;margin-top:30px;padding-bottom:4px}p{margin:25px 0}li{margin-bottom:10px}</style><h1>Alex Morgan</h1><h2>Business Analyst</h2><small>Chicago, IL &nbsp; | &nbsp; alex@example.test &nbsp; | &nbsp; 202-555-0134</small>'+(name=='paper'?'<h3>EDUCATION</h3><b>Lakeside University</b><br>B.Sc. Information Systems<h3>TECHNICAL SKILLS</h3><b>Technologies</b> &nbsp; SQL, Power BI, Excel, data validation, process mapping, reporting, KPI dashboards and requirements documentation.<h3>WORK EXPERIENCE</h3><b>Pine Ridge Studio</b><br><i>Reporting Analyst</i><ul><li>Built Power BI dashboards for operations managers to review service volume and turnaround times.</li><li>Validated monthly reporting data using SQL and documented checks for the operations team.</li><li>Translated stakeholder requests into metric definitions, sample records and acceptance criteria.</li></ul><h3>PROJECTS</h3><b>Monthly reporting review</b><p>Reconciled dashboard totals against source records and documented exceptions with the reporting team.</p>':'<p>Dear Northstar hiring team,</p><p>I’m applying for the Business Analyst role because I enjoy working with the people who use a report to understand what happens when a number changes.</p><p>At Pine Ridge Studio, I built Power BI dashboards for operations managers and used SQL to check the underlying records. When two reports disagreed, I traced the difference to how each defined the reporting period.</p><p>At Northstar I would start by walking through a recent discrepancy with a report owner, then turn that example into a repeatable check for the next reporting cycle.</p><p>I would welcome a conversation about the questions your operations team would like to answer faster.</p><p>Best regards,<br>Alex Morgan</p>'));
 await p.screenshot({path:name+'.png'});
}return}
const root='http://127.0.0.1:'+process.argv[2];
await p.route('**/*',r=>new URL(r.request().url()).origin===root?r.continue():r.abort());
await p.goto(root);await p.waitForSelector('.hero');p.setDefaultTimeout(3500);
const go=async v=>p.evaluate(v=>go(v),v);
async function snap(name,fn){
 if(fn)await fn();
 await p.evaluate(()=>document.fonts.ready);await p.waitForTimeout(270);
 if(/@(?!example\.test\b)[a-z0-9.-]+\.[a-z]{2,}|linkedin\.com\/in\//i.test(await p.locator('body').innerText()))throw Error('private content '+name);
 await p.screenshot({path:name+'.jpg',quality:96});console.log(name)
}
await snap('overview');await go('settings');await snap('settings');
await snap('limits',()=>p.evaluate(()=>scrollTo(0,document.body.scrollHeight)));
await go('discover');await snap('scan',()=>p.evaluate(()=>scanDialog()));
await snap('batch',async()=>{await p.check('[value=deep]');await p.selectOption('[name=prepare]','30');await p.selectOption('[name=freshness]','1')});
await snap('sources',()=>p.evaluate(()=>sourcesDialog()));
await snap('add',()=>p.evaluate(()=>addDialog()));await snap('alert',()=>p.evaluate(()=>addDialog('alert')));
await go('discover');await snap('discover');await snap('filter',()=>p.fill('#rowSearch','Business Analyst'));
await snap('detail',()=>p.evaluate(()=>detail(1)));await go('saved');await snap('saved',async()=>{await p.locator('.jobCheck').nth(0).check();await p.locator('.jobCheck').nth(1).check()});
await p.evaluate(k=>openList(k),process.argv[3]);await snap('vault');
await snap('download',()=>p.evaluate(()=>scrollTo(0,300)));
await go('profile');await snap('profile');await snap('answers',()=>p.evaluate(()=>scrollTo(0,document.body.scrollHeight)));
await snap('form',()=>p.evaluate(()=>detail(1,'form')));await go('attention');await snap('attention');
await snap('hold',()=>p.evaluate(()=>detail(31)));await snap('policy',()=>p.evaluate(()=>detail(32)));
await snap('review',()=>p.evaluate(()=>reviewBatch([1,2,3])));
await go('overview');await snap('lock',()=>p.locator('[data-a=lock]').first().click());
for(const view of ['applications','inbox','companies','analytics']){await go(view);await snap(view)}
await snap('prep',()=>p.evaluate(()=>detail(1,'prep')))
}finally{await b.close()}
})().catch(x=>{console.error(x);process.exitCode=1})
