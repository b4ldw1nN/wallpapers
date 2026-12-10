let allItems = [];
let filtered = [];
let activeCat = "all";
let activeRes = "all";
let query = "";
let currentIdx = -1;

const grid = document.getElementById("grid");
const emptyEl = document.getElementById("empty");
const countBadge = document.getElementById("count-badge");
const searchEl = document.getElementById("search");
const lightbox = document.getElementById("lightbox");
const lbImg = document.getElementById("lb-img");
const lbName = document.getElementById("lb-name");
const lbDims = document.getElementById("lb-dims");
const lbSize = document.getElementById("lb-size");
const lbCat = document.getElementById("lb-cat");
const lbTags = document.getElementById("lb-tags");
const lbSwatch = document.getElementById("lb-swatch");
const lbRaw = document.getElementById("lb-raw");
const lbDl = document.getElementById("lb-dl");

function fmtSize(bytes) {
  const mb = bytes / (1024 * 1024);
  return mb >= 1 ? `${mb.toFixed(1)} MB` : `${Math.round(bytes / 1024)} KB`;
}

function matchesRes(item) {
  if (activeRes === "all") return true;
  if (activeRes === "4k") return item.width >= 3840 || item.height >= 2160;
  return item.aspect === activeRes;
}

function applyFilters() {
  const q = query.trim().toLowerCase();
  filtered = allItems.filter((item) => {
    if (activeCat !== "all" && item.category !== activeCat) return false;
    if (!matchesRes(item)) return false;
    if (q) {
      const inName = item.name.toLowerCase().includes(q);
      const inCat = item.category.toLowerCase().includes(q);
      const inTags = (item.tags || []).some((t) => t.toLowerCase().includes(q));
      if (!inName && !inCat && !inTags) return false;
    }
    return true;
  });
  render();
}

function render() {
  countBadge.textContent = filtered.length;
  grid.innerHTML = "";
  emptyEl.classList.toggle("hidden", filtered.length > 0);

  const frag = document.createDocumentFragment();
  filtered.forEach((item, idx) => {
    const card = document.createElement("div");
    card.className = "card";
    card.style.backgroundColor = item.color;
    card.innerHTML = `
      <img src="${item.thumb}" alt="${item.name}" loading="lazy" width="${item.width}" height="${item.height}" />
      <div class="card-overlay">
        <span class="card-res">${item.width}×${item.height} · ${fmtSize(item.size)}</span>
        <span class="card-cat">${item.category}</span>
      </div>
    `;
    card.addEventListener("click", () => openLightbox(idx));
    frag.appendChild(card);
  });
  grid.appendChild(frag);
}

function openLightbox(idx) {
  if (idx < 0 || idx >= filtered.length) return;
  currentIdx = idx;
  const item = filtered[idx];
  lbImg.src = item.thumb;
  lbImg.src = item.file;
  lbImg.alt = item.name;
  lbName.textContent = item.name;
  lbDims.textContent = `${item.width}×${item.height}`;
  lbSize.textContent = fmtSize(item.size);
  lbCat.textContent = item.category;
  lbTags.innerHTML = "";
  (item.tags || []).slice(0, 8).forEach((t) => {
    const b = document.createElement("button");
    b.className = "lb-tag";
    b.textContent = `#${t}`;
    b.addEventListener("click", () => {
      query = t;
      searchEl.value = t;
      closeLightbox();
      applyFilters();
    });
    lbTags.appendChild(b);
  });
  lbSwatch.style.backgroundColor = item.color;
  lbRaw.href = item.file;
  lbDl.href = item.file;
  lbDl.setAttribute("download", item.file.split("/").pop());
  lightbox.classList.remove("hidden");
}

function closeLightbox() {
  lightbox.classList.add("hidden");
  lbImg.src = "";
  currentIdx = -1;
}

document.querySelectorAll("#cat-filters .tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("#cat-filters .tab").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    activeCat = btn.dataset.cat;
    applyFilters();
  });
});

document.querySelectorAll("#res-filters .tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("#res-filters .tab").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    activeRes = btn.dataset.res;
    applyFilters();
  });
});

searchEl.addEventListener("input", (e) => {
  query = e.target.value;
  applyFilters();
});

document.getElementById("shuffle-btn").addEventListener("click", () => {
  for (let i = allItems.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [allItems[i], allItems[j]] = [allItems[j], allItems[i]];
  }
  applyFilters();
});

document.getElementById("lb-close").addEventListener("click", closeLightbox);
document.getElementById("lb-prev").addEventListener("click", () => openLightbox((currentIdx - 1 + filtered.length) % filtered.length));
document.getElementById("lb-next").addEventListener("click", () => openLightbox((currentIdx + 1) % filtered.length));
lightbox.addEventListener("click", (e) => {
  if (e.target === lightbox || e.target.classList.contains("lb-stage")) closeLightbox();
});

document.addEventListener("keydown", (e) => {
  if (e.key === "/" && document.activeElement !== searchEl && lightbox.classList.contains("hidden")) {
    e.preventDefault();
    searchEl.focus();
    return;
  }
  if (lightbox.classList.contains("hidden")) return;
  if (e.key === "Escape") closeLightbox();
  if (e.key === "ArrowLeft") openLightbox((currentIdx - 1 + filtered.length) % filtered.length);
  if (e.key === "ArrowRight") openLightbox((currentIdx + 1) % filtered.length);
});

fetch("manifest.json")
  .then((r) => r.json())
  .then((data) => {
    allItems = data.items || [];
    applyFilters();
  });
