// Videos: se reproducen solos solo mientras están en pantalla y si la persona
// no pidió movimiento reducido. Sin este script los videos siguen funcionando
// con sus controles; nada del contenido depende de JavaScript.
(function () {
  "use strict";
  var videos = document.querySelectorAll("video[data-autoplay]");
  if (!videos.length || !("IntersectionObserver" in window)) return;

  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)");
  var visible = new Set();
  var state = new Map();

  function play(video) {
    var s = state.get(video);
    if (reduce.matches || s.userPaused || !video.paused) return;
    var p = video.play();
    if (p && p.catch) p.catch(function () {});
  }

  function pause(video) {
    if (video.paused) return;
    state.get(video).ownPause = true;
    video.pause();
  }

  videos.forEach(function (video) {
    var s = { userPaused: false, ownPause: false };
    state.set(video, s);
    // Si la persona pausa con los controles, no se vuelve a reproducir solo.
    video.addEventListener("pause", function () {
      if (s.ownPause) s.ownPause = false;
      else if (visible.has(video)) s.userPaused = true;
    });
    video.addEventListener("play", function () {
      s.userPaused = false;
    });
  });

  var observer = new IntersectionObserver(
    function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          visible.add(entry.target);
          play(entry.target);
        } else {
          visible.delete(entry.target);
          pause(entry.target);
        }
      });
    },
    { threshold: 0.4 }
  );
  videos.forEach(function (video) {
    observer.observe(video);
  });

  function onMotionChange() {
    videos.forEach(function (video) {
      if (reduce.matches) pause(video);
      else if (visible.has(video)) play(video);
    });
  }
  if (reduce.addEventListener) reduce.addEventListener("change", onMotionChange);
  else if (reduce.addListener) reduce.addListener(onMotionChange);
})();

// Demo de scroll: una secuencia de fotogramas que avanza según cuánto se ha
// bajado por la figura. No intercepta la rueda, el teclado ni el tacto: la página
// se desplaza como siempre. Con movimiento reducido queda la imagen fija.
(function () {
  "use strict";
  var figs = document.querySelectorAll("figure[data-scrub]");
  if (!figs.length || !("IntersectionObserver" in window)) return;
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)");

  figs.forEach(function (fig) {
    var stage = fig.querySelector(".scrub-stage");
    var canvas = fig.querySelector("canvas");
    var ctx = canvas.getContext && canvas.getContext("2d");
    var count = parseInt(fig.getAttribute("data-count"), 10);
    var base = fig.getAttribute("data-base");
    var ext = fig.getAttribute("data-ext");
    if (!ctx || !count || !base) return;

    var frames = [];
    var drawn = -1;
    var queued = false;

    function ready(img) {
      return img && img.complete && img.naturalWidth > 0;
    }

    function load() {
      if (frames.length) return;
      for (var i = 0; i < count; i++) {
        var img = new Image();
        img.decoding = "async";
        img.onload = schedule;
        img.src = base + ("00" + i).slice(-3) + "." + ext;
        frames.push(img);
      }
    }

    function progress() {
      var box = fig.getBoundingClientRect();
      var top = parseFloat(getComputedStyle(stage).top) || 0;
      var travel = box.height - stage.offsetHeight;
      if (travel <= 0) return 0;
      return Math.min(1, Math.max(0, (top - box.top) / travel));
    }

    function draw() {
      queued = false;
      if (!frames.length) return;
      var want = Math.round(progress() * (count - 1));
      // Si el fotograma aún no llegó, usa el más cercano que ya esté cargado.
      for (var d = 0; d < count; d++) {
        var k = ready(frames[want - d]) ? want - d : ready(frames[want + d]) ? want + d : -1;
        if (k >= 0) {
          if (k !== drawn) {
            ctx.clearRect(0, 0, canvas.width, canvas.height);
            ctx.drawImage(frames[k], 0, 0, canvas.width, canvas.height);
            drawn = k;
          }
          return;
        }
      }
    }

    function schedule() {
      if (!queued) {
        queued = true;
        window.requestAnimationFrame(draw);
      }
    }

    function apply() {
      if (reduce.matches) {
        fig.classList.remove("is-live");
        return;
      }
      fig.classList.add("is-live");
      schedule();
    }

    new IntersectionObserver(function (entries) {
      if (entries[0].isIntersecting) load();
    }, { rootMargin: "100% 0px" }).observe(fig);

    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
    if (reduce.addEventListener) reduce.addEventListener("change", apply);
    else if (reduce.addListener) reduce.addListener(apply);
    apply();
  });
})();

// Títulos y textos que aparecen al entrar en pantalla. Solo se esconden los que
// al cargar aún quedan por debajo de lo visible, así que nada parpadea; sin este
// script, o con movimiento reducido, todo se ve desde el principio.
(function () {
  "use strict";
  var els = document.querySelectorAll("[data-reveal]");
  if (!els.length || !("IntersectionObserver" in window)) return;
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  var observer = new IntersectionObserver(
    function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        entry.target.classList.remove("rv-wait");
        entry.target.classList.add("rv-in");
        observer.unobserve(entry.target);
      });
    },
    { rootMargin: "0px 0px -12% 0px" }
  );

  var fold = window.innerHeight * 0.88;
  els.forEach(function (el) {
    if (el.getBoundingClientRect().top < fold) return;
    el.classList.add("rv-wait");
    observer.observe(el);
  });
})();
