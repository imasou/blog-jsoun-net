// @ts-check
// Optional extras. The site works without this file (the toggle and highlights need it).
(() => {
  /**
   * The state of one floating list while it springs back to rest.
   * @typedef {{ side: HTMLElement, track: HTMLElement, timer: number, frame: number,
   *   lastSet: number, goal: number, lastWheel: number }} Spring
   */
  const root = document.documentElement;
  const narrow = matchMedia("(max-width: 64rem)");
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const links = /** @type {HTMLAnchorElement[]} */ ([
    ...document.querySelectorAll(".sections a"),
  ]);
  const sides = /** @type {HTMLElement[]} */ ([
    ...document.querySelectorAll(".side"),
  ]);

  /**
   * @param {EventTarget} element
   * @param {string[]} events
   * @param {EventListener} handler
   */
  function onAll(element, events, handler) {
    events.forEach((name) =>
      element.addEventListener(name, handler, { passive: true }),
    );
  }

  // 1. light/dark toggle (the choice is kept in this browser only)
  // the palace is another site, so its link says which theme to open in
  /** @param {string} theme */
  function tellPalace(theme) {
    const links = /** @type {NodeListOf<HTMLAnchorElement>} */ (
      document.querySelectorAll('a[href^="https://museum.jsoun.net/"]')
    );
    links.forEach((link) => {
      const url = new URL(link.href);
      url.searchParams.set("theme", theme);
      link.href = url.href;
    });
  }

  /**
   * @param {Element} button
   * @param {string} theme
   * @param {boolean} save
   */
  function setTheme(button, theme, save) {
    root.dataset.theme = theme;
    const hint = /** @type {HTMLMetaElement | null} */ (
      document.querySelector('meta[name="color-scheme"]')
    );
    if (hint) hint.content = theme;
    button.setAttribute("aria-pressed", String(theme === "dark"));
    tellPalace(theme);
    if (!save) return;
    try {
      localStorage.setItem("theme", theme);
    } catch (e) {
      // storage can be blocked: the choice then lasts for this page only
    }
  }

  function themeToggle() {
    const button = document.querySelector(".theme");
    if (!button) return;
    const current = () => (root.dataset.theme === "light" ? "light" : "dark");
    setTheme(button, current(), false);
    button.addEventListener("click", () =>
      setTheme(button, current() === "light" ? "dark" : "light", true),
    );
  }

  // 2. floating lists: scroll gently, then spring back to rest after you stop
  /**
   * @param {HTMLElement} side
   * @param {HTMLElement} track
   */
  function restPosition(side, track) {
    const height = side.clientHeight;
    const pad = parseFloat(getComputedStyle(track).paddingTop) || 0;
    const length = track.offsetHeight - 2 * pad;
    const top = Math.max(0.12 * height, (height - length) / 2);
    return Math.max(0, Math.min(side.scrollHeight - height, pad - top));
  }

  /**
   * @param {HTMLElement} side
   * @param {HTMLElement} track
   * @returns {Spring}
   */
  function makeSpring(side, track) {
    return {
      side,
      track,
      timer: 0,
      frame: 0,
      lastSet: -99,
      goal: 0,
      lastWheel: 0,
    };
  }

  /**
   * @param {Spring} list
   * @param {number} value
   */
  function setTop(list, value) {
    list.lastSet = value;
    list.side.scrollTop = value;
  }

  /**
   * @param {Spring} list
   */
  function cancelSpring(list) {
    cancelAnimationFrame(list.frame);
    list.frame = 0;
  }

  /**
   * @param {Spring} list
   */
  function springBack(list) {
    if (narrow.matches || calm.matches) return;
    const target = restPosition(list.side, list.track);
    let position = list.side.scrollTop;
    let speed = 0;
    let last = performance.now();
    const step = (/** @type {number} */ time) => {
      const dt = Math.min(0.032, (time - last) / 1000);
      last = time;
      speed += (-90 * (position - target) - 11 * speed) * dt; // damped spring
      position += speed * dt;
      setTop(list, position);
      if (Math.abs(position - target) < 0.4 && Math.abs(speed) < 3) {
        setTop(list, target);
        list.frame = 0;
        return;
      }
      list.frame = requestAnimationFrame(step);
    };
    cancelSpring(list);
    list.frame = requestAnimationFrame(step);
  }

  /**
   * @param {Spring} list
   */
  function arm(list) {
    clearTimeout(list.timer);
    list.timer = setTimeout(() => springBack(list), 650);
  }

  // wheel events the list can't use any more go to the page, so nothing sticks
  /**
   * @param {Spring} list
   * @param {WheelEvent} event
   */
  function onWheel(list, event) {
    if (narrow.matches || event.ctrlKey || !event.deltaY) return;
    event.preventDefault();
    cancelSpring(list);
    const units = [1, 16, innerHeight];
    const dy = event.deltaY * (units[event.deltaMode] ?? 1);
    const side = list.side;
    const max = side.scrollHeight - side.clientHeight;
    const now = performance.now();
    if (now - list.lastWheel > 250) list.goal = side.scrollTop;
    list.lastWheel = now;
    if ((dy < 0 && list.goal <= 0.5) || (dy > 0 && list.goal >= max - 0.5)) {
      scrollBy({ top: dy, behavior: "instant" });
    } else {
      list.goal = Math.max(0, Math.min(max, list.goal + dy * 0.45));
      const behavior = Math.abs(dy) < 40 ? "instant" : "smooth";
      side.scrollTo({ top: list.goal, behavior });
    }
    arm(list);
  }

  /**
   * @param {HTMLElement} side
   */
  function floatingList(side) {
    const track = /** @type {HTMLElement | null} */ (
      side.querySelector(".track")
    );
    if (!track) return;
    const list = makeSpring(side, track);
    side.addEventListener("wheel", (event) => onWheel(list, event), {
      passive: false,
    });
    side.addEventListener("scroll", () => {
      if (narrow.matches || Math.abs(side.scrollTop - list.lastSet) < 1.5)
        return;
      arm(list);
    });
    onAll(side, ["pointerdown", "touchstart", "keydown"], () => {
      cancelSpring(list);
      clearTimeout(list.timer);
    });
    const settle = () => {
      if (narrow.matches) side.scrollTop = 0;
      else setTop(list, restPosition(side, track));
    };
    settle();
    addEventListener("load", settle);
    addEventListener("resize", settle);
  }

  // 3. highlight the section you are reading in the left list
  let touched = -Infinity;

  // on narrow screens the lists are sideways rows: slide this link into view
  /**
   * @param {HTMLElement} link
   * @param {boolean} [smooth]
   */
  function reveal(link, smooth = true) {
    const row = /** @type {HTMLElement | null} */ (link?.closest(".side"));
    if (!row || !narrow.matches || performance.now() - touched < 1500) return;
    const left = link.offsetLeft - (row.clientWidth - link.offsetWidth) / 2;
    const behavior = smooth && !calm.matches ? "smooth" : "instant";
    row.scrollTo({ left: Math.max(0, left), behavior });
  }

  function readingLine() {
    const bar = /** @type {HTMLElement | null} */ (
      document.querySelector(".bar")
    );
    let top = bar ? bar.offsetHeight : 0;
    // narrow screens: the lists are pinned under the bar, read below them
    if (narrow.matches) sides.forEach((side) => (top += side.offsetHeight));
    return top + (innerHeight - top) * 0.3;
  }

  /**
   * @param {(Element | null)[]} targets
   */
  function currentSection(targets) {
    const height = root.scrollHeight;
    const atEnd =
      height > innerHeight + 8 && innerHeight + scrollY >= height - 4;
    if (atEnd) return links.length - 1;
    const line = readingLine();
    let current = 0;
    targets.forEach((target, i) => {
      if (target && target.getBoundingClientRect().top <= line) current = i;
    });
    return current;
  }

  /**
   * @param {number} current
   */
  function highlight(current) {
    links.forEach((link, i) => {
      if (i === current) link.setAttribute("aria-current", "location");
      else link.removeAttribute("aria-current");
    });
  }

  function scrollSpy() {
    const targets = links.map((link) =>
      document.getElementById(decodeURIComponent(link.hash.slice(1))),
    );
    let queued = false;
    let shown = -1;
    const spy = () => {
      queued = false;
      if (!links.length) return;
      const current = currentSection(targets);
      highlight(current);
      if (current !== shown) {
        shown = current;
        reveal(links[current]);
      }
    };
    const queue = () => {
      if (queued) return;
      queued = true;
      requestAnimationFrame(spy);
    };
    addEventListener("scroll", queue, { passive: true });
    addEventListener("resize", queue);
    addEventListener("load", queue);
    document.addEventListener("toggle", queue, true); // sections open or close
    spy();
  }

  function trackRows() {
    sides.forEach((row) =>
      onAll(row, ["touchstart", "pointerdown", "wheel"], () => {
        touched = performance.now();
      }),
    );
    addEventListener("load", () => {
      const here = /** @type {HTMLElement | null} */ (
        document.querySelector(".pages a[aria-current]")
      );
      if (here) reveal(here, false); // the page you are on, in the page row
    });
  }

  // 3b. narrow screens: the rows slide away scrolling down and return going up
  function hidingRows() {
    let lastY = scrollY;
    let run = 0;
    let hold = 0;
    const away = (/** @type {boolean} */ on) =>
      root.classList.toggle("rows-away", on);
    const keep = () => {
      hold = performance.now() + 1500; // e.g. after tapping a link
      run = 0;
      away(false);
    };
    const onScroll = () => {
      const y = Math.max(0, scrollY);
      const dy = y - lastY;
      lastY = y;
      if (!narrow.matches || y < 100 || performance.now() < hold) {
        run = 0;
        away(false);
      } else if (dy > 0) {
        run = run > 0 ? run + dy : dy;
        if (run > 12) away(true);
      } else if (dy < 0) {
        run = run < 0 ? run + dy : dy;
        if (run < -6) away(false);
      }
    };
    addEventListener("scroll", onScroll, { passive: true });
    sides.forEach((row) => {
      row.addEventListener("click", keep);
      row.addEventListener("focusin", () => away(false)); // for keyboards
    });
    addEventListener("hashchange", keep);
    narrow.addEventListener("change", () => away(false));
  }

  // 4. jumping to a collapsed section from the left list opens it
  /**
   * @param {string} id
   */
  function openFor(id) {
    let element = id ? document.getElementById(decodeURIComponent(id)) : null;
    for (; element; element = element.parentElement)
      if (element instanceof HTMLDetailsElement) element.open = true;
  }

  function openSections() {
    links.forEach((link) =>
      link.addEventListener("click", () => openFor(link.hash.slice(1))),
    );
    addEventListener("hashchange", () => openFor(location.hash.slice(1)));
    openFor(location.hash.slice(1));
  }

  // 5. fade out before moving to another page of this site (fade-in is CSS)
  const pageName = (/** @type {string} */ path) =>
    path
      .replace(/index\.html?$/, "")
      .replace(/\.html?$/, "")
      .replace(/\/$/, "") || "/";

  /**
   * @param {MouseEvent} event
   */
  function isPlainClick(event) {
    const modified =
      event.metaKey || event.ctrlKey || event.shiftKey || event.altKey;
    return !event.defaultPrevented && event.button === 0 && !modified;
  }

  /**
   * @param {HTMLAnchorElement} link
   */
  function leadsToAnotherPage(link) {
    if (link.target && link.target !== "_self") return false;
    if (link.hasAttribute("download")) return false;
    const url = new URL(link.href, location.href);
    if (url.protocol !== location.protocol || url.host !== location.host)
      return false;
    const path = url.pathname;
    const isPage = /\.html?$/.test(path) || !/\.[a-z0-9]+$/i.test(path);
    return isPage && pageName(path) !== pageName(location.pathname);
  }

  function pageFade() {
    if (calm.matches) return;
    document.addEventListener("click", (event) => {
      const link = /** @type {HTMLAnchorElement | null} */ (
        /** @type {Element | null} */ (event.target)?.closest("a[href]")
      );
      if (!link || !isPlainClick(event) || !leadsToAnotherPage(link)) return;
      event.preventDefault();
      root.classList.add("leaving");
      setTimeout(() => {
        location.href = link.href;
      }, 160);
    });
    addEventListener("pageshow", (event) => {
      if (event.persisted) root.classList.remove("leaving");
    });
  }

  themeToggle();
  sides.forEach(floatingList);
  scrollSpy();
  trackRows();
  hidingRows();
  openSections();
  pageFade();
})();
