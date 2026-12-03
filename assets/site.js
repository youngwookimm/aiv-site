"use strict";

const header = document.querySelector(".site-header");
const panel = document.querySelector(".gnb-panel");
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)");

/* Header: transparent over the home hero, solid once the page scrolls. */
if (header && !header.classList.contains("is-static")) {
  const updateSolid = () => header.classList.toggle("is-solid", window.scrollY > 12);
  updateSolid();
  addEventListener("scroll", updateSolid, { passive: true });
}

/* Mega menu: hovering or focusing a top item opens its sub menu. */
const items = [...document.querySelectorAll(".gnb-item")];
let closeTimer;
function openItem(item) {
  clearTimeout(closeTimer);
  items.forEach((other) => other.classList.toggle("is-active", other === item));
  const sub = item.querySelector(".gnb-sub");
  if (!sub) {
    closeMenu();
    item.classList.add("is-active");
    return;
  }
  header.classList.add("is-open");
  panel.style.setProperty("--panel-h", sub.offsetHeight + "px");
}
function closeMenu() {
  header.classList.remove("is-open");
  items.forEach((item) => item.classList.remove("is-active"));
  panel.style.setProperty("--panel-h", "0px");
}
items.forEach((item) => {
  item.addEventListener("mouseenter", () => openItem(item));
  item.addEventListener("focusin", () => openItem(item));
});
if (header) {
  header.addEventListener("mouseleave", () => {
    closeTimer = setTimeout(closeMenu, 120);
  });
  header.addEventListener("focusout", (event) => {
    if (!header.contains(event.relatedTarget)) closeMenu();
  });
}
addEventListener("keydown", (event) => {
  if (event.key === "Escape" && header && header.classList.contains("is-open")) {
    const active = document.querySelector(".gnb-item.is-active .gnb-link");
    closeMenu();
    if (active) active.focus();
  }
});

/* Mobile menu */
const toggle = document.querySelector(".menu-toggle");
const mobileMenu = document.getElementById("mobile-menu");
function setMobile(open) {
  toggle.setAttribute("aria-expanded", String(open));
  toggle.setAttribute("aria-label", open ? "메뉴 닫기" : "메뉴 열기");
  mobileMenu.hidden = !open;
  document.body.classList.toggle("menu-open", open);
  header.classList.toggle("is-open", open);
}
if (toggle && mobileMenu) {
  toggle.addEventListener("click", () => setMobile(toggle.getAttribute("aria-expanded") !== "true"));
  mobileMenu.addEventListener("click", (event) => {
    if (event.target.closest("a")) setMobile(false);
  });
  addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !mobileMenu.hidden) {
      setMobile(false);
      toggle.focus();
    }
  });
  matchMedia("(min-width: 56.01rem)").addEventListener("change", (event) => {
    if (event.matches) setMobile(false);
  });
}

/* Hero slider */
const hero = document.querySelector(".hero");
if (hero) {
  const slides = [...hero.querySelectorAll(".hero-slide")];
  const dots = [...hero.querySelectorAll(".hero-dot")];
  const pause = hero.querySelector(".hero-pause");
  const duration = 6500;
  let index = 0;
  let timer;
  let paused = false;
  hero.style.setProperty("--slide-ms", duration + "ms");

  const show = (next) => {
    index = (next + slides.length) % slides.length;
    slides.forEach((slide, number) => {
      slide.classList.toggle("is-active", number === index);
      slide.setAttribute("aria-hidden", String(number !== index));
    });
    dots.forEach((dot, number) => {
      dot.classList.remove("is-active");
      dot.classList.toggle("is-done", number < index);
      dot.removeAttribute("aria-current");
    });
    void dots[index].offsetWidth;
    dots[index].classList.add("is-active");
    dots[index].setAttribute("aria-current", "true");
    const image = slides[index].querySelector("img");
    if (image.loading === "lazy") image.loading = "eager";
    const upcoming = slides[(index + 1) % slides.length].querySelector("img");
    if (upcoming.loading === "lazy") upcoming.loading = "eager";
    schedule();
  };
  const schedule = () => {
    clearTimeout(timer);
    if (!paused) timer = setTimeout(() => show(index + 1), duration);
  };
  const setPaused = (value) => {
    paused = value;
    hero.classList.toggle("is-paused", paused);
    pause.setAttribute("aria-pressed", String(paused));
    pause.setAttribute("aria-label", paused ? "자동 넘김 다시 시작" : "자동 넘김 멈추기");
    if (paused) clearTimeout(timer);
    else show(index);
  };
  dots.forEach((dot) => dot.addEventListener("click", () => show(Number(dot.dataset.go))));
  pause.addEventListener("click", () => setPaused(!paused));
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) clearTimeout(timer);
    else if (!paused) schedule();
  });
  let startX = null;
  hero.addEventListener("touchstart", (event) => { startX = event.touches[0].clientX; }, { passive: true });
  hero.addEventListener("touchend", (event) => {
    if (startX === null) return;
    const delta = event.changedTouches[0].clientX - startX;
    if (Math.abs(delta) > 48) show(index + (delta < 0 ? 1 : -1));
    startX = null;
  });
  if (reduceMotion.matches) setPaused(true);
  else show(0);
}

