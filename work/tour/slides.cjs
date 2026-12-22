const {chromium}=require('playwright'),fs=require('fs'),path=require('path');
const scenes=require('./scenes.json');
const web=path.resolve('../../outputs/Astra Apply/web');
const data=(n,t)=>'data:'+t+';base64,'+fs.readFileSync(path.join(web,n)).toString('base64');
const font=data('display.woff2','font/woff2'),logo=data('logo.svg','image/svg+xml'),hero=data('hero.svg','image/svg+xml');
const focus=[
[207,55,1160,520],[230,270,1120,268],[230,141,680,637],[894,280,470,428],[398,170,574,332],[398,342,574,382],[400,175,570,494],[400,223,572,456],[400,246,572,403],[226,72,1140,452],[228,196,1130,335],[787,180,582,503],[228,157,1130,342],[223,67,1140,381],[30,34,690,397],[38,164,675,550],[235,257,392,541],[890,158,460,600],[234,379,677,373],[788,359,579,496],[224,75,1134,479],[786,174,583,261],[786,173,584,346],[392,145,587,559],[397,164,573,493],[227,124,1138,494],[229,135,1131,473],[231,116,748,484],[786,170,584,496],[225,85,1133,541],[180,30,1170,580]];
const notes=[
'One workspace from first search to follow-up.','Prepared documents and confirmed applications have separate counts.','Pair target job titles with locations and a company watchlist.','Choose a refresh interval and a limit for authorized applications.','Compare a standard search with a deeper sweep of employer boards.','Prepare a batch of new matches while submissions stay locked.','Check the last refresh and review any feed errors.','Paste employer URLs, or enter a full posting manually.','Choose a saved .eml file and review the links it contains.','Compare salary, work arrangement, source and posting date.','Search for a title and bookmark the roles worth revisiting.','Compare recorded skills with requirements that need a closer look.','Select several jobs for preparation or a combined review.','Each package includes a résumé and letter in Word and PDF.','Check the target title and how the strongest examples are ordered.','Look for a real example that connects to the employer’s needs.','Keep the complete archive private. Share one employer’s files at a time.','Keep eligibility and sponsorship answers blank until confirmed.','Reuse answers for matching questions. Override them for one role.','Inspect public fields first. Rehearse offline with synthetic data.','Separate unanswered questions from pages that need your help.','Suspicious text is withheld. Other roles can still move forward.','Check whether the rule applies to the application or the assessment.','Review blockers and identify the exact roles before authorizing a batch.','The offline test uses sample data in a disconnected browser.','Use receipts and notes to keep an accurate application history.','Match a reply to the right job before accepting a status change.','Research an employer using a local reference to the saved job.','Pair practice questions with specific examples from your résumé.','Compare results across role families and review your progress.','Find 30 new Chicago or US remote jobs. Prepare tailored documents and show blockers. Do not apply.'];
const esc=s=>s.replaceAll('&','&amp;').replaceAll('<','&lt;');
(async()=>{
const b=await chromium.launch({channel:'msedge',headless:true});
try{
const p=await b.newPage({viewport:{width:1600,height:900}});
let section='',ch=0;
for(let i=0;i<scenes.length;i++){
 const [chapter,step,key,title,sub]=scenes[i];
 if(chapter){section=chapter;ch++}
 const paper=key==='letter'||key==='resume';
 const pic=paper?((key==='letter'?'note':'paper')+'.png'):((key==='end'?'overview':key)+'.jpg');
 const image='data:image/'+(paper?'png':'jpeg')+';base64,'+fs.readFileSync(pic).toString('base64');
 const full=paper?[0,0,750,965]:['policy','prep','hold','detail','form'].includes(key)?[786,0,584,900]:['scan','batch','review','sources','add','alert','lock'].includes(key)?[370,95,630,705]:[0,0,1370,900];
 for(let second=0;second<2;second++){
 const rect=second?focus[i]:full;
 const [x,y,w,h]=rect;
 const scale=Math.min(990/w,second?675/h:716/h,second?2.04:1.48);
 const W=w*scale,H=h*scale,showcase=i===0&&!second||i===30&&second;
 const stars=Array.from({length:64},(_,k)=>'<i style="left:'+((k*157)%1600)+'px;top:'+((k*k*87)%900)+'px;opacity:'+(k%7)*.065+'"></i>').join('');
 await p.setContent('<style>@font-face{font-family:Display;src:url('+font+');font-weight:200 850}*{box-sizing:border-box}body{background:radial-gradient(ellipse at 80% 37%,#12393d,transparent 52%),radial-gradient(ellipse at 34% 105%,#19233c,transparent 55%),#080d17;color:white;font:600 26px Display;margin:0}i{position:absolute;width:3px;height:3px;background:white;border-radius:50%}header,footer{position:absolute;left:68px;right:68px;display:flex;align-items:center;gap:14px}header{top:39px;letter-spacing:-1px;font-size:29px}header img{width:39px}header span{margin-left:auto;color:#b0bccc;font:500 19px Display;letter-spacing:.2px}footer{bottom:36px;color:#acbbc9;font-size:18px;letter-spacing:1px}.dot{background:#6de7c3;height:9px;width:9px;border-radius:50%}.copy{position:absolute;left:68px;top:49%;transform:translateY(-50%);width:444px}.over{font-size:17px;letter-spacing:2.8px;color:#77efd0;text-transform:uppercase;font-weight:800}h1{margin:23px 0 26px;letter-spacing:-2.7px;font-size:61px;line-height:1.09;font-weight:800;text-wrap:balance}p{font-size:25px;line-height:1.47;color:#c4d0dc;font-weight:500;margin:0 0 40px}.tip{font-size:20px;color:#8aecd4;font-weight:700;border-left:3px solid #70e0bd;padding-left:16px;line-height:1.5}.frame{position:absolute;left:1044px;top:446px;transform:translate(-50%,-50%);overflow:hidden;outline:1px solid #3c525c;box-shadow:0 28px 60px #0006;border-radius:17px}.frame img{position:absolute}aside{position:absolute;top:50%;transform:translateY(-50%);left:93px;width:800px}aside h1{font-size:112px;letter-spacing:-6px}aside p{font-size:34px}footer b{margin-left:auto;font-weight:500}.line{height:3px;background:#293846;flex:1;margin:0 19px}.line div{height:3px;background:#6ce8c6}.art{position:absolute;top:185px;right:0;width:850px;height:520px;object-fit:cover;object-position:right}</style>'+stars+'<header><img src="'+logo+'">Astra Apply<span>PRODUCT WALKTHROUGH &nbsp; / &nbsp; DEMO DATA</span></header>'+
 (showcase?'<img class="art" src="'+hero+'"><aside><div class="over">'+(i?'TRY THIS IN CODEX':'A GUIDED TOUR')+'</div><h1>'+title+'</h1><p>'+(i?esc(notes[i]):sub)+'</p></aside>':
 '<div class="copy"><div class="over">0'+ch+' &nbsp; / &nbsp; '+esc(section)+'</div><h1>'+esc(title)+'</h1><p>'+esc(notes[i])+'</p><div class="tip">'+esc(sub)+'</div></div><div class="frame" style="width:'+W+'px;height:'+H+'px"><img style="left:'+(-x*scale)+'px;top:'+(-y*scale)+'px;width:'+((paper?750:1370)*scale)+'px" src="'+image+'"></div>')+
 '<footer><div class="dot"></div>'+esc(step)+'<div class="line"><div style="width:'+((i+1)/31*100)+'%"></div></div><b>'+String(i+1).padStart(2,'0')+' &nbsp; / &nbsp; 31</b></footer>');
 await p.evaluate(async()=>{await document.fonts.ready;await Promise.all([...document.images].map(i=>i.decode()))});
 await p.screenshot({path:'slide'+i+second+'.png'});
 }
}
}finally{await b.close()}
})().catch(x=>{console.error(x);process.exitCode=1})
