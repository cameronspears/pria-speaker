// Offline only. All browser requests are intercepted, including the Spotify link.
const fs=require('node:fs'),os=require('node:os'),path=require('node:path')
const assert=require('node:assert/strict')
const {execFileSync}=require('node:child_process')
const {createHash,createHmac,timingSafeEqual}=require('node:crypto')
const {chromium,webkit,devices}=require('playwright')
const dir=path.resolve(process.argv[2])
const read=name=>fs.readFileSync(path.join(dir,name))
const headers=JSON.parse(process.env.PRIA_TEST_HEADERS)
const phone=read('phone.html'),local=read('pria.html')
const parent=phone.toString().match(/location.origin!=='(https:\/\/[a-z0-9-]+\.vercel\.app)'/)[1]
const key=read('card.bin')
const secret=key.subarray(256)
const apple=process.argv.includes('--webkit')
const name=apple?'webkit':'chrome'
const reader=path.join(dir,'test-qr')
execFileSync('clang',['-fobjc-arc','-framework','AppKit','-framework','CoreImage',
  '-framework','CoreGraphics','-framework','PDFKit',path.join(__dirname,'qr.m'),'-o',reader])
const address='192.168.10.14'
const stamp=(mode,id)=>createHmac('sha256',secret).update('Pria 2 '+mode+' '+id).digest()
const check=(s,mode)=>{
  const p=/^([A-Z_]+) ([a-f0-9]{48}) ([a-f0-9]{64})\n$/.exec(s)
  assert(p&&p[1]===mode&&timingSafeEqual(stamp(mode,p[2]),Buffer.from(p[3],'hex')),'Unexpected or unauthenticated reply')
  return p[2]
}
async function test(b,{purpose='check',width=375,height=812,theme='light',fault='',device}){
  const mobile=width<600
  const testCard=purpose==='check'
  const origin=purpose==='wifi'||testCard?'http://10.10.10.254':'http://'+address
  const privacy=fs.mkdtempSync(path.join(os.tmpdir(),'pria-once-'))
  const named=purpose==='wifi'||testCard
  const suffix=createHash('sha256').update(key.subarray(0,256)).digest('hex').slice(0,4).toUpperCase()
  const setup=purpose==='wifi'?read('setup.key').toString():''
  const ssid=purpose==='wifi'?'Pria-'+suffix:'SoundSystem_AAAA'
  const target=purpose==='wifi'?suffix+'.'+setup:testCard?'AAAA':new URL(origin).hostname
  const card=parent+'/#'+(purpose==='wifi'?'v3.':'v2.')+key.subarray(0,256).toString('base64url')+'.'+secret.toString('base64url')+'.'+purpose+'.'+target
  const context=await b.newContext({viewport:{width,height},deviceScaleFactor:1,isMobile:mobile,
    hasTouch:mobile,...devices[device],colorScheme:theme,reducedMotion:'reduce',serviceWorkers:'block'})
  let attempts=0,scans=0,challenges=0,tickets=0,verified=0,blocked=0,errors=0,unsafe=0,queries=0,nonce,receipt,first
  const fakeName='Phone’s AP',fakePass='demo!@# 23'
  const initialFailure=['rescan','failed-scan','large-scan'].includes(fault)
  const tryAgain=['no-match','no-radio','rejected'].includes(fault)
  const expectedChallenges=purpose!=='wifi'?1:tryAgain&&fault!=='rejected'?4:
    initialFailure||['other-speaker','changed','rejected'].includes(fault)?3:2
  const differentPass='test incorrect'
  const unavailable='SoundSystem_AAAA'
  const label=[name,purpose,theme,device||width,fault].filter(Boolean).join('-')
  const native=body=>execFileSync(path.join(dir,'receiver-mac'),[],{input:body,cwd:privacy,timeout:9500,env:{}})
    .toString().split('\r\n\r\n').pop()
  try{
    await context.addInitScript(denied=>{
      window.copied=[]
      Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async data=>{
        if(denied)throw new Error('blocked')
        window.copied.push(data)
      }}})
    },fault==='clipboard')
    const api=origin+'/cgi-bin/pria-proof.cgi'
    function observe(tab){
      tab.on('pageerror',()=>errors++)
      tab.on('console',m=>{if(m.text().includes(fakePass)||m.text().includes(fakeName)||setup&&m.text().includes(setup))unsafe++})
    }
    context.on('page',observe)
    await context.route('**/*',async r=>{
      const req=r.request(),url=req.url().split('#')[0],payload=req.postData()||''
      const wire=url+payload+JSON.stringify(req.headers())
      if([fakePass,differentPass,fakeName,setup,key.toString('base64url'),secret.toString('base64url')].some(v=>v&&wire.includes(v)))unsafe++
      if(url==='https://open.spotify.com/'&&req.method()==='GET'&&verified){
        if(req.headers().referer)unsafe++
        return r.fulfill({contentType:'text/html',body:'<p>Spotify test</p>'})
      }
      if((url===parent+'/'||fault==='retired'&&url===parent+'/?x=1')&&req.method()==='GET'){
        return r.fulfill({contentType:'text/html;charset=UTF-8',headers,body:phone})
      }
      if(url===origin+(purpose==='wifi'?'/pria3.html/':'/pria.html/')&&req.method()==='GET'){
        // Some browsers reload their own error page. Keep the wrong network
        // in place until the owner actually taps Try again.
        if(fault==='missing'&&attempts===1||fault==='edit'&&attempts===2)return r.abort('internetdisconnected')
        if(attempts===1&&fault==='legacy'){
          const page=local.toString().replace("['#setup','#setup-3'].includes(location.hash)", "location.hash==='#setup'")
          assert(page!==local.toString())
          return r.fulfill({contentType:'text/html',body:page})
        }
        if(attempts===1&&fault==='factory'){
          return r.fulfill({status:404,contentType:'text/html',body:'<h1>Page missing</h1>'})
        }
        return r.fulfill({contentType:'text/html;charset=UTF-8',body:local})
      }
      if(purpose==='wifi'&&url===origin+'/httpapi.asp?command=wlanGetApListEx'&&req.method()==='GET'){
        scans++
        assert(challenges>0&&(tickets===0||tryAgain&&tickets===1)&&scans<=2,'Scan before validation or after submission')
        const row=(label,auth='WPA2PSK')=>({ssid:Buffer.from(label).toString('hex'),auth,encry:'AES',channel:'6',extch:'1'})
        const aplist=[row(fakeName),row('Open guest','OPEN'),row(fakeName),row('Bad\u202e'),row(ssid),
                      row('Café & <b>'),{...row('Bad format'),ssid:'ff'},row('x'.repeat(33))]
        aplist[0].rssi='1'
        aplist[2].rssi='92'
        aplist[5].rssi='70'
        aplist.unshift({...row('Café & <b>'),rssi:'70'},row('psk','WPAPSK'),{...row('Wrong channel'),channel:'13'},
                       {...row('No ext'),extch:''},{...row('TKIP'),encry:'TKIP'},{...row('Broken'),channel:2})
        if(fault==='no-radio'&&scans===1)aplist.push(row(unavailable))
        if(fault==='large-scan'&&scans===1)return r.fulfill({contentType:'application/json',
          body:JSON.stringify({aplist,padding:'é'.repeat(17500)})})
        if(fault==='failed-scan'&&scans===1)return r.fulfill({status:503,body:'Unavailable'})
        return r.fulfill({contentType:'application/json',body:JSON.stringify({aplist:fault==='rescan'&&scans===1?[]:aplist})})
      }
      if(url!==api||req.method()!=='POST'){blocked++;return r.abort()}
      if(payload==='STATE'&&purpose==='wifi'&&first){
        queries++
        if(queries>13){blocked++;return r.abort()}
        if(fault==='disconnected')return r.abort('internetdisconnected')
        let state=native('STATE')
        if(['bad-state','stale'].includes(fault)){
          const mode='JOINED'
          const id=fault==='stale'?'21'.repeat(24):nonce
          const tag=fault==='bad-state'?'03'.repeat(32):stamp(mode,id).toString('hex')
          state=mode+' '+id+' '+tag+'\n'
        }
        return r.fulfill({contentType:'text/plain',body:state})
      }
      if(!(/^(BEGIN|[A-Za-z0-9_-]{342})$/.test(payload))){blocked++;return r.abort()}
      const hello=payload==='BEGIN'
      if(hello)challenges++
      else{tickets++;first=payload}
      if(challenges>expectedChallenges||tickets>(tryAgain?2:1)){blocked++;return r.abort()}
      const data=native(payload)
      if(hello)nonce=check(data,'OPEN')
      else{
        receipt=data
        assert.equal(check(data,purpose==='check'?'CHECKING':'SEARCHING'),nonce)
        verified++
        if(fault==='lost-acceptance')return r.abort('internetdisconnected')
      }
      // A different Pria has the same local address and a valid reply for its own card.
      let answer=data
      if(hello&&(fault==='other-speaker'&&challenges===1||fault==='changed'&&challenges===2))
        answer='OPEN '+nonce+' '+createHmac('sha256',Buffer.alloc(32,1)).update('Pria 2 OPEN '+nonce).digest('hex')+'\n'
      if(fault==='bad-receipt'&&!hello)answer=data.slice(0,-2)+(data.at(-2)==='1'?'0':'1')+'\n'
      return r.fulfill({contentType:'text/plain',body:answer})
    })
    const page=await context.newPage()
    page.setDefaultTimeout(7500)
    if(fault==='retired'){
      // A phone can keep an old scan in its history. Do not ask for a
      // password when a link is stale, incomplete or for a different unit.
      for(const link of [card.replace('#v3.', '#v2.').slice(0,-17),card.slice(0,-17),
                         card.replace('.wifi.'+suffix, '.wifi.'+(suffix==='FFFF'?'0000':'FFFF')),
                         card.replace('/#','/?x=1#')]){
        await page.goto('about:blank')
        await page.goto(link)
        await page.waitForLoadState('networkidle')
        assert.equal(await page.locator('input:visible, #go:visible').count(),0)
        assert(!page.url().includes('#'),'Private fragment remained in history')
      }
      assert.equal(tickets+challenges+errors+blocked+unsafe,0)
      return
    }
    if(purpose!=='phone'&&!fault){
      await page.setContent(read(testCard?'sample-check.html':'sample.html').toString())
      await page.evaluate(async()=>{
        await Promise.all([document.fonts.ready,document.images[0].decode()])
        await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))
      })
      const link=page.locator('a')
      assert(await link.getAttribute('href')===card,'The card did not identify this speaker')
      if(!testCard)assert((await page.locator('body').innerText()).includes(ssid),'Wrong network on setup card')
      assert.equal(await page.locator('.password').count(),0)
      assert(!setup||!(await page.locator('body').innerText()).includes(setup))
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1&&document.images.length===1&&document.images[0].naturalWidth>500))
      const shot=path.join(dir,label+'-card.png')
      await page.screenshot({path:shot,fullPage:true})
      execFileSync(reader,['--screen',shot],{input:card})
      if(!apple&&!device&&width===375&&theme==='light'){
        const pdf=path.join(dir,testCard?'sample-check.pdf':'sample.pdf')
        await page.pdf({format:'Letter',path:pdf})
        execFileSync(reader,['--verify',pdf],{input:card})
      }
      if(mobile)await link.tap()
      else{
        await link.focus()
        await page.keyboard.press('Enter')
      }
    }else await page.goto(card)
    await page.locator('#go').waitFor()
    assert.equal(page.url(),parent+'/')
    let taps=0
    const tap=async button=>{
      if(button===go)taps++
      if(mobile)return button.tap()
      if(!apple)return button.click()
      // Headless WebKit on this Mac can send mouse events to
      // the document root. Verify the hit target and exercise keyboard input.
      await button.scrollIntoViewIfNeeded()
      assert(await button.evaluate(el=>{
        const {x,y,width,height}=el.getBoundingClientRect()
        return el.contains(document.elementFromPoint(x+width/2,y+height/2))
      }),'Control covered at its center')
      await button.focus()
      await page.keyboard.press('Enter')
    }
    const go=page.locator('#go')
    if(testCard)assert.equal(await page.locator('input:visible').count(),0)
    async function checkForm(){
      await page.locator('#password').waitFor()
      await page.evaluate(()=>document.fonts.ready)
      if(!fault){
        const size=await page.evaluate(()=>[document.documentElement.scrollWidth-innerWidth,...Array.from(document.querySelectorAll('input,select,button')).filter(x=>x.offsetHeight).map(x=>x.offsetHeight)])
        assert(size[0]<=1&&Math.min(...size.slice(1))>=48,'Mobile sizing '+size)
        await page.screenshot({path:path.join(dir,label+'-enter.png')})
      }
      if(!device){
        await tap(go)
        assert(await page.locator('#issue').isVisible())
      }
    }
    if(purpose==='phone'){
      await checkForm()
      await page.locator('#name').fill(fakeName)
      await page.locator('#password').fill(fakePass)
    }
    if(purpose==='wifi'){
      assert.equal(await page.locator('#network').textContent(),ssid)
      assert.equal(await page.locator('input:visible').count(),0)
      assert.equal(await page.evaluate(()=>window.copied.length),0)
      assert(!(await page.locator('body').innerText()).includes(setup))
      if(!fault)await page.screenshot({path:path.join(dir,label+'-copy.png'),fullPage:true})
      if(fault==='edit')await tap(page.locator('#known'))
      else await tap(go)
      await page.locator('#passwordHint').waitFor()
      if(fault==='clipboard'){
        assert.equal(await page.locator('#access').innerText(),setup)
        assert.equal(await page.evaluate(()=>window.copied.length),0)
      }else if(fault!=='edit'){
        assert(await page.evaluate(s=>window.copied.length===1&&window.copied[0]===s,setup),'Wrong clipboard content')
        assert(!(await page.locator('body').innerText()).includes(setup))
      }
    }
    if(named&&!fault){
      assert.equal(await page.locator('#network').innerText(),ssid)
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
      await page.screenshot({path:path.join(dir,label+'-switch.png'),fullPage:true})
      const help=page.locator('#missing summary')
      if(!device){
        if(mobile)await help.tap()
        else{
          await go.focus()
          await page.keyboard.press('Tab')
          assert(await help.evaluate(el=>el===document.activeElement&&parseInt(getComputedStyle(el).outlineWidth)>=2))
          await page.keyboard.press('Enter')
        }
        assert(await page.locator('#missing p').isVisible())
        await tap(help)
      }
    }
    if(fault==='blocked'){
      await page.evaluate(()=>{const open=window.open;window.open=()=>{window.open=open;return null}})
      await tap(go)
      assert(await page.locator('#issue').isVisible())
      assert.equal(tickets+challenges,0)
    }
    async function send(){
      attempts++
      const opened=named?null:context.waitForEvent('page',{timeout:9500})
      await tap(go)
      return opened
    }
    async function returnedToPage(){
      // WebKit posts the close event just after the opener paints its next state.
      for(const tab of context.pages())if(tab!==page&&!tab.isClosed())
        await tab.waitForEvent('close',{timeout:2000})
      assert.equal(context.pages().length,1)
    }
    if(['other-speaker','factory','missing','legacy'].includes(fault)){
      await send()
      await page.locator('#issue').waitFor({timeout:12500}).catch(async()=>{
        console.log('Recovery failed',name,purpose,fault,await page.locator('#title').innerText(),{tickets,challenges,errors,blocked})
        throw Error('Instructions did not return after the network failed')
      })
      assert.equal(tickets+scans,0)
      await returnedToPage()
      assert.equal(await page.locator('#network').innerText(),ssid)
      assert.equal(await page.locator('input:visible').count(),0)
      await page.screenshot({path:path.join(dir,label+'-retry.png'),fullPage:true})
    }
    if(purpose==='wifi'){
      await send()
      await page.waitForFunction(()=>document.body.dataset.step==='networks',undefined,{timeout:13000})
      await returnedToPage()
      assert.equal(tickets,0)
      assert.equal(scans,1)
      assert.equal(await page.locator('input:visible').count(),0)
      if(initialFailure){
        assert.equal(await page.locator('#title').innerText(),fault==='rescan'?'No networks found':'Couldn’t get the Wi-Fi list')
        assert.equal(await go.textContent(),'Scan again')
        assert.equal(await page.locator('#ssid button').count(),0)
        await send()
        await page.locator('#ssid').waitFor()
        assert.equal(scans,2)
      }
      const rows=page.locator('#ssid button')
      const names=[fakeName,'Café & <b>']
      if(fault==='no-radio')names.push(unavailable)
      assert.deepEqual(await rows.allTextContents(),names)
      if(!fault){
        assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1&&
          [...document.querySelectorAll('#ssid button')].every(b=>b.offsetHeight>=48)))
        await page.screenshot({path:path.join(dir,label+'-networks.png'),fullPage:true})
      }
      if(fault==='choose-again'){
        await tap(rows.nth(1))
        await page.locator('#password').fill(fakePass)
        await tap(page.locator('#change'))
        assert.equal(await page.locator('#password').inputValue(),'')
        assert.equal(await page.locator('input:visible').count(),0)
        assert.equal(scans,1)
      }
      const choice=fault==='no-match'?1:fault==='no-radio'?2:0
      if(fault==='old-list'){
        await page.clock.setFixedTime(new Date(Date.now()+301000))
        await tap(rows.first())
        await page.getByRole('heading',{name:'Setup timed out'}).waitFor()
        assert.equal(await page.locator('input:visible, #ssid button').count(),0)
        assert.equal(errors+unsafe+blocked+tickets,0)
        return
      }
      await tap(rows.nth(choice))
      assert.equal(await page.locator('#choice').textContent(),names[choice])
      assert.equal(await page.locator('input:visible').count(),1)
      await checkForm()
      if(fault==='choose-again'){
        await page.locator('#password').fill(setup)
        await tap(go)
        assert((await page.locator('#issue').innerText()).includes('Pria’s password'))
        assert.equal(await page.locator('#password').inputValue(),'')
        assert.equal(tickets,0)
      }
      await page.locator('#password').fill(fault==='rejected'?differentPass:fakePass)
      if(fault==='expired'){
        await tap(page.locator('#show'))
        await page.evaluate(()=>{
          Object.defineProperty(document,'hidden',{configurable:true,value:true})
          document.dispatchEvent(new Event('visibilitychange'))
          delete document.hidden
        })
        assert.equal(await page.locator('#password').getAttribute('type'),'password')
        await page.clock.setFixedTime(new Date(Date.now()+301000))
        await page.evaluate(()=>window.dispatchEvent(new Event('focus')))
        await page.getByRole('heading',{name:'Setup timed out'}).waitFor()
        await tap(go)
        assert.equal(await page.locator('#password').inputValue(),'')
        assert.equal(await page.locator('#ssid button').count(),0)
        assert.equal(tickets+errors+blocked+unsafe,0)
        return
      }
      if(['edit','changed'].includes(fault)){
        await send()
        await page.locator('#issue').waitFor({timeout:12500})
        assert.equal(tickets,0)
        if(fault==='edit'){
          await tap(page.locator('#missing summary'))
          await tap(page.locator('#edit'))
          assert.equal(await page.locator('#choice').textContent(),fakeName)
          assert.equal(await page.locator('#password').inputValue(),'')
          assert.equal(tickets+errors+blocked+unsafe,0)
          return
        }
      }
    }
    if(tryAgain){
      await send()
      const rejected=fault==='rejected'
      const reason=rejected?'Connect to home Wi-Fi':fault==='no-match'?'Pria lost the network':'Pria couldn’t join'
      await page.getByRole('heading',{name:reason,exact:true}).waitFor({timeout:12000})
      await returnedToPage()
      assert.equal(tickets,1)
      assert.equal(await page.locator('#password').inputValue(),'')
      assert.equal(native(first),'NO\n')
      if(rejected){
        assert(await page.locator('#issue').isVisible())
        assert.equal(await page.locator('#choice').textContent(),fakeName)
      }else{
        assert.equal(await page.locator('input:visible, #ssid button').count(),0)
        assert.equal(await go.textContent(),'Scan again')
        await send()
        await tap(page.getByRole('button',{name:fakeName,exact:true}))
        assert.equal(scans,2)
      }
      assert.equal(tickets,1)
      await page.locator('#password').fill(fakePass)
    }
    const tab=await send()||page
    const title=purpose==='check'?'Pria got the test':purpose==='wifi'?'Rejoin home Wi-Fi':'Turn on your hotspot'
    try{
      await tab.getByRole('heading',{name:title,exact:true}).waitFor({timeout:fault==='lost-acceptance'?19000:7000})
    }catch{
      console.log('Waiting state',name,purpose,width,fault,await page.locator('h1').textContent(),await tab.locator('h1').textContent({timeout:500}),{challenges,tickets,blocked,errors})
      throw Error('The setup page did not reach its expected step')
    }
    assert.equal(await page.locator('#password').inputValue(),'')
    assert.equal(tab.url(),named?parent+'/':origin+'/pria.html/')
    if(named)await returnedToPage()
    assert.equal(challenges,expectedChallenges)
    assert.equal(tickets,tryAgain?2:1)
    if(purpose==='wifi'){
      const missing=['lost-acceptance','bad-receipt'].includes(fault)
      assert(missing?queries===0:queries>=1)
      assert.equal((await page.locator('#message').innerText()).startsWith('Pria joined'),
                          !missing&&!['bad-state','stale','disconnected'].includes(fault))
      assert.equal(await page.locator('#networkName').innerText(),fakeName)
      assert(await go.isHidden())
      assert(await page.evaluate(()=>packet===null&&secret===null&&setupKey===null))
      assert.equal(await page.locator('#access').textContent(),'')
    }
    assert.equal(verified,tickets)
    if(tickets){
      const until=Date.now()+4000
      let final
      do{
        final=native('STATE')
        if(!/^(CHECKING|SEARCHING|JOINING) /.test(final))break
        await new Promise(done=>setTimeout(done,20))
      }while(Date.now()<until)
      // A check authenticates the spare. It cannot find a previous router at a new house.
      assert(check(final,purpose==='check'?'NO_RADIO':'JOINED')===nonce,'Stale radio reply')
    }
    if(!fault){
      assert.equal(native(first),'NO\n')
      assert(receipt)
      await tab.screenshot({path:path.join(dir,label+'-next.png')})
      if(purpose==='wifi'){
        const play=page.locator('#listen a')
        assert(await play.isVisible())
        assert.equal(await play.getAttribute('href'),'https://open.spotify.com/')
        assert(await play.evaluate(el=>el.offsetHeight>=48&&document.documentElement.scrollWidth<=innerWidth+1))
        const opening=context.waitForEvent('page')
        await tap(play)
        const app=await opening
        await app.getByText('Spotify test').waitFor()
        await app.close()
        await page.getByRole('heading',{name:'What’s your first song?'}).waitFor()
        assert(await page.locator('#music').isVisible())
        await page.screenshot({path:path.join(dir,label+'-listen.png'),fullPage:true})
      }
    }
    if(device){
      assert.equal(taps,3)
      console.log(device,'simulated',taps,'primary taps, one network selection, one typed password, one Spotify tap,',tickets,'encrypted request,',unsafe,'unexpected disclosures')
    }
    await tab.reload()
    await tab.getByRole('heading',{name:named?'Find your setup card':'Use your setup card'}).waitFor()
    assert.equal(verified,tickets)
    if(errors+blocked+unsafe)console.log('Unexpected browser activity',label,{errors,blocked,unsafe})
    assert.equal(errors+blocked+unsafe,0)
  }finally{
    await context.close()
    for(const f of ['.lock','.state','.next']){
      const filename=path.join(privacy,'pria-receiver-v2'+f)
      if(fs.existsSync(filename))fs.unlinkSync(filename)
    }
    fs.rmdirSync(privacy)
  }
}
;(async()=>{
  const b=await(apple?webkit:chromium).launch(apple?{}:{channel:'chrome',chromiumSandbox:true})
  try{
    for(const [width,height] of [[320,568],[375,812],[1440,900]])
      for(const theme of ['light','dark'])
        for(const purpose of ['phone','wifi','check'])await test(b,{purpose,width,height,theme})
    const device=apple?'iPhone 16':'Pixel 9'
    assert(devices[device])
    await test(b,{purpose:'wifi',device})
    for(const fault of ['factory','other-speaker','bad-receipt','expired','blocked','missing'])await test(b,{purpose:'wifi',fault})
    await test(b,{purpose:'check',fault:'missing'})
    for(const fault of ['retired','legacy','clipboard','edit','rejected','no-match','bad-state','stale','lost-acceptance','disconnected','failed-scan','large-scan','rescan','choose-again','changed','no-radio','old-list'])
      await test(b,{purpose:'wifi',fault})
    console.log(name,'passed 12 transfers, 6 checks, replay, reload, wrong speaker, missing page and network, blocked window, lost receipt, expiry')
    console.log(name,'passed retired cards, old firmware, denied clipboard, editing, rejected details, stale replies, disconnection, network selection, empty scans, rescan and a speaker swap')
  }finally{await b.close()}
})().catch(e=>{
  const line=String(e.stack).match(/enroll\.cjs:\d+:\d+/)?.[0]
  console.error(e.name,line||'setup simulation')
  process.exitCode=1
})