/* Year filter on the activity board */
document.querySelectorAll(".segmented[data-filter]").forEach((group) => {
  const list = document.getElementById(group.dataset.filter);
  const buttons = [...group.querySelectorAll("button")];
  group.hidden = false;
  buttons.forEach((button) => {
    button.addEventListener("click", () => {
      buttons.forEach((other) => other.setAttribute("aria-pressed", String(other === button)));
      list.querySelectorAll("[data-year]").forEach((card) => {
        card.hidden = button.dataset.value !== "all" && card.dataset.year !== button.dataset.value;
      });
    });
  });
});

/* Lightbox for photo galleries */
const tiles = [...document.querySelectorAll("a[data-gallery]")];
if (tiles.length) {
  const box = document.createElement("dialog");
  box.className = "lightbox";
  box.setAttribute("aria-label", "사진 크게 보기");
  box.innerHTML =
    '<img alt="">' +
    '<button type="button" class="lb-btn lb-close" aria-label="닫기"><svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M6 6l12 12M18 6 6 18"/></svg></button>' +
    '<button type="button" class="lb-btn lb-prev" aria-label="이전 사진"><svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M15 5l-7 7 7 7"/></svg></button>' +
    '<button type="button" class="lb-btn lb-next" aria-label="다음 사진"><svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 5l7 7-7 7"/></svg></button>' +
    '<p class="lb-count" aria-live="polite"></p>';
  document.body.append(box);
  const picture = box.querySelector("img");
  const count = box.querySelector(".lb-count");
  let group = [];
  let current = 0;
  let opener = null;

  const render = () => {
    const tile = group[current];
    picture.src = tile.getAttribute("href");
    picture.alt = tile.querySelector("img")?.alt || "";
    count.textContent = `${current + 1} / ${group.length}`;
    const single = group.length < 2;
    box.querySelector(".lb-prev").hidden = single;
    box.querySelector(".lb-next").hidden = single;
    [group[current + 1], group[current - 1]].forEach((next) => {
      if (next) new Image().src = next.getAttribute("href");
    });
  };
  const step = (delta) => {
    current = (current + delta + group.length) % group.length;
    render();
  };
  tiles.forEach((tile) => {
    tile.addEventListener("click", (event) => {
      if (event.metaKey || event.ctrlKey || event.shiftKey) return;
      event.preventDefault();
      const scope = tile.closest(".gallery, .slides, .recruit-layout") || document;
      group = [...scope.querySelectorAll(`a[data-gallery="${tile.dataset.gallery}"]`)];
      current = group.indexOf(tile);
      opener = tile;
      render();
      box.showModal();
    });
  });
  box.querySelector(".lb-close").addEventListener("click", () => box.close());
  box.querySelector(".lb-prev").addEventListener("click", () => step(-1));
  box.querySelector(".lb-next").addEventListener("click", () => step(1));
  box.addEventListener("click", (event) => {
    if (event.target === box) box.close();
  });
  box.addEventListener("keydown", (event) => {
    if (event.key === "ArrowLeft") step(-1);
    if (event.key === "ArrowRight") step(1);
  });
  box.addEventListener("close", () => {
    picture.removeAttribute("src");
    if (opener) opener.focus();
  });
  let swipeX = null;
  box.addEventListener("touchstart", (event) => { swipeX = event.touches[0].clientX; }, { passive: true });
  box.addEventListener("touchend", (event) => {
    if (swipeX === null) return;
    const delta = event.changedTouches[0].clientX - swipeX;
    if (Math.abs(delta) > 48 && group.length > 1) step(delta < 0 ? 1 : -1);
    swipeX = null;
  });
}

/* Profile dialogs */
document.querySelectorAll("[data-dialog]").forEach((button) => {
  const dialog = document.getElementById(button.dataset.dialog);
  button.addEventListener("click", () => dialog.showModal());
  dialog.addEventListener("close", () => button.focus());
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();
  });
});

/* Copy post link */
document.querySelectorAll("[data-copy]").forEach((button) => {
  const label = button.querySelector("span");
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(location.href);
      label.textContent = "복사했습니다";
    } catch {
      label.textContent = "주소창에서 복사해 주세요";
    }
    button.classList.add("is-done");
    setTimeout(() => { label.textContent = "링크 복사"; button.classList.remove("is-done"); }, 2200);
  });
});

