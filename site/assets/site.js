/* Ferrule site behaviour. No dependencies, no tracking, no build step.
   - theme switch with a no-flash inline boot (see each page head)
   - mobile navigation disclosure
   - copy buttons
   - scroll reveal that respects reduced motion and fails visible
   - pointer gloss on glass cards
*/
(function () {
  "use strict";

  var doc = document;
  var root = doc.documentElement;
  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  /* ---------- theme ---------- */
  var themeBtn = doc.querySelector("[data-theme-toggle]");
  if (themeBtn) {
    themeBtn.addEventListener("click", function () {
      var next = root.getAttribute("data-theme") === "light" ? "dark" : "light";
      root.setAttribute("data-theme", next);
      try { localStorage.setItem("ferrule-theme", next); } catch (e) {}
      themeBtn.setAttribute("aria-label", next === "light" ? "Switch to dark theme" : "Switch to light theme");
    });
  }

  /* ---------- mobile nav ---------- */
  var menuBtn = doc.querySelector("[data-menu-toggle]");
  var drawer = doc.querySelector("[data-mobile-nav]");
  if (menuBtn && drawer) {
    var setOpen = function (open) {
      drawer.setAttribute("data-open", open ? "true" : "false");
      menuBtn.setAttribute("aria-expanded", open ? "true" : "false");
      menuBtn.setAttribute("aria-label", open ? "Close navigation" : "Open navigation");
      doc.body.style.overflow = open ? "hidden" : "";
      if (open) {
        drawer.removeAttribute("inert");
      } else {
        drawer.setAttribute("inert", "");
      }
    };
    menuBtn.addEventListener("click", function () {
      setOpen(drawer.getAttribute("data-open") !== "true");
    });
    drawer.addEventListener("click", function (e) {
      if (e.target.closest("a")) setOpen(false);
    });
    doc.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && drawer.getAttribute("data-open") === "true") {
        setOpen(false);
        menuBtn.focus();
      }
    });
    window.addEventListener("resize", function () {
      if (window.innerWidth >= 880 && drawer.getAttribute("data-open") === "true") setOpen(false);
    });
  }

  /* ---------- copy ---------- */
  doc.querySelectorAll("[data-copy]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var target = doc.getElementById(btn.getAttribute("data-copy"));
      if (!target) return;
      var text = target.textContent.trim();
      var done = function () {
        btn.textContent = "Copied";
        btn.setAttribute("data-copied", "true");
        window.setTimeout(function () {
          btn.textContent = "Copy";
          btn.removeAttribute("data-copied");
        }, 1600);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done, done);
      } else {
        var area = doc.createElement("textarea");
        area.value = text;
        doc.body.appendChild(area);
        area.select();
        try { doc.execCommand("copy"); } catch (e) {}
        doc.body.removeChild(area);
        done();
      }
    });
  });

  /* ---------- reveal ---------- */
  /* Sections rise once as they enter. One transition, transform and opacity only,
     and the element is unobserved after it fires so scrolling back is free. */
  var autoReveal = doc.querySelectorAll(
    ".section > .wrap > .section-head, .section > .wrap > .split, .section > .wrap > .grid, " +
    ".card, .pass, .step, .state-cell, .swatch, .stat, .callout, .prose > h3, .table-wrap"
  );
  var revealItems = [].slice.call(doc.querySelectorAll(".reveal")).concat([].slice.call(autoReveal));
  if (revealItems.length) {
    if (reduceMotion.matches || !("IntersectionObserver" in window)) {
      revealItems.forEach(function (el) { el.classList.add("is-in"); });
    } else {
      revealItems.forEach(function (el, i) {
        el.classList.add("reveal");
        if (el.classList.contains("card") || el.classList.contains("stat") || el.classList.contains("step")) {
          el.style.transitionDelay = (Math.min(i % 4, 3) * 60) + "ms";
        }
      });
      var io = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-in");
            io.unobserve(entry.target);
          }
        });
      }, { rootMargin: "0px 0px -6% 0px", threshold: 0.04 });
      revealItems.forEach(function (el) { io.observe(el); });
    }
  }

  /* ---------- page transitions ---------- */
  /* Cross-document View Transitions: the browser morphs the old page into the new one.
     Browsers without support navigate normally, with no fake fade. */
  var sameOrigin = function (a) {
    return a.origin === location.origin && a.pathname !== location.pathname && !a.hash;
  };
  doc.addEventListener("click", function (e) {
    if (reduceMotion.matches) return;
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button !== 0) return;
    var a = e.target.closest("a");
    if (!a || !a.href || a.target === "_blank" || a.hasAttribute("download")) return;
    if (!sameOrigin(a)) return;
    if (!doc.startViewTransition) return;
    e.preventDefault();
    doc.startViewTransition(function () { location.href = a.href; });
  });

  /* Header progress bar: a 2px rule that grows while the next page loads. */
  try {
    if (sessionStorage.getItem("ferrule-nav") === "pending") {
      sessionStorage.removeItem("ferrule-nav");
      doc.documentElement.classList.add("nav-arrive");
      window.setTimeout(function () { doc.documentElement.classList.remove("nav-arrive"); }, 700);
    }
  } catch (e) {}

  /* ---------- glass gloss ---------- */
  if (!reduceMotion.matches) {
    doc.querySelectorAll(".glass").forEach(function (el) {
      el.addEventListener("pointermove", function (e) {
        var r = el.getBoundingClientRect();
        el.style.setProperty("--mx", ((e.clientX - r.left) / r.width) * 100 + "%");
        el.style.setProperty("--my", ((e.clientY - r.top) / r.height) * 100 + "%");
      }, { passive: true });
    });
  }

  /* ---------- year ---------- */

  doc.querySelectorAll("[data-year]").forEach(function (el) {
    el.textContent = String(new Date().getFullYear());
  });
})();
