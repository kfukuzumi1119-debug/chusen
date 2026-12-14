/* 抽選ノート：締切までの残り・受付状態の並べ替え・条件でしぼる・応募した印 */
(function () {
  var WD = "日月火水木金土";
  var KEY = "chusen-applied";
  function pt(s, end) {
    if (!s) return null;
    if (s.indexOf("T") > 0) return new Date(s + ":00+09:00");
    return new Date(s + (end ? "T23:59:00+09:00" : "T00:00:00+09:00"));
  }
  function md(d) { var j = new Date(d.getTime() + 9 * 3600e3); return (j.getUTCMonth() + 1) + "/" + j.getUTCDate() + "（" + WD[j.getUTCDay()] + "）"; }
  function hm(d) { var j = new Date(d.getTime() + 9 * 3600e3); return j.getUTCHours() + ":" + String(j.getUTCMinutes()).padStart(2, "0"); }
  function dayJ(d) { return Math.floor((d.getTime() + 9 * 3600e3) / 864e5); }
  var now = new Date();

  function stateOf(el) {
    var s = pt(el.dataset.start), e = pt(el.dataset.end, true);
    if (e && e < now) return "closed";
    if (s && s > now) return "soon";
    return "open";
  }
  function leftText(el, st) {
    var s = pt(el.dataset.start), e = pt(el.dataset.end, true), hasT = (el.dataset.end || "").indexOf("T") > 0;
    if (st === "closed") return { t: "締め切りました", c: "l-closed" };
    if (st === "soon") return { t: md(s) + (el.dataset.start.indexOf("T") > 0 ? " " + hm(s) : "") + " から受付", c: "l-soon" };
    if (!e) return { t: "受付中", c: "l-open" };
    var dd = dayJ(e) - dayJ(now), h = (e - now) / 3600e3;
    if (h < 6) return { t: "あと" + Math.max(1, Math.ceil(h)) + "時間で締切", c: "l-hot" };
    if (dd === 0) return { t: "今日 " + (hasT ? hm(e) : "") + " 締切", c: "l-hot" };
    if (dd === 1) return { t: "明日 " + (hasT ? hm(e) : "") + " 締切", c: "l-warm" };
    return { t: "締切まであと" + dd + "日", c: dd <= 3 ? "l-warm" : "l-open" };
  }

  // 受付状態を今の時刻で決め直して、正しい欄へ並べ替える
  var cards = Array.prototype.slice.call(document.querySelectorAll(".card"));
  cards.forEach(function (el) {
    var st = stateOf(el), lt = leftText(el, st), b = el.querySelector("[data-left]");
    if (b) { b.textContent = lt.t; b.className = "left " + lt.c; }
    el.dataset.st = st;
    var list = el.closest("[data-list]");
    if (!list || list.dataset.list === st) return;
    var to = document.querySelector('[data-list="' + st + '"]');
    if (to) to.appendChild(el); else el.remove();   // トップは「受付中」しかないので締め切ったものは消す
  });
  function sortList(list) {
    var st = list.dataset.list, xs = Array.prototype.slice.call(list.querySelectorAll(".card"));
    xs.sort(function (a, b) {
      if (st === "soon") return pt(a.dataset.start) - pt(b.dataset.start);
      if (st === "closed") return pt(b.dataset.end, true) - pt(a.dataset.end, true);
      return pt(a.dataset.end, true) - pt(b.dataset.end, true);
    });
    xs.forEach(function (x) { list.appendChild(x); });
  }
  function refreshSections() {
    document.querySelectorAll("[data-list]").forEach(function (list) {
      sortList(list);
      var sec = list.closest("[data-sec]"), vis = list.querySelectorAll(".card:not([hidden])").length;
      if (sec && sec.dataset.sec !== "open") sec.hidden = !vis;
      var emp = sec && sec.querySelector("[data-empty]");
      if (emp) emp.hidden = !!vis;
    });
  }

  // 応募条件でしぼる
  var fbox = document.querySelector(".filters"), on = {};
  var PKEY = "chusen-pref", psel = document.querySelector("[data-pref]"), pref = "";
  try { pref = localStorage.getItem(PKEY) || ""; } catch (e) {}
  function pass(el) {
    var c = (el.dataset.c || "").split(" "), how = el.dataset.how, ar = (el.dataset.area || "全国").split(" ");
    if (pref && ar.indexOf("全国") < 0 && ar.indexOf(pref) < 0) return false;
    if (on.nohistory && c.indexOf("history") >= 0) return false;
    if (on.nocard && c.indexOf("card") >= 0) return false;
    if (on.noapp && (c.indexOf("app") >= 0 || how === "app")) return false;
    if (on.nofollow && c.indexOf("follow") >= 0) return false;
    if (on.online && (how === "store" || c.indexOf("pickup") >= 0)) return false;
    if (on.store && how !== "store") return false;
    return true;
  }
  function applyFilter() {
    var n = 0;
    document.querySelectorAll(".card").forEach(function (el) { var ok = pass(el); el.hidden = !ok; if (ok && el.dataset.st === "open") n++; });
    var cnt = document.querySelector("[data-count]");
    if (cnt) cnt.textContent = (pref || Object.keys(on).some(function (k) { return on[k]; })) ? "受付中のうち " + n + "件が当てはまります" : "";
    refreshSections();
  }
  if (fbox) {
    fbox.hidden = false;
    fbox.addEventListener("click", function (ev) {
      var b = ev.target.closest(".chip"); if (!b) return;
      var k = b.dataset.f; on[k] = !on[k];
      if (k === "online" && on.online) { on.store = false; } if (k === "store" && on.store) { on.online = false; }
      fbox.querySelectorAll(".chip").forEach(function (x) { x.setAttribute("aria-pressed", !!on[x.dataset.f]); });
      applyFilter();
    });
    if (psel) {
      psel.value = pref;
      psel.addEventListener("change", function () {
        pref = psel.value;
        try { if (pref) localStorage.setItem(PKEY, pref); else localStorage.removeItem(PKEY); } catch (e) {}
        applyFilter();
      });
      if (pref) applyFilter();
    }
  }
  refreshSections();

  // 応募した印（この端末だけに保存）
  function getA() { try { return JSON.parse(localStorage.getItem(KEY) || "{}"); } catch (e) { return {}; } }
  function setA(a) { try { localStorage.setItem(KEY, JSON.stringify(a)); } catch (e) {} }
  function paint() {
    var a = getA();
    document.querySelectorAll(".card").forEach(function (el) {
      var b = el.querySelector("[data-mark]"); if (!b) return;
      var y = !!a[el.dataset.id];
      b.textContent = y ? "応募済み ✓" : "応募した";
      b.classList.toggle("done", y);
      b.setAttribute("aria-pressed", y);
    });
  }
  document.addEventListener("click", function (ev) {
    var b = ev.target.closest("[data-mark]"); if (!b) return;
    var id = b.closest(".card").dataset.id, a = getA();
    if (a[id]) delete a[id]; else a[id] = Date.now();
    setA(a); paint(); mine();
  });
  paint();

  // トップの「応募した抽選」
  var mineSec = document.getElementById("mine"), DATA = null;
  function esc(s) { return String(s || "").replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function mine() {
    if (!mineSec) return;
    var a = getA(), ids = Object.keys(a);
    if (!ids.length) { mineSec.hidden = true; return; }
    function draw() {
      var by = {}; (DATA.lotteries || []).forEach(function (l) { by[l.id] = l; });
      var xs = ids.map(function (id) { return by[id]; }).filter(Boolean);
      xs.sort(function (p, q) { return (p.announce || "9") < (q.announce || "9") ? -1 : 1; });
      mineSec.hidden = !xs.length;
      document.getElementById("mineList").innerHTML = xs.map(function (l) {
        var an = l.announce ? md(pt(l.announce)) : "", d = l.announce ? dayJ(pt(l.announce)) - dayJ(now) : null;
        var badge = d === null ? "" : d > 0 ? "あと" + d + "日" : d === 0 ? "今日" : "発表済み";
        return '<div class="mrow"><p class="mt"><a href="l/' + esc(l.id) + '.html">' + esc(l.title) + '</a></p>' +
          '<p class="ma"><span class="mb">' + esc(badge) + '</span>当選発表 ' + esc(an + (l.announceNote || "")) + (an || l.announceNote ? "" : "未公表") + '</p>' +
          (l.buy ? '<p class="mbuy">購入：' + esc(l.buy) + '</p>' : '') +
          '<p class="mx"><a href="' + esc(l.url) + '" target="_blank" rel="noopener">公式ページ</a>　<button type="button" class="unmark" data-un="' + esc(l.id) + '">リストから外す</button></p></div>';
      }).join("");
    }
    if (DATA) return draw();
    fetch("data.json", { cache: "no-cache" }).then(function (r) { return r.json(); }).then(function (j) { DATA = j; draw(); }).catch(function () {});
  }
  document.addEventListener("click", function (ev) {
    var b = ev.target.closest("[data-un]"); if (!b) return;
    var a = getA(); delete a[b.dataset.un]; setA(a); paint(); mine();
  });
  mine();
})();
