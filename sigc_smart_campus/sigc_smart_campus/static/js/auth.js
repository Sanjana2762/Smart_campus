const portalForm = $("#login-form") || $("#password-form");
const isWorker = portalForm?.dataset.portal === "worker";
if (isWorker) {
  const read = () => { try { return localStorage.getItem("sigc-lang"); } catch { return null; } };
  applyLanguage(read() || "en");
  $$("[data-lang]").forEach((b) => b.addEventListener("click", () => {
    try { localStorage.setItem("sigc-lang", b.dataset.lang); } catch { /* not saved */ }
    applyLanguage(b.dataset.lang);
    $(".form-error").hidden = true;
  }));
}

onSubmit($("#login-form"), async (form, data) => {
  if (isWorker) data.lang = LANG;
  location.href = (await api(`/api/login/${form.dataset.portal}`, { json: data })).next;
});

onSubmit($("#password-form"), async (form, data) => {
  location.href = (await api(`/api/${form.dataset.portal}/password`, { json: data })).next;
});

function showStep(from, to, email, demo) {
  from.hidden = true;
  to.hidden = false;
  to.dataset.email = email;
  $(".notice", to).textContent = demo
    ? "Demo mode: email is not set up, so the code is shown in the terminal where the server is running."
    : `If ${email} can receive a code, it has been sent. It is valid for 10 minutes.`;
  $("input", to).focus();
}

onSubmit($("#register-form"), async (form, data) => {
  const result = await api("/api/register", { json: data });
  showStep(form, $("#verify-form"), data.email, result.demo);
});
onSubmit($("#verify-form"), async (form, data) => {
  location.href = (await api("/api/register/verify", { json: { ...data, email: form.dataset.email } })).next;
});
$("#back")?.addEventListener("click", () => {
  $("#verify-form").hidden = true;
  $("#register-form").hidden = false;
});

onSubmit($("#forgot-form"), async (form, data) => {
  const result = await api("/api/forgot", { json: data });
  showStep(form, $("#reset-form"), data.email, result.demo);
});
onSubmit($("#reset-form"), async (form, data) => {
  location.href = (await api("/api/forgot/reset", { json: { ...data, email: form.dataset.email } })).next;
});
