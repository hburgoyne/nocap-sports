// This key is public. It can add a message, but not read, change, or delete one.
const TABLE = "https://gtcbcknepnygahribffn.supabase.co/rest/v1/feedback";
const KEY = "sb_publishable_tsUaiS9kmfvZsscS8T8o4w_ZTUMPMnm";
const copy = document.getElementById("copy");
copy?.addEventListener("click", async () => {
  const address = document.getElementById("address");
  try {
    await navigator.clipboard.writeText(address.textContent);
    copy.textContent = "Copied";
    setTimeout(() => { copy.textContent = "Copy"; }, 2000);
  } catch {
    getSelection().selectAllChildren(address);
  }
});
for (const form of document.forms) form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const { email, goal = "", website } = Object.fromEntries(new FormData(form));
  const button = form.querySelector("button"), sent = form.querySelector(".sent");
  button.disabled = true;
  sent.textContent = "Sending…";
  try {
    if (!website) {
      const reply = await fetch(TABLE, {
        method: "POST",
        headers: { apikey: KEY, "Content-Type": "application/json", Prefer: "return=minimal" },
        body: JSON.stringify({ source: "page", email: email.trim() || null, goal: goal.trim() || null }),
      });
      if (!reply.ok) throw new Error(reply.status);
    }
    form.reset();
    sent.textContent = "Thanks, we got it.";
  } catch {
    sent.textContent = "That didn’t send. Please try again in a little while.";
  }
  button.disabled = false;
});
