const examples = [["Fan not working", "electrical"], ["No water", "plumbing"], ["Smart panel not working", "it"],
  ["Broken bench", "civil"], ["Garbage not removed", "housekeeping"]];
$("#team-list").innerHTML = Object.entries(CATALOG.sectors).filter(([k]) => k !== "general")
  .map(([k, v]) => `<li data-team="${k}">${esc(v.name.en)}</li>`).join("");
$("#problem-chips").innerHTML = examples.map(([label, team]) =>
  `<button type="button" data-to="${team}">${esc(label)}</button>`).join("");
function pick(button) {
  $$("#problem-chips button").forEach((b) => b.setAttribute("aria-pressed", b === button));
  $$("#team-list li").forEach((li) => li.classList.toggle("on", li.dataset.team === button.dataset.to));
}
$$("#problem-chips button").forEach((b) => b.addEventListener("click", () => pick(b)));
pick($("#problem-chips button"));
