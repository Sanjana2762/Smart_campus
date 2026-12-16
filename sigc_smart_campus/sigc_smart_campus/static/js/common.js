let LANG = "en";
const $ = (s, root = document) => root.querySelector(s);
const $$ = (s, root = document) => [...root.querySelectorAll(s)];
const t = (key) => STRINGS[LANG][key] || STRINGS.en[key] || key;
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const when = (iso) => new Date(iso).toLocaleString(LANG === "ta" ? "ta-IN" : "en-IN",
  { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
const sectorName = (s) => CATALOG.sectors[s].name[LANG];
const typeName = (i) => CATALOG.sectors[i.sector].types[i.issue_type][LANG];
const placeName = (i) => `${CATALOG.blocks[i.block]?.[LANG] || i.block}, ${t("room")} ${i.room}`;
const statusTag = (s) => `<span class="tag s-${s.replace(" ", "-")}">${esc(t("st_" + s))}</span>`;

async function api(url, options = {}) {
  const headers = { "X-CSRF-Token": $('meta[name="csrf"]').content };
  if (options.json) {
    headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(options.json);
    options.method = "POST";
  }
  let response, data;
  try {
    response = await fetch(url, { ...options, headers });
    data = await response.json();
  } catch {
    throw new Error(STRINGS[LANG].err_network || "Cannot reach the server. Check your connection and try again.");
  }
  if (!response.ok) {
    if (data.code === "login" || data.code === "must_change") location.reload();
    throw new Error((LANG !== "en" && STRINGS[LANG]["err_" + data.code]) || data.error);
  }
  return data;
}

function toast(message, kind = "") {
  const box = document.createElement("div");
  box.className = `toast ${kind}`;
  box.textContent = message;
  $("#toasts").append(box);
  setTimeout(() => box.remove(), 5000);
}

/* Submits a form once, showing any error inside it. */
function onSubmit(form, handler) {
  if (!form) return;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const error = $(".form-error", form), button = event.submitter || $("button.btn", form);
    if (error) error.hidden = true;
    button.disabled = true;
    try { await handler(form, Object.fromEntries(new FormData(form))); }
    catch (e) {
      if (!error) return toast(e.message, "bad");
      error.textContent = e.message;
      error.hidden = false;
      error.scrollIntoView({ block: "nearest" });
    } finally { button.disabled = false; }
  });
}

/* Complaint's route from raised to resolved */
function tracker(status) {
  if (status === "Rejected") return `<p class="rejected">${esc(t("st_Rejected"))}</p>`;
  const steps = ["Submitted", "In Progress", "Work Done", "Resolved"], at = steps.indexOf(status);
  return `<ol class="tracker">${steps.map((s, n) =>
    `<li class="${n <= at ? "on" : ""}${n === at ? " now" : ""}"><span>${esc(t("st_" + s))}</span></li>`).join("")}</ol>`;
}

const timeline = (issue) => `<h3>${esc(t("progress"))}</h3><ul class="timeline">${issue.history.map((h) => `
  <li><strong>${esc(h.event === "status" ? t("st_" + h.status) : t("ev_" + h.event))}</strong>
  <time>${esc(when(h.created_at))}${h.actor ? ", " + esc(h.actor) : ""}</time>
  ${h.note ? `<p>${esc(h.note)}</p>` : ""}</li>`).join("")}</ul>`;

const issueHead = (i) => `
  <p class="ticket">${esc(i.ticket)} ${i.priority === "Urgent" ? `<span class="tag urgent">${esc(t("urgent"))}</span>` : ""}</p>
  <h2>${esc(typeName(i))}</h2>
  <p class="place">${esc(placeName(i))}</p>
  <a href="${esc(i.image_url)}" target="_blank" rel="noopener"><img class="photo" src="${esc(i.image_url)}" alt=""></a>
  <p class="desc">${esc(i.description)}</p>`;

const issueCard = (i, extra = "") => `
  <article class="card ${i.priority === "Urgent" ? "is-urgent" : ""}">
    <img src="${esc(i.image_url)}" alt="" loading="lazy">
    <div>
      <p class="ticket">${esc(i.ticket)} ${statusTag(i.status)} ${i.priority === "Urgent" ? `<span class="tag urgent">${esc(t("urgent"))}</span>` : ""}</p>
      <h3>${esc(typeName(i))}</h3>
      <p class="place">${esc(sectorName(i.sector))}<br>${esc(placeName(i))}</p>
      ${extra}
    </div>
  </article>`;

const modal = $("#modal");
function openModal(html) {
  $("#modal-body").innerHTML = html;
  if (!modal.open) modal.showModal();
}

/* Re-reads data from the server every few seconds so screens stay current. */
function live(load, seconds = 4) {
  let last = "", busy = false;
  const run = async (force) => {
    if (busy && !force) return;
    busy = true;
    try {
      const data = await load.fetch();
      const snapshot = JSON.stringify(data);
      if (force || snapshot !== last) { last = snapshot; load.render(data); }
      $("#live").classList.remove("off");
      $("#live span").textContent = t("live");
    } catch {
      $("#live").classList.add("off");
      $("#live span").textContent = t("offline");
    }
    busy = false;
  };
  run(true);
  setInterval(() => { if (!document.hidden) run(false); }, seconds * 1000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) run(false); });
  return () => run(true);
}

function views(titles, onChange) {
  const show = (name) => {
    if (!titles[name]) name = Object.keys(titles)[0];
    $$("[data-view]").forEach((b) => b.setAttribute("aria-current", b.dataset.view === name ? "page" : "false"));
    $$("[data-panel]").forEach((p) => (p.hidden = p.dataset.panel !== name));
    $("#view-title").textContent = titles[name]();
    history.replaceState(null, "", "#" + name);
    onChange?.(name);
  };
  $$("[data-view]").forEach((b) => b.addEventListener("click", () => show(b.dataset.view)));
  show(location.hash.slice(1));
  return show;
}

function applyLanguage(lang) {
  LANG = lang === "ta" ? "ta" : "en";
  document.documentElement.lang = LANG;
  $$("[data-i18n]").forEach((el) => (el.textContent = t(el.dataset.i18n)));
  $$("[data-lang]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.lang === LANG));
}

$$("dialog .close").forEach((b) => b.addEventListener("click", () => b.closest("dialog").close()));
$("#password-btn")?.addEventListener("click", () => $("#password-modal").showModal());
$("#logout-btn")?.addEventListener("click", async () => {
  const portal = $("#password-form").dataset.portal;
  location.href = (await api(`/api/${portal}/logout`, { method: "POST" })).next;
});
onSubmit($("#password-modal #password-form"), async (form, data) => {
  await api(`/api/${form.dataset.portal}/password`, { json: data });
  form.reset();
  $("#password-modal").close();
  toast(t("password_saved"), "good");
});
