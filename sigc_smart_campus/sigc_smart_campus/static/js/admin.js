let data = { issues: [], workers: [], users: [] }, known = null;
const show = views({ overview: () => "Overview", complaints: () => "Complaints",
  workers: () => "Workers", users: () => "Students and staff" });
const sectors = Object.entries(CATALOG.sectors);
const sectorOptions = (selected) => sectors.map(([k, v]) =>
  `<option value="${k}" ${k === selected ? "selected" : ""}>${esc(v.name.en)}</option>`).join("");
const statuses = ["Submitted", "In Progress", "Work Done", "Resolved", "Rejected"];
const isOpen = (i) => !["Resolved", "Rejected"].includes(i.status);

$("#worker-form").sector.innerHTML = `<option value="">Choose</option>${sectorOptions()}`;
$("#f-status").innerHTML = `<option value="">All statuses</option><option value="open">All open</option>` +
  statuses.map((s) => `<option value="${s}">${t("st_" + s)}</option>`).join("");
$("#f-sector").innerHTML = `<option value="">All teams</option>${sectorOptions()}`;
["#f-search", "#f-status", "#f-sector"].forEach((s) => $(s).addEventListener("input", drawIssues));

function drawIssues() {
  const q = $("#f-search").value.trim().toLowerCase(), status = $("#f-status").value, sector = $("#f-sector").value;
  const list = data.issues.filter((i) => (!sector || i.sector === sector)
    && (!status || (status === "open" ? isOpen(i) : i.status === status))
    && (!q || [i.ticket, i.room, i.reporter_name, i.reporter_email, typeName(i), placeName(i), i.description]
      .join(" ").toLowerCase().includes(q)));
  $("#issue-rows").innerHTML = list.length ? list.map((i) => `<tr>
    <td>${esc(i.ticket)}${i.priority === "Urgent" ? '<br><span class="tag urgent">Urgent</span>' : ""}</td>
    <td><strong>${esc(typeName(i))}</strong><br>${esc(placeName(i))}</td>
    <td>${esc(sectorName(i.sector))}</td>
    <td>${esc(i.reporter_name)}${i.supporters ? `<br><small>+${i.supporters} more</small>` : ""}</td>
    <td>${esc(i.worker_name || "Not assigned")}</td>
    <td>${statusTag(i.status)}</td>
    <td><button type="button" class="btn ghost" data-id="${i.id}">Open</button></td></tr>`).join("")
    : `<tr><td colspan="7" class="empty">No complaints to show.</td></tr>`;
}

function drawAll() {
  const list = data.issues, count = (s) => list.filter((i) => i.status === s).length;
  $("#stats").innerHTML = [["All complaints", list.length], ["Waiting to start", count("Submitted")],
    ["In progress", count("In Progress")], ["Waiting for your check", count("Work Done")], ["Resolved", count("Resolved")]]
    .map(([label, n]) => `<div><strong>${n}</strong><span>${label}</span></div>`).join("");
  const totals = sectors.map(([k, v]) => [v.name.en, list.filter((i) => i.sector === k && isOpen(i)).length]);
  const max = Math.max(1, ...totals.map((x) => x[1]));
  $("#by-team").innerHTML = totals.map(([name, n]) =>
    `<div><span>${esc(name)}</span><meter min="0" max="${max}" value="${n}">${n}</meter><strong>${n}</strong></div>`).join("");
  const attention = list.filter((i) => i.status === "Work Done" || (isOpen(i) && (i.priority === "Urgent" || !i.assigned_to)));
  $("#attention").innerHTML = attention.length ? attention.map((i) => `<button type="button" data-id="${i.id}">
    <span><strong>${esc(i.ticket)} ${esc(typeName(i))}</strong><small>${esc(
      i.status === "Work Done" ? "Work done. Check and resolve." : !i.assigned_to ? "No worker for this team yet." : "Urgent complaint.")}</small></span>
    ${statusTag(i.status)}</button>`).join("") : `<p class="empty">Nothing is waiting for you.</p>`;
  drawIssues();
  const toggle = (a) => `<button type="button" class="btn ghost" data-toggle="${a.id}" data-to="${a.active ? 0 : 1}">${a.active ? "Block" : "Unblock"}</button>`;
  const account = (a) => `<span class="tag ${a.active ? "s-Resolved" : "s-Rejected"}">${a.active ? "Active" : "Blocked"}</span>`;
  $("#worker-rows").innerHTML = data.workers.length ? data.workers.map((w) => `<tr>
    <td>${esc(w.name)}<br><small>${esc(w.phone)}</small></td><td>${esc(w.login_id)}</td><td>${esc(sectorName(w.sector))}</td>
    <td>${w.open_jobs}</td><td>${account(w)}</td>
    <td class="actions">${toggle(w)}<button type="button" class="btn ghost" data-reset="${w.id}">Reset password</button></td></tr>`).join("")
    : `<tr><td colspan="6" class="empty">No workers yet. Add one for each team above.</td></tr>`;
  $("#user-rows").innerHTML = data.users.length ? data.users.map((u) => `<tr>
    <td>${esc(u.name)}<br><small>${esc(u.reg_no)}</small></td><td>${esc(u.login_id)}</td><td>${u.role === "staff" ? "Staff" : "Student"}</td>
    <td>${esc(u.department)}</td><td>${u.complaints}</td><td>${account(u)}</td><td>${toggle(u)}</td></tr>`).join("")
    : `<tr><td colspan="7" class="empty">No students or staff have registered yet.</td></tr>`;
}

