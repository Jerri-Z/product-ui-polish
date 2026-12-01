/* 新手引导 · iframe 内坐标代理
   只负责把指定选择器的元素位置回报给外层，不改动页面原有交互。 */
(function () {
  'use strict';
  if (window.__guideFrameLoaded) return;
  window.__guideFrameLoaded = true;

  window.addEventListener('message', function (ev) {
    var d = ev.data || {};
    if (d.type !== '__GUIDE_LOCATE__') return;

    var sel = d.sel || '';
    var el = null;
    try { el = document.querySelector(sel); } catch (e) { el = null; }

    if (el && d.scroll) {
      try { el.scrollIntoView({ block: 'center', inline: 'nearest' }); } catch (e) {}
    }

    function report() {
      var target = null;
      try { target = document.querySelector(sel); } catch (e) { target = null; }
      if (!target) {
        parent.postMessage({ type: '__GUIDE_RECT__', sel: sel, ok: false }, '*');
        return;
      }
      var r = target.getBoundingClientRect();
      parent.postMessage({
        type: '__GUIDE_RECT__',
        sel: sel,
        ok: true,
        x: r.left,
        y: r.top,
        w: r.width,
        h: r.height
      }, '*');
    }

    if (d.scroll) setTimeout(report, 260); else report();
  });
})();
