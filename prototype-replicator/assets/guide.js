/* Web 端通用 · 新用户引导（B 端风格）
   独立注入层：不改动原型原有 DOM 与交互逻辑。 */
(function () {
  'use strict';
  if (window.__guideLoaded) return;
  window.__guideLoaded = true;

  var KEY = 'guide_seen_v1';
  var frame = document.getElementById('__frame');

  var STEPS = [
    {
      where: 'top',
      sel: '[data-test-id="nav-project"]',
      title: '顶部切换模块',
      desc: '文件中心、资源中心、插件中心，点一下就切换。'
    },
    {
      where: 'frame',
      sel: '[data-test-id="menu-myDocument"]',
      title: '左侧是文件菜单',
      desc: '最近打开、我的文件、项目文件都在这里。'
    },
    {
      where: 'frame',
      page: 'pages/myDocument.html',
      sel: '[data-test-id="upload-file"]',
      title: '上传图纸',
      desc: '「上传文件」可多选，「上传文件夹」可整目录导入。'
    },
    {
      where: 'frame',
      sel: '.el-table__row',
      title: '右键操作文件',
      desc: '打开、分享、版本记录等操作，在文件行上右键就能看到。'
    },
    {
      where: 'top',
      sel: '.header-right',
      title: '右上角工具',
      desc: '通知、云盘容量、个人设置和帮助都在这里。'
    }
  ];

  function readSeen() { try { return localStorage.getItem(KEY) === '1'; } catch (e) { return false; } }
  function markSeen() { try { localStorage.setItem(KEY, '1'); } catch (e) {} }

  /* ---------- 样式 ---------- */
  var css = [
    '#__guideRoot{position:fixed;inset:0;z-index:2147483000;pointer-events:none;font-family:-apple-system,"Segoe UI","Microsoft YaHei",sans-serif}',
    '#__guideRoot .g-mask{position:absolute;background:rgba(16,24,40,.52);pointer-events:auto;transition:all .22s ease}',
    '#__guideRoot .g-hl{position:absolute;border:2px solid #2f6fed;border-radius:8px;box-shadow:0 0 0 4px rgba(47,111,237,.18),0 6px 18px rgba(16,24,40,.12);pointer-events:none;transition:all .22s ease;background:rgba(47,111,237,.06)}',
    '#__guideRoot .g-card{position:absolute;width:350px;box-sizing:border-box;background:#fff;border:1px solid #e4e8ef;border-radius:10px;box-shadow:0 14px 40px rgba(16,24,40,.2);padding:18px 20px 16px;pointer-events:auto;transition:left .22s ease,top .22s ease}',
    '.g-card .g-top{display:flex;align-items:center;justify-content:space-between;margin-bottom:10px}',
    '.g-card .g-step{font-size:12px;color:#2f6fed;font-weight:600;letter-spacing:.3px}',
    '.g-card .g-x{border:0;background:none;color:#98a2b3;font-size:19px;line-height:1;cursor:pointer;padding:0 2px}',
    '.g-card .g-x:hover{color:#475467}',
    '.g-card .g-title{font-size:16px;font-weight:600;color:#101828;line-height:1.5;margin-bottom:6px}',
    '.g-card .g-desc{font-size:13px;color:#667085;line-height:1.75}',
    '.g-card .g-bar{height:3px;background:#eef1f5;border-radius:2px;margin:16px 0 12px;overflow:hidden}',
    '.g-card .g-bar i{display:block;height:100%;background:#2f6fed;border-radius:2px;transition:width .22s ease}',
    '.g-card .g-foot{display:flex;align-items:center;justify-content:space-between}',
    '.g-card .g-skip{border:0;background:none;color:#98a2b3;font-size:12px;cursor:pointer;padding:6px 0}',
    '.g-card .g-skip:hover{color:#475467}',
    '.g-card .g-btns{display:flex;gap:8px}',
    '.g-card button.g-prev,.g-card button.g-next{font-size:13px;border-radius:6px;padding:7px 14px;cursor:pointer;font-family:inherit}',
    '.g-card button.g-prev{background:#fff;border:1px solid #d0d5dd;color:#344054}',
    '.g-card button.g-next{background:#2f6fed;border:1px solid #2f6fed;color:#fff}',
    '.g-card button.g-next:hover{background:#2158d4}',

    '#__guideWelcome{position:fixed;inset:0;z-index:2147483100;display:none;align-items:center;justify-content:flex-end;padding-right:80px;background:rgba(16,24,40,.55);font-family:-apple-system,"Segoe UI","Microsoft YaHei",sans-serif}',
    '#__guideWelcome .w-box{width:520px;max-width:calc(100vw - 32px);background:#fff;border-radius:14px;box-shadow:0 24px 64px rgba(16,24,40,.3);padding:30px 32px 26px;box-sizing:border-box}',
    '#__guideWelcome .w-mark{width:44px;height:44px;border-radius:10px;background:#eaf1ff;color:#2f6fed;display:flex;align-items:center;justify-content:center;font-size:22px;font-weight:700;margin-bottom:18px}',
    '#__guideWelcome h2{font-size:21px;color:#101828;margin:0 0 8px;font-weight:600}',
    '#__guideWelcome .w-acts{display:flex;align-items:center;justify-content:flex-end;gap:10px;border-top:1px solid #f0f2f5;padding-top:20px}',
    '#__guideWelcome button{font-size:14px;border-radius:7px;padding:9px 20px;cursor:pointer;font-family:inherit}',
    '#__guideWelcome .w-go{background:#2f6fed;border:1px solid #2f6fed;color:#fff;font-weight:500}',
    '#__guideWelcome .w-go:hover{background:#2158d4}',
    '#__guideWelcome .w-later{background:#fff;border:1px solid #d0d5dd;color:#475467}',

    '#__guideReopen{position:fixed;right:22px;bottom:22px;z-index:2147482900;width:42px;height:42px;border-radius:50%;background:#fff;border:1px solid #d0d5dd;color:#2f6fed;box-shadow:0 4px 16px rgba(16,24,40,.14);font-size:20px;font-weight:600;cursor:pointer;font-family:inherit;line-height:1}',
    '#__guideReopen:hover{background:#f5f8ff;border-color:#2f6fed}',
    '#__guideToast{position:fixed;left:50%;bottom:40px;transform:translateX(-50%);z-index:2147483200;background:#101828;color:#fff;font-size:13px;padding:10px 18px;border-radius:8px;box-shadow:0 8px 24px rgba(16,24,40,.2);display:none;font-family:-apple-system,"Segoe UI","Microsoft YaHei",sans-serif}'
  ].join('\n');
  var st = document.createElement('style');
  st.textContent = css;
  document.head.appendChild(st);

  /* ---------- DOM ---------- */
  var root = document.createElement('div');
  root.id = '__guideRoot';
  root.style.display = 'none';
  root.innerHTML =
    '<div class="g-mask"></div><div class="g-mask"></div><div class="g-mask"></div><div class="g-mask"></div>' +
    '<div class="g-hl"></div>' +
    '<div class="g-card">' +
      '<div class="g-top"><span class="g-step"></span><button class="g-x" title="退出引导">×</button></div>' +
      '<div class="g-title"></div><div class="g-desc"></div>' +
      '<div class="g-bar"><i></i></div>' +
      '<div class="g-foot"><button class="g-skip">跳过</button>' +
      '<div class="g-btns"><button class="g-prev">上一步</button><button class="g-next">下一步</button></div></div>' +
    '</div>';
  document.body.appendChild(root);

  var welcome = document.createElement('div');
  welcome.id = '__guideWelcome';
  welcome.innerHTML =
    '<div class="w-box">' +
      '<div class="w-mark">Z</div>' +
      '<h2>欢迎使用本系统</h2>' +
      '<div class="w-acts"><button class="w-go">开始引导</button><button class="w-later">稍后再说</button></div>' +
    '</div>';
  document.body.appendChild(welcome);

  var reopen = document.createElement('button');
  reopen.id = '__guideReopen';
  reopen.title = '新手引导';
  reopen.textContent = '?';
  document.body.appendChild(reopen);

  var toast = document.createElement('div');
  toast.id = '__guideToast';
  document.body.appendChild(toast);

  var masks = root.querySelectorAll('.g-mask');
  var hl = root.querySelector('.g-hl');
  var card = root.querySelector('.g-card');
  var cur = 0, active = false, pendingSel = '', locateTimer = null, toastTimer = null;

  /* ---------- 定位 ---------- */
  function place(x, y, w, h) {
    x = Math.round(x); y = Math.round(y); w = Math.round(w); h = Math.round(h);
    masks[0].style.cssText = 'left:0;top:0;width:100%;height:' + Math.max(0, y) + 'px';
    masks[1].style.cssText = 'left:0;top:' + (y + h) + 'px;width:100%;height:' + Math.max(0, window.innerHeight - y - h) + 'px';
    masks[2].style.cssText = 'left:0;top:' + y + 'px;width:' + Math.max(0, x) + 'px;height:' + h + 'px';
    masks[3].style.cssText = 'left:' + (x + w) + 'px;top:' + y + 'px;width:' + Math.max(0, window.innerWidth - x - w) + 'px;height:' + h + 'px';
    hl.style.cssText = 'left:' + x + 'px;top:' + y + 'px;width:' + w + 'px;height:' + h + 'px';

    var cw = 350;
    var ch = card.offsetHeight || 220;
    var left = Math.min(Math.max(x, 12), window.innerWidth - cw - 12);
    var top;
    if (y + h + ch + 16 < window.innerHeight) top = y + h + 14;
    else if (y - ch - 14 > 12) top = y - ch - 14;
    else top = Math.max(12, (window.innerHeight - ch) / 2);
    card.style.left = Math.round(left) + 'px';
    card.style.top = Math.round(top) + 'px';
  }

  function placeFallback() {
    var r = frame ? frame.getBoundingClientRect() : { left: 0, top: 60, width: window.innerWidth, height: window.innerHeight - 60 };
    place(r.left + 10, r.top + 10, r.width - 20, Math.min(r.height - 20, 96));
  }

  function ensurePage(page, cb) {
    if (!page || !frame || (frame.getAttribute('src') || '').indexOf(page) >= 0) { cb(); return; }
    var done = false;
    var onLoad = function () {
      if (done) return;
      done = true;
      frame.removeEventListener('load', onLoad);
      setTimeout(cb, 320);
    };
    frame.addEventListener('load', onLoad);
    frame.src = page;
    setTimeout(function () {
      if (done) return;
      done = true;
      frame.removeEventListener('load', onLoad);
      cb();
    }, 3000);
  }

  function locate(step) {
    clearTimeout(locateTimer);
    if (step.where === 'top') {
      var el = null;
      try { el = document.querySelector(step.sel); } catch (e) {}
      if (el) {
        var r = el.getBoundingClientRect();
        place(r.left - 4, r.top - 4, r.width + 8, r.height + 8);
      } else placeFallback();
      return;
    }
    if (!frame) { placeFallback(); return; }
    pendingSel = step.sel;
    try {
      frame.contentWindow.postMessage({ type: '__GUIDE_LOCATE__', sel: step.sel, scroll: true }, '*');
    } catch (e) {}
    locateTimer = setTimeout(function () {
      if (pendingSel === step.sel) placeFallback();
    }, 1800);
  }

  window.addEventListener('message', function (ev) {
    var d = ev.data || {};
    if (d.type !== '__GUIDE_RECT__' || !active || d.sel !== pendingSel) return;
    clearTimeout(locateTimer);
    if (!d.ok || !frame) { placeFallback(); return; }
    var ir = frame.getBoundingClientRect();
    place(ir.left + d.x - 4, ir.top + d.y - 4, d.w + 8, d.h + 8);
  });

  /* ---------- 流程 ---------- */
  function render() {
    var s = STEPS[cur];
    card.querySelector('.g-step').textContent = (cur + 1) + ' / ' + STEPS.length;
    card.querySelector('.g-title').textContent = s.title;
    card.querySelector('.g-desc').textContent = s.desc;
    card.querySelector('.g-prev').style.visibility = cur === 0 ? 'hidden' : 'visible';
    card.querySelector('.g-next').textContent = cur === STEPS.length - 1 ? '完成引导' : '下一步';
    card.querySelector('.g-bar i').style.width = ((cur + 1) / STEPS.length * 100) + '%';
  }

  function showStep() {
    if (!active) return;
    render();
    root.style.display = 'block';
    ensurePage(STEPS[cur].page, function () {
      if (active) locate(STEPS[cur]);
    });
  }

  function start() {
    welcome.style.display = 'none';
    active = true;
    cur = 0;
    showStep();
  }

  function finish(silent) {
    active = false;
    clearTimeout(locateTimer);
    root.style.display = 'none';
    markSeen();
    if (!silent) showToast('好了，开始用吧');
  }

  function showToast(msg) {
    toast.textContent = msg;
    toast.style.display = 'block';
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toast.style.display = 'none'; }, 2600);
  }

  card.querySelector('.g-next').addEventListener('click', function () {
    if (cur < STEPS.length - 1) { cur++; showStep(); }
    else finish();
  });
  card.querySelector('.g-prev').addEventListener('click', function () {
    if (cur > 0) { cur--; showStep(); }
  });
  card.querySelector('.g-skip').addEventListener('click', function () { finish(); });
  card.querySelector('.g-x').addEventListener('click', function () { finish(); });

  welcome.querySelector('.w-go').addEventListener('click', start);
  welcome.querySelector('.w-later').addEventListener('click', function () {
    welcome.style.display = 'none';
    markSeen();
  });

  reopen.addEventListener('click', function () {
    if (active) { finish(true); return; }
    active = false;
    welcome.style.display = 'flex';
  });

  document.addEventListener('keydown', function (e) {
    if (!active) return;
    if (e.key === 'Escape') finish();
    if (e.key === 'ArrowRight' && cur < STEPS.length - 1) { cur++; showStep(); }
    if (e.key === 'ArrowLeft' && cur > 0) { cur--; showStep(); }
  });

  window.addEventListener('resize', function () {
    if (active) locate(STEPS[cur]);
  });

  setTimeout(function () {
    if (!readSeen()) welcome.style.display = 'flex';
  }, 900);
})();
