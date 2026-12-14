const MAX_BYTES = 10 * 1024 * 1024;
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

function fmtBytes(n) {
  if (n < 1024) return `${n} B`;
  if (n < 1048576) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1048576).toFixed(2)} MB`;
}

function toast(message, kind = "ok") {
  const el = document.createElement("div");
  el.className = `toast toast-${kind}`;
  el.textContent = message;
  $("#toasts").append(el);
  setTimeout(() => el.remove(), 3800);
}

function hideResult() {
  $("#result").hidden = true;
}

function showResult(title, rows) {
  const box = $("#result");
  box.querySelector("h3").textContent = title;
  const list = box.querySelector("dl");
  list.replaceChildren();
  for (const [key, value] of rows) {
    const dt = document.createElement("dt");
    dt.textContent = key;
    const dd = document.createElement("dd");
    dd.textContent = value ?? "-";
    list.append(dt, dd);
  }
  box.hidden = false;
}

function showView(name) {
  $$(".nav-btn").forEach((b) => b.classList.toggle("is-active", b.dataset.view === name));
  $$(".view").forEach((v) => { v.hidden = v.id !== `view-${name}`; });
  hideResult();
  if (name === "history") loadHistory();
}

$$(".nav-btn").forEach((btn) => btn.addEventListener("click", () => showView(btn.dataset.view)));

$$(".dropzone").forEach((zone) => {
  const input = $("input[type=file]", zone);
  const label = $(".dz-label", zone);

  const render = () => {
    const files = Array.from(input.files);
    if (!files.length) {
      label.textContent = zone.dataset.idle;
      zone.classList.remove("has-file");
      return;
    }
    const total = files.reduce((sum, f) => sum + f.size, 0);
    if (input.dataset.limit !== undefined && total > MAX_BYTES) {
      toast(`Total ukuran ${fmtBytes(total)} melebihi batas 10 MB.`, "error");
      input.value = "";
      render();
      return;
    }
    label.textContent = files.length === 1
      ? `${files[0].name} · ${fmtBytes(total)}`
      : `${files.length} file · ${fmtBytes(total)}`;
    zone.classList.add("has-file");
  };

  zone.addEventListener("click", () => input.click());
  zone.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      input.click();
    }
  });
  ["dragenter", "dragover"].forEach((ev) =>
    zone.addEventListener(ev, (e) => { e.preventDefault(); zone.classList.add("is-over"); })
  );
  ["dragleave", "drop"].forEach((ev) =>
    zone.addEventListener(ev, (e) => { e.preventDefault(); zone.classList.remove("is-over"); })
  );
  zone.addEventListener("drop", (e) => {
    if (e.dataTransfer.files.length) {
      input.files = e.dataTransfer.files;
      render();
    }
  });
  input.addEventListener("change", render);
  render();
});

function saveBlob(blob, name) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

function filenameFrom(disposition) {
  const match = disposition && disposition.match(/filename="?([^";]+)"?/i);
  return match ? match[1] : null;
}

async function send(form, url) {
  const btn = $("button[type=submit]", form);
  btn.disabled = true;
  btn.textContent = "Memproses…";
  hideResult();
  try {
    const res = await fetch(url, { method: "POST", body: new FormData(form) });
    if (!res.ok) {
      const body = await res.json().catch(() => null);
      throw new Error((body && body.error) || "Permintaan gagal.");
    }
    const blob = await res.blob();
    const name = filenameFrom(res.headers.get("Content-Disposition")) || "hasil";
    saveBlob(blob, name);
    return { res, blob, name };
  } finally {
    btn.disabled = false;
    btn.textContent = btn.dataset.label;
  }
}

$("#form-keys").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const bits = new FormData(e.target).get("bits");
    const { blob, name } = await send(e.target, "/api/keys");
    showResult("Kunci berhasil dibuat", [
      ["Ukuran", `${bits} bit`],
      ["Berkas", name],
      ["Isi", "private.pem, public.pem"],
      ["Ukuran unduhan", fmtBytes(blob.size)],
    ]);
    toast("Kunci siap diunduh. Simpan private.pem dengan aman.");
  } catch (err) {
    toast(err.message, "error");
  }
});

$("#form-encrypt").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const { res, blob, name } = await send(e.target, "/api/encrypt");
    const count = Number(res.headers.get("X-File-Count") || 1);
    showResult(count > 1 ? `${count} file terenkripsi` : "File terenkripsi", [
      ["Jumlah file", String(count)],
      ["Total file asli", fmtBytes(Number(res.headers.get("X-Input-Bytes")))],
      ["Hasil", fmtBytes(blob.size)],
      ["Waktu proses", `${res.headers.get("X-Elapsed-Ms") ?? "?"} ms`],
      ["SHA-256", res.headers.get("X-SHA256")],
      ["Berkas", name],
    ]);
    toast("Enkripsi selesai.");
  } catch (err) {
    toast(err.message, "error");
  }
});

$("#form-decrypt").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const { res, blob, name } = await send(e.target, "/api/decrypt");
    showResult("File berhasil dibuka", [
      ["Berkas", name],
      ["Ukuran", fmtBytes(blob.size)],
      ["Waktu proses", `${res.headers.get("X-Elapsed-Ms") ?? "?"} ms`],
      ["SHA-256 hasil", res.headers.get("X-SHA256")],
    ]);
    toast("Dekripsi berhasil.");
  } catch (err) {
    toast(err.message, "error");
  }
});

let historyCache = [];
let historyFilter = "semua";

async function loadHistory() {
  const res = await fetch("/api/history");
  historyCache = await res.json();
  renderHistory();
}

function renderHistory() {
  const list = $("#history-list");
  list.replaceChildren();

  const items = historyCache.filter((i) => historyFilter === "semua" || i.aksi === historyFilter);
  if (!items.length) {
    const empty = document.createElement("li");
    empty.className = "history-empty";
    empty.textContent = "Belum ada aktivitas.";
    list.append(empty);
    return;
  }

  for (const item of items) {
    const li = document.createElement("li");
    li.className = `history-item is-${item.status}`;

    const top = document.createElement("div");
    top.className = "history-top";
    const name = document.createElement("strong");
    name.textContent = item.berkas;
    const badge = document.createElement("span");
    badge.className = `badge badge-${item.aksi}`;
    badge.textContent = item.aksi;
    top.append(name, badge);

    const meta = document.createElement("div");
    meta.className = "history-meta";
    let text = `${item.waktu} · ${item.status}`;
    if (item.ukuran_masuk) text += ` · ${fmtBytes(item.ukuran_masuk)}`;
    meta.textContent = text;

    li.append(top, meta);

    if (item.pesan) {
      const msg = document.createElement("div");
      msg.className = "history-msg";
      msg.textContent = item.pesan;
      li.append(msg);
    }
    if (item.sha256) {
      const hash = document.createElement("div");
      hash.className = "history-meta";
      hash.textContent = `SHA-256: ${item.sha256}`;
      li.append(hash);
    }
    list.append(li);
  }
}

$$(".chip-btn").forEach((btn) => btn.addEventListener("click", () => {
  historyFilter = btn.dataset.filter;
  $$(".chip-btn").forEach((b) => b.classList.toggle("is-on", b === btn));
  renderHistory();
}));

$("#history-clear").addEventListener("click", async () => {
  if (!confirm("Hapus seluruh riwayat?")) return;
  await fetch("/api/history", { method: "DELETE" });
  await loadHistory();
  toast("Riwayat dihapus.");
});