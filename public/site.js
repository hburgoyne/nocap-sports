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

// The homepage chart. The morning job picks the games (nocap/cbb/chart.py). The
// copy saved in the page is used if today's cannot be loaded.
const field = document.querySelector(".field");
const TODAY = "https://raw.githubusercontent.com/hburgoyne/nocap-sports/ratings/homepage.json";

function draw({ lines, featured }) {
  const step = 6, show = (id, text) => { document.getElementById(id).textContent = text; };
  const add = (parent, name, attributes) => {
    const node = document.createElementNS("http://www.w3.org/2000/svg", name);
    for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
    return parent.appendChild(node);
  };
  field.setAttribute("viewBox", `0 0 100 ${lines.length * step}`);
  const rows = lines.map((line, i) => {
    const row = add(field, "g", { transform: `translate(0 ${i * step})`, class: line.recorded ? "next" : "" });
    add(row, "rect", { class: "hit", width: 100, height: step });
    add(row, "rect", { class: "band", x: line.low, y: 1, width: line.high - line.low, height: step - 2 });
    add(row, "rect", { class: "tick", x: line.p - 0.4, width: 0.8, height: step });
    return row;
  });
  const pick = (i) => {
    if (!lines[i]) return;
    field.querySelector(".on")?.classList.remove("on");
    rows[i].classList.add("on");
    field.append(rows[i]); // draw it on top
    const { claim, p, low, high, date } = lines[i];
    const day = date && new Date(`${date}T12:00`).toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric" });
    show("ask", `“How likely is ${claim}?”`);
    show("p", `${Math.round(p)}%`);
    show("between", `Likely between ${Math.round(low)}% and ${Math.round(high)}%`);
    show("when", `College basketball, ${day || "hypothetical matchup"}`);
  };
  const point = (event) => pick(rows.indexOf(event.target.closest("g")));
  field.addEventListener("pointermove", point);
  field.addEventListener("pointerdown", point);
  document.getElementById("made-up").hidden = lines.every((line) => line.date);
  document.getElementById("next").hidden = !lines.some((line) => line.recorded);
  pick(featured);
  field.closest(".demo").classList.add("ready");
}

if (field) {
  const backup = () => JSON.parse(document.getElementById("backup").textContent);
  fetch(TODAY, { signal: AbortSignal.timeout(2500) })
    .then((reply) => (reply.ok ? reply.json() : backup()))
    .catch(backup)
    .then(draw);
}
