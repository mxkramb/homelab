// Host tiles in group Hosts: CPU and RAM as bars (Homepage's customapi widget has no bars).
// Reads the same proxy endpoints as the customapi widgets (fixed queries, services.yaml),
// draws the bars and hides those widgets. If this script fails, their numbers stay visible.
(() => {
  const nf = new Intl.NumberFormat("de-DE", { maximumFractionDigits: 1 });
  const gb = (bytes) => `${nf.format(bytes / 1e9)} GB`;
  const hosts = {
    "Pi 5": (d) => {
      const v = Object.fromEntries(d.data.result.map((r) => [r.metric.m, Number(r.value[1])]));
      return { cpu: v.cpu, used: v.used, total: v.total };
    },
    Proxmox: (d) => ({ cpu: d.data[0].cpu * 100, used: d.data[0].mem, total: d.data[0].maxmem }),
  };
  const row = (label, value, pct) =>
    `<div class="hl-row"><span>${label}</span><span>${value}</span></div>` +
    `<div class="hl-track"><div class="hl-fill" style="width:${Math.min(100, Math.max(0, pct)).toFixed(1)}%"></div></div>`;

  async function update(name, parse) {
    const li = document.querySelector(`li.service[data-name="${name}"]`);
    if (!li) return;
    // Once bars exist, keep the customapi widget hidden even when Homepage redraws it as an
    // error (for example a request answered with a login redirect)
    if (li.querySelector(".hl-bars")) li.querySelector(".service-container")?.classList.add("hl-hidden");
    const res = await fetch(`/api/services/proxy?group=Hosts&service=${encodeURIComponent(name)}&index=0`);
    if (!res.ok) return;
    const v = parse(await res.json());
    if (![v.cpu, v.used, v.total].every(Number.isFinite) || v.total <= 0) return;
    const first = li.querySelector(".service-container"); // the customapi widget (index 0)
    let el = li.querySelector(".hl-bars");
    if (!el) {
      el = document.createElement("div");
      el.className = "hl-bars";
      if (first) first.before(el);
      else li.append(el);
    }
    // Only numbers go into the HTML
    el.innerHTML = row("CPU", `<b>${nf.format(v.cpu)} %</b>`, v.cpu) +
      row("RAM", `<b>${gb(v.used)}</b> von ${gb(v.total)}`, (v.used / v.total) * 100);
    if (first) first.classList.add("hl-hidden");
  }

  const tick = () => Object.entries(hosts).forEach(([name, parse]) => update(name, parse).catch(() => {}));
  setTimeout(tick, 1000); // the tiles render after this script loads
  setInterval(tick, 15000);
  new MutationObserver(() => document.querySelectorAll("li.service .hl-bars + .service-container").forEach((c) => c.classList.add("hl-hidden")))
    .observe(document.body, { childList: true, subtree: true });
})();
