let issues = [], me = 0, tab = "new", openId = null, seen = null;
const groups = { new: ["Submitted"], progress: ["In Progress"], done: ["Work Done", "Resolved", "Rejected"] };
applyLanguage($("#list").dataset.langSaved);

function draw() {
  $("#team-name").textContent = sectorName($("#team-name").dataset.sector);
  const list = issues.filter((i) => groups[tab].includes(i.status))
    .sort((a, b) => (b.priority === "Urgent") - (a.priority === "Urgent") || a.id - b.id);
  if (tab === "done") list.reverse();
  Object.keys(groups).forEach((name) => {
    const n = issues.filter((i) => groups[name].includes(i.status)).length;
    $(`[data-view="${name}"]`).textContent = `${t("tab_" + name)} (${n})`;
  });
  $("#list").innerHTML = list.length ? list.map((i) => issueCard(i, `
    <p class="meta">${esc(t("assigned"))}: ${esc(i.assigned_to === me ? t("you") : i.worker_name || t("nobody"))}
    ${i.supporters ? `<br>${i.supporters + 1} ${esc(t("people"))}` : ""}</p>
    <p class="actions">
      ${i.status === "Submitted" ? `<button type="button" class="btn gold" data-start="${i.id}">${esc(t("start_work"))}</button>` : ""}
      ${i.status === "In Progress" ? `<button type="button" class="btn gold" data-id="${i.id}">${esc(t("mark_done"))}</button>` : ""}
      <button type="button" class="btn ghost" data-id="${i.id}">${esc(t("view"))}</button>
    </p>`)).join("") : `<div class="empty"><p>${esc(t("empty_" + tab))}</p></div>`;
}

const show = views({ new: () => t("tab_new"), progress: () => t("tab_progress"), done: () => t("tab_done") },
  (name) => { tab = name; draw(); });

function openIssue(id) {
  openId = id;
  const i = issues.find((x) => x.id === id);
  openModal(`${issueHead(i)}
    <p class="meta">${esc(t("reported_by"))}: ${esc(i.reporter_name)}${i.reporter_phone ? ` (${esc(t("phone"))} ${esc(i.reporter_phone)})` : ""}</p>
    ${tracker(i.status)}
    ${i.status === "In Progress" ? `<form id="done-form"><p class="form-error" role="alert" hidden></p>
      <label>${esc(t("what_fixed"))}<textarea name="note" rows="2" maxlength="500" required></textarea></label>
      <button class="btn gold">${esc(t("send_done"))}</button></form>` : ""}
    ${timeline(i)}`);
  onSubmit($("#done-form"), async (_form, data) => {
    await api(`/api/worker/issues/${id}`, { json: { status: "Work Done", note: data.note } });
    modal.close();
    toast(t("sent_done"), "good");
    refresh();
  });
}

$("#list").addEventListener("click", async (e) => {
  const start = e.target.closest("[data-start]"), view = e.target.closest("[data-id]");
  if (view) return openIssue(+view.dataset.id);
  if (!start) return;
  start.disabled = true;
  try {
    await api(`/api/worker/issues/${start.dataset.start}`, { json: { status: "In Progress" } });
    toast(t("started"), "good");
  } catch (error) { toast(error.message, "bad"); }
  refresh();
});
modal.addEventListener("close", () => (openId = null));

const refresh = live({
  fetch: () => api("/api/worker/issues"),
  render(data) {
    issues = data.issues;
    me = data.me;
    if (seen && issues.some((i) => !seen.has(i.id))) toast(t("new_job"), "good");
    seen = new Set(issues.map((i) => i.id));
    draw();
  },
});

$$("[data-lang]").forEach((b) => b.addEventListener("click", async () => {
  applyLanguage(b.dataset.lang);
  try { localStorage.setItem("sigc-lang", LANG); } catch { /* not saved */ }
  show(tab);
  if (openId && modal.open) openIssue(openId);
  try { await api("/api/worker/language", { json: { lang: LANG } }); } catch (error) { toast(error.message, "bad"); }
}));
