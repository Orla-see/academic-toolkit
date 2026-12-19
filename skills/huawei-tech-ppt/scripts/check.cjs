// Optional offline layout check. Run with Node.js and Playwright, using local Chrome.
const {chromium}=require("playwright"), {pathToFileURL}=require('node:url'),path=require('node:path'),fs=require('node:fs');
(async()=>{
 const [file,dir]=process.argv.slice(2);
 if(!file||!dir) throw Error('node check.cjs deck.html screenshot-directory');
 fs.mkdirSync(dir,{recursive:true});
 const browser=await chromium.launch({channel:process.env.PPT_BROWSER || 'chrome',chromiumSandbox:true,headless:true});
 try{
 const page=await browser.newPage({viewport:{width:1600,height:970}});
 await page.route(/^https?:/,r=>r.abort());
 page.on('pageerror',e=>{console.error(e.message);process.exitCode=1});
 await page.goto(pathToFileURL(path.resolve(file)).href);
 await page.evaluate(()=>document.fonts.ready);
 const issues=await page.evaluate(()=>auditSlides());
 if(issues.length){console.log(issues);process.exitCode=1}
 const n=await page.locator('article').count();
 for(let i=0;i<n;i++){
  await page.evaluate(k=>show(k),i);
  await page.locator('.active').screenshot({path:path.join(dir,(i+1)+'.png')});
 }
  const pic=page.locator('article.active figure img').first();
 if(await pic.count()){
  await pic.click({timeout:3000}); await page.waitForSelector('dialog[open]',{timeout:2000});
  await page.keyboard.press('Escape');
 }
 await page.evaluate(()=>show(0));
 if(n>1){await page.evaluate(()=>history.replaceState(null,'',location.pathname+'#1'));await page.keyboard.press('ArrowRight');await page.waitForSelector('#s2.active',{timeout:2500})}
 await page.setViewportSize({width:1180,height:725});
 const compact=await page.evaluate(()=>auditSlides());
 if(compact.length){console.log(compact);process.exitCode=1}
 await page.emulateMedia({media:'print'});
 const paper=await page.pdf({preferCSSPageSize:true,printBackground:true});
 const count=(paper.toString('latin1').match(/\/Type\s*\/Page\b/g)||[]).length;
 console.log({screenshots:n,printedPages:count,issues:issues.length});
 if(count!==n)process.exitCode=1;
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
