# Turns the claude.ai Watchtower Conductor page (index.html) into the home-screen version in pwa/
import re,sys,os,shutil,hashlib
src=open('index.html',encoding='utf-8').read()
a=src.index('<!DOCTYPE html>'); b=src.rindex('</html>')+7
h=src[a:b]
HEAD='''<link rel="manifest" href="manifest.webmanifest">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="WT Conductor">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<meta name="theme-color" content="#24527f">
<link rel="apple-touch-icon" href="icon-180.png">
<style>
#netpill{position:fixed;right:10px;bottom:84px;z-index:99;font:600 13px/1 "Source Sans 3",system-ui,sans-serif;padding:8px 12px;border-radius:20px;background:var(--panel);border:1px solid var(--line);color:var(--soft);box-shadow:0 2px 8px rgba(0,0,0,.12);pointer-events:none;transition:opacity .4s}
#netpill i{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:7px;vertical-align:0;background:#3a9a5b}
#netpill.off i{background:#c8862a}
#netpill.fade{opacity:0}
#updbtn{position:fixed;right:10px;bottom:84px;z-index:100;min-height:48px;padding:0 18px;border:0;border-radius:24px;background:var(--blue);color:var(--bg);font:700 16px/1 "Source Sans 3",system-ui,sans-serif;box-shadow:0 2px 10px rgba(0,0,0,.25)}
</style>
'''
h=h.replace('<title>Watchtower Conductor</title>','<title>Watchtower Conductor</title>\n'+HEAD,1)
old="off:'Prepared weeks are not available in this view.'"
assert old in h
h=h.replace(old,"off:(navigator.onLine?'Online. ':'Offline mode. ')+dbWeeks.length+' prepared '+(dbWeeks.length===1?'week is':'weeks are')+' saved on this iPad. New weeks arrive the next time you open the app with internet.'",1)
TAIL='''<div id="netpill" aria-live="polite"><i></i><span></span></div>
<script>
(function(){
  var pill=document.getElementById('netpill'),txt=pill.querySelector('span'),t=null;
  function show(){var on=navigator.onLine;pill.classList.toggle('off',!on);txt.textContent=on?'Online · up to date':'Offline mode · everything is saved on this iPad';pill.classList.remove('fade');clearTimeout(t);if(on)t=setTimeout(function(){pill.classList.add('fade')},4000);}
  addEventListener('online',show);addEventListener('offline',show);show();
  if('serviceWorker' in navigator){navigator.serviceWorker.register('sw.js').catch(function(){});}
  /* Newer version check: runs when the app opens or comes back to the front. Loads the new version by itself only if
     nothing has been touched yet; otherwise shows a button, so the screen never changes during a study. */
  var MY='__PAGEVER__',touched=false,busy=false;
  ['touchstart','mousedown','keydown'].forEach(function(e){addEventListener(e,function(){touched=true},{passive:true,capture:true})});
  function load(v){try{sessionStorage.setItem('wtc-upd',v)}catch(e){}location.reload();}
  function check(){
    if(busy||!navigator.onLine)return;busy=true;
    fetch('sw.js?upd='+Date.now(),{cache:'no-store'}).then(function(r){return r.ok?r.text():''}).then(function(s){
      var m=s.match(/'wtc-([0-9a-f]{10})'/),v=m&&m[1];if(!v||v===MY)return;
      return fetch('index.html?upd='+Date.now(),{cache:'no-store'}).then(function(r){return r.ok?r.text():''}).then(function(h){
        if(h.indexOf("MY='"+v+"'")<0)return;
        return caches.keys().then(function(ks){return Promise.all(ks.filter(function(k){return k.indexOf('wtc-')===0}).map(function(k){return caches.open(k).then(function(c){return Promise.all(['./','./index.html'].map(function(u){return c.put(u,new Response(h,{headers:{'Content-Type':'text/html; charset=utf-8'}}))}))})}))}).then(function(){
          var tried='';try{tried=sessionStorage.getItem('wtc-upd')||''}catch(e){}
          if(!touched&&tried!==v){load(v);return}
          if(document.getElementById('updbtn'))return;
          var b=document.createElement('button');b.id='updbtn';b.type='button';b.textContent='New version ready · tap to load';b.onclick=function(){load(v)};document.body.appendChild(b);
        });
      });
    }).catch(function(){}).then(function(){busy=false});
  }
  addEventListener('load',function(){setTimeout(check,300)});
  document.addEventListener('visibilitychange',function(){if(!document.hidden)check()});
})();
</script>
'''
o2="' online. A new one is added each Sunday evening.'"
assert o2 in h
h=h.replace(o2,"' saved on this iPad. A new one is added each Sunday evening.'",1)
i=h.rindex('</body>'); h=h[:i]+TAIL+h[i:]
# put every current and upcoming week straight into the page so nothing depends on a download
import json,datetime
cut=(datetime.date.today()-datetime.timedelta(days=13)).isoformat()
ids=[x for x in json.load(open('weeks/index.json')) if x>=cut]
wk=[json.load(open(f'weeks/{x}.json')) for x in ids]
blk='<script type="application/json" id="embeddedWeeks">'+json.dumps(wk,ensure_ascii=False).replace('</','<\\/')+'</script>'
h=re.sub(r'<script type="application/json" id="embeddedWeeks">.*?</script>',lambda m:blk,h,count=1,flags=re.S)
print('weeks in page:',ids)
os.makedirs('pwa',exist_ok=True)
# Safety check: home-screen settings must sit inside <head>, or Safari makes a plain bookmark instead of an app.
_e=re.search(r'</head\s*>',h,re.I)
for _k in ('apple-mobile-web-app-capable','rel="manifest"','apple-touch-icon'):
    assert _e and 0<=h.find(_k)<_e.start(), 'STOP: '+_k+' is missing or outside <head>; Safari will not install this as an app'
ver=hashlib.sha1(h.encode()).hexdigest()[:10]
assert h.count('__PAGEVER__')==1
h=h.replace('__PAGEVER__',ver)
open('pwa/index.html','w',encoding='utf-8').write(h)
for d in ('weeks','pics'):
    if os.path.isdir(d): shutil.copytree(d,'pwa/'+d,dirs_exist_ok=True)
sw=open('tools/sw.template.js').read().replace('__VER__',ver)
open('pwa/sw.js','w').write(sw)
for f in ('manifest.webmanifest','icon-180.png','icon-512.png','.nojekyll'):
    shutil.copy('tools/'+f,'pwa/'+f)
print('pwa built',len(h)//1024,'KB, cache version',ver)
