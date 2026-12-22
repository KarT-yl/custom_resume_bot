const {chromium}=require('playwright'),assert=require('assert');
(async()=>{const b=await chromium.launch({channel:'msedge'});try{
const p=await b.newPage({viewport:{width:1440,height:960}});p.on('pageerror',console.error);
await p.goto(require('url').pathToFileURL(require('path').resolve('../../outputs/Astra Apply Tour.html')).href);
await p.waitForFunction(()=>document.querySelector('video').readyState>0,null,{timeout:5000});
await p.screenshot({path:'web.png'});
assert.equal(await p.locator('.jump').count(),31);
await p.click('#chapters button:nth-child(6)');await p.waitForFunction(()=>document.querySelector('video').currentTime>286.4,null,{timeout:4000});await p.click('#cc');await p.click('#next');console.log(await p.textContent('#current'),await p.getAttribute('#cc','aria-pressed'));
await p.fill('input','interview');await p.locator('.jump').last().click();console.log(await p.textContent('#current'));
await p.setViewportSize({width:375,height:760});console.log(await p.evaluate(()=>document.documentElement.scrollWidth));
}finally{await b.close()}})()
