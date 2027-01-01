/* ===== LEX_K для iPhone: місток до застосунку (додається після src/app.js лише у збірці tools/build_ios.py) =====
   Оболонка (Swift) слухає повідомлення window.webkit.messageHandlers.lexk і викликає window.LEXK_IOS.*.
   Тут усе, що в Telegram робить бот або сам Telegram: сповіщення, «Поділитися», буфер обміну, оновлення бази. */
(function(){
  const mh=window.webkit&&window.webkit.messageHandlers&&window.webkit.messageHandlers.lexk;
  const post=m=>{ try{ if(mh) mh.postMessage(m); }catch(_){} };
  const ENV=window.LEXK_ENV||{};
  const SUBS=[["iosChanges","Зміни позицій, за якими стежу","Позначка про відступ або зміну позиції з переліку «Мої підписки»"],
              ["iosVidstup","Нові позиції з відступом","Верховний Суд відступив від попереднього висновку"],
              ["iosNew","Нові позиції в базі","Одне сповіщення на оновлення: скільки позицій додано"]];
  const state=()=>post({t:"state",follow:Object.keys(S.follow).filter(k=>S.follow[k]).map(Number).filter(n=>n>0),
    subs:{changes:!!S.subs.iosChanges,vidstup:!!S.subs.iosVidstup,fresh:!!S.subs.iosNew}});

  // Буфер обміну: сторінка з пакета не має доступу до navigator.clipboard, тож копіює оболонка
  try{ Object.defineProperty(navigator,"clipboard",{configurable:true,value:{writeText:t=>{ post({t:"copy",text:String(t)}); return Promise.resolve(); }}}); }catch(_){}

  // Зберегли стан (підписки, перемикачі) — оболонка має знати, про що сповіщати
  const save0=save; save=function(){ save0(); state(); };

  // Блок сповіщень у «Стежу» замість сповіщень Telegram-бота
  window.iosNotifBlock=function(){
    return '<div class="sh">Сповіщення</div><div class="group">'+SUBS.map(x=>'<div class="row"><span class="main"><span class="t" style="font-size:15px">'+x[1]+'</span><div class="s">'+x[2]+'</div></span>'+sw(x[0],S.subs[x[0]])+'</div>').join("")+'</div>'+
     '<p class="note">Застосунок перевіряє оновлення бази, коли ви його відкриваєте, і час від часу у фоні — тоді, коли це дозволяє iPhone. Тому сповіщення може прийти із затримкою. Дозвіл на сповіщення iPhone запитає під час першого ввімкнення.</p>'+
     '<div class="sh">LEX_K у Telegram</div><div class="group"><a class="row" href="https://t.me/lexk_sud" target="_blank" rel="noopener"><span class="main"><span class="t" style="font-size:15px">Канал LEX_K</span><div class="s">Позиція дня, цифра дня, тижневий огляд</div></span><span class="chev">↗</span></a>'+
     '<a class="row" href="https://t.me/lexa_praktyka_bot" target="_blank" rel="noopener"><span class="main"><span class="t" style="font-size:15px">Бот LEX_K</span><div class="s">Пошук позицій і перевірка посилань у чаті</div></span><span class="chev">↗</span></a></div>';
  };

  // «Про дані»: джерела, застереження, приватність, оновлення бази
  const about0=vAbout;
  vAbout=function(){
    const lnk=(u,t,s)=>'<a class="row" href="'+u+'" target="_blank" rel="noopener"><span class="main"><span class="t" style="font-size:15px">'+t+'</span><div class="s">'+s+'</div></span><span class="chev">↗</span></a>';
    const extra='<div class="sh">Джерела</div><div class="group">'+
      lnk("https://lpd.court.gov.ua/","База правових позицій Верховного Суду","lpd.court.gov.ua — офіційні тексти позицій")+
      lnk("https://reyestr.court.gov.ua/","Єдиний державний реєстр судових рішень","reyestr.court.gov.ua — тексти рішень; відкриті дані реєстру оприлюднює ДСА України")+'</div>'+
      '<div class="alert a-info"><b>Незалежний довідник</b>LEX_K не є застосунком Верховного Суду, Державної судової адміністрації чи іншого державного органу й не пов’язаний із ними. Це довідкові матеріали, а не правнича допомога: перед посиланням на позицію звіряйте її з текстом рішення.</div>'+
      '<div class="sh">Приватність</div><div class="group"><div class="row"><span class="main"><div class="s" style="font-size:14px;margin:0">Застосунок не має реєстрації, реклами й аналітики та не збирає персональних даних. Підписки й налаштування зберігаються лише на цьому iPhone. Текст для «Перевірки посилань» нікуди не надсилається. У мережу застосунок звертається лише по оновлення бази.</div></span></div>'+
      (ENV.privacy?lnk(ENV.privacy,"Політика приватності","Повний текст"):'')+'</div>'+
      '<div class="sh">Застосунок</div><div class="group">'+
      '<div class="row"><span class="main t" style="font-size:15px">Версія</span><span class="v">'+esc(ENV.version||"")+'</span></div>'+
      '<div class="row"><span class="main t" style="font-size:15px">База на цьому iPhone</span><span class="v">'+esc(ENV.dataDate||"")+'</span></div>'+
      '<button class="row" data-a="iosrefresh"><span class="main"><span class="t" style="font-size:15px">Перевірити оновлення бази</span><div class="s">Завантажує нові дані, якщо вони є</div></span><span class="chev">⟳</span></button></div>';
    return about0().replace(/<\/div>$/,extra+'</div>');
  };

  document.addEventListener("click",e=>{ const b=e.target.closest('[data-a="iosrefresh"]'); if(!b) return; toast("Перевіряю оновлення бази…"); post({t:"refresh"}); });

  const openCode=code=>{
    if(/^pos-\d+$/.test(code)){ const id=code.slice(4);
      Promise.all([loadKPK(),loadKKD()]).then(()=>{ if(!P(id)){ toast("Позиції № "+id+" у базі на цьому iPhone немає"); return; }
        if(!S.inst){ S.inst="all"; save(); } S.tab="positions"; S.posD="all"; S.stacks.positions=[{v:"home"}]; push("pos",id); }); return true; }
    if(/^s-[A-Za-z0-9_-]+$/.test(code)){ if(!openShared(code)) return false; if(!S.inst){ S.inst="all"; save(); }
      try{ render(); }catch(_){ S.stacks[S.tab]=[{v:"home"}]; render(); } return true; }
    if(code==="check"){ if(!S.inst){ S.inst="all"; save(); } S.tab="more"; S.stacks.more=[{v:"home"},{v:"check"}]; render(); return true; }
    if(code==="search"){ if(!S.inst){ S.inst="all"; save(); } S.tab="positions"; S.stacks.positions=[{v:"home"}]; render(); const q=$("q"); if(q) q.focus(); return true; }
    return false;
  };

  window.LEXK_IOS={
    share:(url,title)=>post({t:"share",url:String(url),title:String(title||"LEX_K")}),
    open:code=>{ try{ return openCode(String(code)); }catch(_){ return false; } },
    back:()=>{ try{ return goBack(); }catch(_){ return false; } },
    toast:m=>{ try{ toast(String(m)); }catch(_){} },
    state
  };
  state();
  post({t:"ready",cut:D.e||"",n:POS.length});
})();