/* Sub menu tabs: keep the current tab visible when the track scrolls sideways. */
document.querySelectorAll(".tabs-track, .segmented").forEach((track) => {
  const current = track.querySelector("[aria-current]");
  if (!current || track.scrollWidth <= track.clientWidth) return;
  const box = track.getBoundingClientRect(), tab = current.getBoundingClientRect();
  track.scrollLeft += tab.left - box.left - (box.width - tab.width) / 2;
});

/* Table of contents highlight */
const tocLinks = [...document.querySelectorAll(".post-toc a")];
if (tocLinks.length && "IntersectionObserver" in window) {
  const map = new Map(tocLinks.map((anchor) => [anchor.getAttribute("href").slice(1), anchor]));
  const observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      tocLinks.forEach((anchor) => anchor.classList.remove("is-current"));
      map.get(entry.target.id)?.classList.add("is-current");
    });
  }, { rootMargin: "-20% 0px -70% 0px" });
  map.forEach((_, id) => observer.observe(document.getElementById(id)));
}

/* Dates in Korea time */
const krDate = Object.fromEntries(
  new Intl.DateTimeFormat("ko-KR", { timeZone: "Asia/Seoul", year: "numeric", month: "2-digit", day: "2-digit" })
    .formatToParts(new Date())
    .map(({ type, value }) => [type, value]),
);
const today = [krDate.year, krDate.month, krDate.day].join("-");

const apply = document.querySelector("#apply");
if (apply && apply.dataset.start <= today && today <= apply.dataset.end) apply.hidden = false;
const status = document.querySelector(".recruit-status");
if (status) {
  const end = status.dataset.end;
  const endLabel = Number(end.slice(5, 7)) + "월 " + Number(end.slice(8, 10)) + "일";
  if (today < status.dataset.start) status.textContent = "접수 예정 · " + status.textContent;
  else if (today <= end) {
    status.classList.add("is-open");
    status.textContent = "접수 중 · " + endLabel + " 마감";
  } else status.textContent = "모집 마감";
}
const nextRecruit = document.querySelector(".next-recruit");
if (nextRecruit && today <= nextRecruit.dataset.end) nextRecruit.hidden = true;

/* Calendar */
const schedule = document.querySelector("#events");
if (schedule) {
  const events = JSON.parse(schedule.textContent).sort((first, second) => first.date.localeCompare(second.date));
  const title = document.querySelector("#month");
  const caption = document.querySelector("#month-caption");
  const dates = document.querySelector("#month-days");
  const listing = document.querySelector("#month-events");
  const noEvents = document.querySelector("#month-empty");
  const month = new Date(Number(krDate.year), Number(krDate.month) - 1, 1);

  const renderCalendar = () => {
    const year = month.getFullYear();
    const index = month.getMonth();
    const endOfMonth = new Date(year, index + 1, 0).getDate();
    const monthKey = [year, String(index + 1).padStart(2, "0")].join("-");
    const keyForDay = (day) => [monthKey, String(day).padStart(2, "0")].join("-");
    const first = keyForDay(1);
    const last = keyForDay(endOfMonth);
    const found = events.filter((event) => event.date <= last && (event.end || event.date) >= first);
    title.textContent = `${year}년 ${index + 1}월`;
    caption.textContent = title.textContent + " 활동 일정";
    dates.replaceChildren();
    listing.replaceChildren();
    const offset = month.getDay();
    const weeks = Math.ceil((offset + endOfMonth) / 7);
    for (let week = 0; week < weeks; week += 1) {
      const row = dates.insertRow();
      for (let column = 0; column < 7; column += 1) {
        const day = week * 7 + column - offset + 1;
        const cell = row.insertCell();
        if (day < 1 || day > endOfMonth) continue;
        const key = keyForDay(day);
        cell.textContent = day;
        if (key === today) cell.setAttribute("aria-current", "date");
        if (found.some((event) => event.date <= key && key <= (event.end || event.date))) {
          cell.classList.add("has-event");
          cell.setAttribute("aria-label", day + "일, 일정 있음");
        }
      }
    }
    found.forEach((event) => {
      const entry = document.createElement("li");
      const when = document.createElement("span");
      when.className = "when";
      when.textContent = event.date.replaceAll("-", ".") + (event.end && event.end !== event.date ? " ~ " + event.end.slice(5).replace("-", ".") : "");
      const detail = document.createElement(event.url ? "a" : "span");
      if (event.url) detail.href = event.url;
      detail.textContent = event.title;
      entry.append(when, detail);
      listing.append(entry);
    });
    noEvents.hidden = found.length > 0;
  };
  document.querySelector("#prev").addEventListener("click", () => { month.setMonth(month.getMonth() - 1); renderCalendar(); });
  document.querySelector("#next").addEventListener("click", () => { month.setMonth(month.getMonth() + 1); renderCalendar(); });
  renderCalendar();
  document.querySelector(".calendar").hidden = false;
}
