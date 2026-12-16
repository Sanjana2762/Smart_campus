let issues = [], openId = null, known = null;
const form = $("#issue-form"), box = $("#duplicate");
const show = views({ mine: () => "My complaints", new: () => "Raise a complaint" });

const options = (entries, blank) => `<option value="">${blank}</option>` +
  entries.map(([k, label]) => `<option value="${k}">${esc(label)}</option>`).join("");
form.sector.innerHTML = options(Object.entries(CATALOG.sectors).map(([k, v]) => [k, v.name.en]), "Choose");
form.block.innerHTML = options(Object.entries(CATALOG.blocks).map(([k, v]) => [k, v.en]), "Choose");
function fillTypes() {
  const sector = CATALOG.sectors[form.sector.value];
  form.issue_type.innerHTML = options(sector ? Object.entries(sector.types).map(([k, v]) => [k, v.en]) : [],
    sector ? "Choose" : "Choose the kind first");
}
form.sector.addEventListener("change", fillTypes);
fillTypes();

/* Warns about an existing complaint while the form is still being filled. */
let timer, checkNumber = 0;
function checkDuplicate() {
  clearTimeout(timer);
  timer = setTimeout(async () => {
    const mine = ++checkNumber;
    const q = new URLSearchParams({ sector: form.sector.value, issue_type: form.issue_type.value,
      block: form.block.value, room: form.room.value, description: form.description.value });
    try {
      const r = await api(`/api/user/check?${q}`);
      if (mine !== checkNumber) return;
      box.hidden = !r.duplicate;
      if (r.duplicate) box.innerHTML = `<strong>${esc(r.message)}</strong>
        <span>${esc(r.ticket)} is now ${esc(t("st_" + r.status).toLowerCase())}.</span>
        <button type="button" class="btn ghost" id="follow">Follow this complaint</button>`;
    } catch { box.hidden = true; }
  }, 350);
}
["sector", "issue_type", "block", "room", "description"].forEach((n) => {
  form[n].addEventListener("input", checkDuplicate);
  form[n].addEventListener("change", checkDuplicate);
});

let previewUrl;
form.photo.addEventListener("change", () => {
  const file = form.photo.files[0];
  URL.revokeObjectURL(previewUrl);
  $("#preview").hidden = !file;
  if (file) $("#preview").src = previewUrl = URL.createObjectURL(file);
});

async function send() {
  const result = await api("/api/user/issues", { method: "POST", body: new FormData(form) });
  if (result.duplicate) {
    openModal(`<h2>Already raised</h2><p class="duplicate">${esc(result.message)}</p>
      <p>Ticket ${esc(result.ticket)} is ${esc(t("st_" + result.status).toLowerCase())}. It is in your list, so you can follow it.</p>`);
  } else {
    toast(`${result.ticket} raised and sent to ${sectorName(result.sector)}.`, "good");
  }
  form.reset();
  fillTypes();
  box.hidden = true;
  $("#preview").hidden = true;
  show("mine");
  refresh();
}
onSubmit(form, send);
// "Follow" joins the existing complaint; no new one is created.
box.addEventListener("click", async (e) => {
  if (e.target.id !== "follow") return;
  if (form.description.value.trim().length < 5) form.description.value = "Same problem here.";
  try { await send(); } catch (error) { toast(error.message, "bad"); }
});

function detail(i) {
  return `${issueHead(i)}${tracker(i.status)}
    <p class="meta">Sent to ${esc(sectorName(i.sector))}. Worker: ${esc(i.worker_name || "not assigned yet")}.</p>${timeline(i)}`;
}

$("#list").addEventListener("click", (e) => {
  if (e.target.id === "first") return show("new");
  const button = e.target.closest("[data-id]");
  if (!button) return;
  openId = +button.dataset.id;
  openModal(detail(issues.find((i) => i.id === openId)));
});
modal.addEventListener("close", () => (openId = null));

const refresh = live({
  fetch: () => api("/api/user/issues"),
  render(data) {
    issues = data.issues;
    const open = issues.filter((i) => !["Resolved", "Rejected"].includes(i.status));
    $("#stats").innerHTML = [["Open", open.length],
      ["Being worked on", issues.filter((i) => ["In Progress", "Work Done"].includes(i.status)).length],
      ["Resolved", issues.filter((i) => i.status === "Resolved").length]]
      .map(([label, n]) => `<div><strong>${n}</strong><span>${label}</span></div>`).join("");
    $("#list").innerHTML = issues.length ? issues.map((i) => issueCard(i,
      `${i.joined ? '<p class="meta">Raised by someone else. You are following it.</p>' : ""}
       ${tracker(i.status)}<button type="button" class="btn ghost" data-id="${i.id}">View details</button>`)).join("")
      : `<div class="empty"><p>You have not raised any complaints.</p><button type="button" class="btn" id="first">Raise a complaint</button></div>`;
    if (known) issues.forEach((i) => {
      if (known[i.id] && known[i.id] !== i.status) toast(`${i.ticket} is now ${t("st_" + i.status).toLowerCase()}.`, "good");
    });
    known = Object.fromEntries(issues.map((i) => [i.id, i.status]));
    const current = issues.find((i) => i.id === openId);
    if (current) $("#modal-body").innerHTML = detail(current);
  },
});
