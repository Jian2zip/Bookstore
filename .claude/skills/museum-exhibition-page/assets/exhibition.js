/*
 * museum-exhibition-page　互動腳本
 * 無外部依賴。內容由頁面先定義 window.EXHIBIT，再載入本檔：
 *
 *   window.EXHIBIT = {
 *     replies: { yes:"…", no:"…", unsure:"…" },        // 序廳提問的回覆；鍵對應 .choice 的 data-answer
 *     scenes:  { key:{cat,img,title,src,text,note} },   // 「細讀」互動；可省略
 *     firstScene: "key"                                  // 預設場景；可省略
 *   };
 *
 * 需要的 DOM 約定見 assets/skeleton.html。找不到的區塊會直接略過，不會報錯。
 */
(function () {
  var C = window.EXHIBIT || {};
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  /* 1. 序廳提問：作答後才揭示作品名稱與展名 */
  var choices = $$('.choice');
  choices.forEach(function (b) {
    b.addEventListener('click', function () {
      choices.forEach(function (x) { x.setAttribute('aria-pressed', 'false'); });
      b.setAttribute('aria-pressed', 'true');
      var reply = $('#reply');
      if (reply && C.replies) reply.textContent = C.replies[b.dataset.answer] || '';
      var duo = $('#duo'); if (duo) duo.classList.add('revealed');
      var rv = $('#reveal'); if (rv) rv.classList.add('on');
    });
  });

  /* 2. 分頁（tablist）：同一頁可有多組，以 aria-controls 對應面板 */
  $$('[role="tablist"]').forEach(function (list) {
    var tabs = $$('[role="tab"]', list);
    function select(t) {
      tabs.forEach(function (x) {
        var on = x === t, p = document.getElementById(x.getAttribute('aria-controls'));
        x.setAttribute('aria-selected', on); x.tabIndex = on ? 0 : -1;
        if (p) { p.classList.toggle('on', on); p.hidden = !on; }
      });
    }
    tabs.forEach(function (t, i) {
      t.addEventListener('click', function () { select(t); });
      t.addEventListener('keydown', function (e) {
        var d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0;
        if (d) { var n = tabs[(i + d + tabs.length) % tabs.length]; select(n); n.focus(); }
      });
    });
  });

  /* 3. 細讀：點選情節，換圖並更新說明牌 */
  var scenes = C.scenes || {};
  function showScene(key) {
    var s = scenes[key], im = $('#scene-img');
    if (!s || !im) return;
    im.src = 'img/' + s.img; im.alt = (s.title || '') + '（局部）';
    im.dataset.cap = [s.cat, s.title, s.src].filter(Boolean).join('｜');
    [['#scene-cat', s.cat], ['#scene-title', s.title], ['#scene-src', s.src],
     ['#scene-text', s.text], ['#scene-note', s.note]].forEach(function (p) {
      var el = $(p[0]); if (el) el.textContent = p[1] || '';
    });
  }
  var sbtns = $$('.scene');
  sbtns.forEach(function (b) {
    b.addEventListener('click', function () {
      sbtns.forEach(function (x) { x.setAttribute('aria-pressed', 'false'); });
      b.setAttribute('aria-pressed', 'true');
      showScene(b.dataset.scene);
    });
  });
  if (sbtns.length) showScene(C.firstScene || sbtns[0].dataset.scene);

  /* 4. 展後練習：選後即時顯示解說，只計第一次作答 */
  var qs = $$('.qz'), done = 0, right = 0;
  qs.forEach(function (q) {
    var opts = $$('.opt', q), fb = $('.fb', q);
    opts.forEach(function (o) {
      o.addEventListener('click', function () {
        if (q.dataset.done) return;
        q.dataset.done = '1'; done++;
        var ok = o.textContent === q.dataset.answer; if (ok) right++;
        opts.forEach(function (x) {
          if (x.textContent === q.dataset.answer) x.classList.add('right');
          x.disabled = true;
        });
        if (!ok) o.classList.add('wrong');
        fb.textContent = (ok ? '正確。' : '答案為「' + q.dataset.answer + '」。') + fb.dataset.why;
        if (done === qs.length) {
          var sc = $('#score'); if (sc) sc.textContent = '完成：答對 ' + right + ' / ' + qs.length + ' 題。';
        }
      });
    });
  });

  /* 5. 燈箱：任何帶 data-cap 的 <img> 點擊後放大，說明文字取自 data-cap */
  var lb = $('#lb'), li = $('#lb-img'), lc = $('#lb-cap');
  if (lb) {
    document.addEventListener('click', function (e) {
      var t = e.target;
      if (t.tagName === 'IMG' && t.dataset.cap !== undefined && !lb.contains(t)) {
        li.src = t.src; li.alt = t.alt; lc.textContent = t.dataset.cap || t.alt;
        if (lb.showModal) lb.showModal();
      }
    });
    $('#lb-close').addEventListener('click', function () { lb.close(); });
    lb.addEventListener('click', function (e) { if (e.target === lb) lb.close(); });
  }
})();