function openIssue(id) {
  const i = data.issues.find((x) => x.id === id);
  const workers = (sector, selected) => `<option value="">Not assigned</option>` +
    data.workers.filter((w) => w.sector === sector && w.active).map((w) =>
      `<option value="${w.id}" ${w.id === selected ? "selected" : ""}>${esc(w.name)} (${w.open_jobs} open)</option>`).join("");
  openModal(`${issueHead(i)}
    <p class="meta">Raised by ${esc(i.reporter_name)} (${esc(i.reporter_role)}), ${esc(i.reporter_email)} ${esc(i.reporter_phone)}.
    ${i.supporters ? `${i.supporters} more reported the same problem.` : ""}</p>
    ${tracker(i.status)}
    <form id="update-form"><p class="form-error" role="alert" hidden></p>
      <div class="three">
        <label>Status<select name="status">${statuses.map((s) => `<option value="${s}" ${s === i.status ? "selected" : ""}>${t("st_" + s)}</option>`).join("")}</select></label>
        <label>Team<select name="sector">${sectorOptions(i.sector)}</select></label>
        <label>Worker<select name="assigned_to">${workers(i.sector, i.assigned_to)}</select></label>
      </div>
      <label>Note (visible to the person who raised it)<textarea name="note" rows="2" maxlength="500"></textarea></label>
      <button class="btn">Save changes</button>
    </form>${timeline(i)}`);
  const form = $("#update-form");
  form.sector.addEventListener("change", () => {
    const moved = form.sector.value !== i.sector;
    form.assigned_to.innerHTML = moved ? "<option>Assigned automatically</option>" : workers(i.sector, i.assigned_to);
    form.assigned_to.disabled = moved;
  });
  // Send only what the admin changed, so a worker's newer update is not overwritten.
  const before = { status: form.status.value, sector: form.sector.value, assigned_to: form.assigned_to.value };
  onSubmit(form, async (_f, values) => {
    for (const key in before) if (values[key] === before[key]) delete values[key];
    await api(`/api/admin/issues/${id}`, { json: values });
    modal.close();
    toast(`${i.ticket} updated.`, "good");
    refresh();
  });
}

document.addEventListener("click", async (e) => {
  const open = e.target.closest("[data-id]"), toggle = e.target.closest("[data-toggle]"), reset = e.target.closest("[data-reset]");
  if (open) return openIssue(+open.dataset.id);
  try {
    if (toggle) {
      await api(`/api/admin/accounts/${toggle.dataset.toggle}/active`, { json: { active: +toggle.dataset.to } });
      refresh();
    } else if (reset) {
      const id = reset.dataset.reset;
      openModal(`<h2>Reset worker password</h2><form id="reset-form"><p class="form-error" role="alert" hidden></p>
        <label>New temporary password<input name="password" minlength="8" autocomplete="off" required></label>
        <button class="btn">Reset password</button></form>`);
      onSubmit($("#reset-form"), async (_f, values) => {
        await api(`/api/admin/workers/${id}/password`, { json: values });
        modal.close();
        toast("Password reset. Give the worker the new password.", "good");
      });
    }
  } catch (error) { toast(error.message, "bad"); }
});

onSubmit($("#worker-form"), async (form, values) => {
  await api("/api/admin/workers", { json: values });
  form.reset();
  toast("Worker added.", "good");
  refresh();
});

const refresh = live({
  fetch: () => api("/api/admin/overview"),
  render(fresh) {
    data = fresh;
    if (known && data.issues.some((i) => !known.has(i.id))) toast("A new complaint has arrived.", "good");
    known = new Set(data.issues.map((i) => i.id));
    drawAll();
  },
});
