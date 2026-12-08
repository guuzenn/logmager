"""
Logmager MCP server: isi Log Aktivitas Kampus Merdeka (Student Portal IPB) lewat asisten AI
(Claude Desktop, Claude Code, dsb). Memakai config.yaml, file log, dan folder bukti yang sama dengan main.py.

Pasang di Claude Code:
  claude mcp add logmager -s user -- py C:/path/ke/logmager/mcp_server.py

Pengiriman selalu dua tahap: kirim_log tanpa kode -> draf + kode; kirim_log dengan kode -> benar-benar dikirim.
Login dilakukan user sendiri di jendela Chrome yang dibuka server ini. Password tidak pernah disentuh.
"""
import asyncio
import base64
import contextlib
import datetime as dt
import functools
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

from mcp.server.fastmcp import FastMCP

import main as core

mcp = FastMCP("logmager")

AKTIVITAS_URL = "https://studentportal.ipb.ac.id/Kegiatan/AktivitasKampusMerdeka"
_url = {}  # kata kunci kegiatan -> url_log hasil pencarian otomatis
_lock = asyncio.Lock()  # satu tab browser dipakai bergantian
_pw = None
_ctx = None
_page = None


class Gagal(Exception):
    """Pesan error yang ditampilkan apa adanya ke AI/user."""


@contextlib.contextmanager
def guarded():
    """stdout dipakai protokol MCP, jadi print() di main.py dialihkan ke stderr. sys.exit -> pesan biasa."""
    with contextlib.redirect_stdout(sys.stderr):
        try:
            yield
        except SystemExit as e:
            raise Gagal(str(e)) from None


def serial(fn):
    """Tool browser dijalankan satu per satu: AI kadang memanggil beberapa tool sekaligus."""
    @functools.wraps(fn)
    async def wrapper(*a, **kw):
        async with _lock:
            return await fn(*a, **kw)
    return wrapper


def load():
    with guarded():
        return core.load_config()


def iso(d):
    return d.isoformat()


# ---------------------------------------------------------------- browser
async def get_page():
    global _pw, _ctx, _page
    if _page is not None and not _page.is_closed():
        return _page
    from playwright.async_api import async_playwright
    if _pw is None:
        _pw = await async_playwright().start()
    launch = dict(headless=False, viewport={"width": 1300, "height": 900})
    try:
        _ctx = await _pw.chromium.launch_persistent_context(str(core.PROFILE_DIR), channel="chrome", **launch)
    except Exception as e:
        if "ProcessSingleton" in str(e) or "in use" in str(e).lower():
            raise Gagal("Profil browser Logmager sedang dipakai (main.py masih jalan?). Tutup dulu jendelanya.")
        _ctx = await _pw.chromium.launch_persistent_context(str(core.PROFILE_DIR), **launch)
    _page = _ctx.pages[0] if _ctx.pages else await _ctx.new_page()
    _page.on("dialog", lambda d: d.dismiss())
    return _page


def is_login(url):
    return "/Account/Login" in urlparse(url).path


async def open_logged_in(url, tunggu_detik=60):
    """Buka url. Kalau dilempar ke halaman login, tunggu user login sendiri; kalau kelamaan, minta panggil ulang."""
    page = await get_page()
    await page.goto(url)
    if is_login(page.url):
        await page.bring_to_front()
        try:
            await page.wait_for_url(lambda u: not is_login(u), timeout=tunggu_detik * 1000)
        except Exception:
            raise Gagal("Belum login. Minta user login di jendela Chrome Logmager yang terbuka "
                        "(password diketik user sendiri), lalu panggil tool ini lagi.") from None
        await page.wait_for_load_state()
        if page.url.rstrip("/") != url.rstrip("/"):
            await page.goto(url)
    return page


def parse_periode(text):
    """'13 Jul - 18 Des 2026', '15 - 30 Nov 2024', '20 Des 2025 - 10 Jan 2026' -> (mulai, selesai)."""
    t = text.strip().lower()
    end = re.search(r"(\d{1,2})\s+([a-z]+)\s+(\d{4})$", t)
    start = re.match(r"(\d{1,2})(?:\s+([a-z]+))?(?:\s+(\d{4}))?\s*-", t)
    if not (end and start) or end.group(2) not in core.BULAN_ALIAS:
        return None
    selesai = dt.date(int(end.group(3)), core.BULAN_ALIAS[end.group(2)], int(end.group(1)))
    bulan = core.BULAN_ALIAS.get(start.group(2) or "", selesai.month)
    tahun = int(start.group(3) or selesai.year)
    mulai = dt.date(tahun, bulan, int(start.group(1)))
    if mulai > selesai:  # periode lintas tahun tanpa tahun di awal
        mulai = mulai.replace(year=tahun - 1)
    return mulai, selesai


async def kegiatan_list(tunggu_detik=60):
    page = await open_logged_in(AKTIVITAS_URL, tunggu_detik)
    await page.wait_for_selector("table tbody tr", timeout=15_000)
    rows = await page.eval_on_selector_all("table tbody tr", r"""els => els.map(tr => ({
        cells: [...tr.cells].map(c => c.innerText.trim().replace(/\s+/g, ' ')),
        log: (tr.querySelector('a[href*="/LogAktivitasKampusMerdeka/Index/"]') || {}).href || null }))""")
    today = dt.date.today()
    out = []
    for r in rows:
        c = r["cells"]
        if not r["log"] or len(c) < 8:
            continue
        per = parse_periode(c[5])
        out.append({"nama": c[2], "kelompok": c[3], "waktu": c[5], "status": c[7], "url_log": r["log"],
                    "sedang_berjalan": bool(per and per[0] <= today <= per[1]),
                    "baru_selesai": bool(per and 0 < (today - per[1]).days <= 60)})
    return out


async def resolve_url(cfg, tunggu_detik=60):
    """url_log dari config kalau ada; kalau tidak, cari link Log kegiatan di halaman Aktivitas Kampus Merdeka."""
    global _url
    url = (cfg.get("url_log") or "").strip()
    if url and "GANTI" not in url:
        return url
    kunci = str(cfg.get("kegiatan") or "").strip().lower()
    if kunci in _url:
        return _url[kunci]
    semua = await kegiatan_list(tunggu_detik)
    if kunci:
        cocok = [k for k in semua if kunci in f"{k['nama']} {k['kelompok']}".lower()]
    else:
        # yang sedang berjalan; kalau tidak ada, yang selesai <= 60 hari lalu (isi log susulan setelah magang)
        cocok = [k for k in semua if k["sedang_berjalan"]] or [k for k in semua if k["baru_selesai"]]
    if len(cocok) == 1:
        _url[kunci] = cocok[0]["url_log"]
        return _url[kunci]
    daftar = "; ".join(f"{k['nama']} ({k['kelompok']}, {k['waktu']})" for k in (cocok or semua))
    alasan = (f"Ada {len(cocok)} kegiatan yang cocok" if cocok else
              f"Tidak ada kegiatan yang cocok dengan {kunci!r}" if kunci else "Tidak ada kegiatan yang sedang berjalan atau baru selesai")
    raise Gagal(f"{alasan}: {daftar or '(kosong)'}. Tanyakan ke user kegiatan mana yang dipakai, lalu isi "
                "`kegiatan: \"<kata kunci nama kegiatan>\"` di config.yaml (atau url_log dari tool daftar_kegiatan).")


async def logged_in_page(cfg, tunggu_detik=60):
    """Halaman logbook kegiatan yang sudah login dan siap diisi."""
    url = await resolve_url(cfg, tunggu_detik)
    page = await open_logged_in(url, tunggu_detik)
    if not core.on_log_page(page.url):
        raise Gagal(f"url_log tidak membuka halaman Log Aktivitas: {url}")
    await page.wait_for_selector("text=Tambah")
    return page


async def portal_dates(page):
    texts = await page.eval_on_selector_all("table tbody tr td:nth-child(2)", "els => els.map(e => e.textContent)")
    return core.dates_from_texts(texts)


# ---------------------------------------------------------------- data
def build_rows(cfg, tanggal=None, entri=None):
    """Baris dari file log; `entri` [{tanggal, kegiatan}] menimpa/menambah kegiatan untuk tanggal itu."""
    with guarded():
        has_file = (core.ROOT / cfg.get("file_log", "log.csv")).exists()
        rows = {r["tanggal"]: r for r in core.read_rows(cfg)} if has_file or not entri else {}
        if entri:
            base = {"jam_mulai": "", "jam_selesai": "", "jenis_kegiatan": "", "tipe": "", "lokasi": ""}
            d = cfg.get("default", {})
            dosen = d.get("dosen", "semua")
            if isinstance(dosen, str) and dosen.strip().lower() != "semua":
                dosen = [dosen]
            if isinstance(dosen, list):
                dosen = [str(n).strip() for n in dosen if str(n).strip()]
            for e in entri:
                try:
                    tgl = core.parse_date(e["tanggal"])
                except (KeyError, ValueError) as err:
                    raise Gagal(f"Entri tidak valid {e!r}: {err}") from None
                row = rows.get(tgl) or {**{k: str(d.get(k, "") or "") for k in base}, "tanggal": tgl,
                                        "dosen": dosen if isinstance(dosen, list) else "semua"}
                row = {**row, "keterangan": str(e.get("kegiatan", "")).strip()}
                row["tipe"] = row["tipe"].lower()
                rows[tgl] = row
        out = sorted(rows.values(), key=lambda r: r["tanggal"])
        try:
            only = {core.parse_date(t) for t in tanggal} if tanggal else None
        except ValueError as err:
            raise Gagal(str(err)) from None
        if entri and only is None:
            only = {core.parse_date(e["tanggal"]) for e in entri}  # jangan ikut kirim baris lain dari file log
        if only is not None:
            out = [r for r in out if r["tanggal"] in only]
        return out


def describe_bukti(bukti):
    if bukti is None:
        return "tanpa bukti"
    if isinstance(bukti, list):
        return f"{len(bukti)} gambar digabung jadi 1 PDF"
    return Path(bukti).name


def plan(cfg, rows, done):
    siap, masalah, sudah = [], [], []
    for r in rows:
        if not r["keterangan"]:
            continue
        if r["tanggal"] in done:
            sudah.append(iso(r["tanggal"]))
            continue
        with guarded():
            bukti, problems = core.check_row(cfg, r)
        if problems:
            masalah.append({"tanggal": iso(r["tanggal"]), "masalah": problems})
        else:
            siap.append((r, bukti))
    return siap, masalah, sudah


def kode_for(siap, tanpa_bukti):
    raw = json.dumps([[iso(r["tanggal"]), r["keterangan"], r["jam_mulai"], r["jam_selesai"], r["lokasi"],
                       r["tipe"], r["jenis_kegiatan"], r["dosen"], describe_bukti(b)] for r, b in siap] + [tanpa_bukti], ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()[:6].upper()


# ---------------------------------------------------------------- tools
@mcp.tool()
@serial
async def buka_portal() -> str:
    """Buka jendela Chrome Logmager ke halaman Log Aktivitas di Student Portal IPB.
    Kalau belum login, user harus login SENDIRI di jendela itu (jangan pernah meminta password ke user)."""
    try:
        cfg = load()
        page = await logged_in_page(cfg, tunggu_detik=120)
        done = await portal_dates(page)
    except Gagal as e:
        return str(e)
    return f"Sudah login. Logbook {page.url} berisi {len(done)} log."


@mcp.tool()
@serial
async def daftar_kegiatan() -> str:
    """Daftar kegiatan Kampus Merdeka user (magang, lomba, dll) beserta link logbook-nya (butuh login).
    Pakai ini kalau kegiatan tidak terdeteksi otomatis, lalu tanya user mana yang dipakai."""
    try:
        return json.dumps(await kegiatan_list(), ensure_ascii=False, indent=1)
    except Gagal as e:
        return str(e)


@mcp.tool()
def cek_data_lokal(tanpa_bukti: bool | None = None) -> str:
    """Cek kesiapan log di file lokal (config.yaml + file_log + folder bukti) tanpa membuka browser.
    tanpa_bukti: True = tanggal tanpa foto bukti tetap dianggap siap (default ikut config.yaml)."""
    try:
        cfg = load()
        if tanpa_bukti is not None:
            cfg["tanpa_bukti"] = tanpa_bukti
        rows = build_rows(cfg)
        siap, masalah, _ = plan(cfg, rows, set())
    except Gagal as e:
        return str(e)
    kosong = sum(1 for r in rows if not r["keterangan"])
    return json.dumps({
        "file_log": cfg.get("file_log", "log.csv"),
        "siap": [{"tanggal": iso(r["tanggal"]), "kegiatan": r["keterangan"], "bukti": describe_bukti(b)}
                 for r, b in siap],
        "bermasalah": masalah,
        "kegiatan_kosong": kosong,
    }, ensure_ascii=False, indent=1)


@mcp.tool()
@serial
async def status_portal() -> str:
    """Daftar tanggal yang SUDAH ada di Log Aktivitas portal (butuh login)."""
    try:
        page = await logged_in_page(load())
        done = sorted(await portal_dates(page))
    except Gagal as e:
        return str(e)
    return json.dumps({"jumlah": len(done), "tanggal": [iso(d) for d in done]}, indent=1)


@mcp.tool()
@serial
async def kirim_log(tanggal: list[str] | None = None, entri: list[dict] | None = None,
                    tanpa_bukti: bool | None = None, kode_konfirmasi: str | None = None) -> str:
    """Kirim log ke portal. SELALU dua tahap:
    1. Panggil TANPA kode_konfirmasi -> dapat draf + kode. Tampilkan draf lengkap ke user dan tanya persetujuannya.
    2. Hanya setelah user jelas setuju, panggil lagi dengan argumen yang SAMA persis + kode_konfirmasi.
    Jangan pernah mengisi kode_konfirmasi tanpa persetujuan user.

    tanggal: batasi ke tanggal tertentu, mis. ["2026-08-11"]. Kosong = semua yang siap.
    entri: opsional, [{"tanggal": "2026-08-11", "kegiatan": "..."}] untuk menulis/menimpa kegiatan tanpa
           mengubah file log. Jam, lokasi, tipe, jenis, dosen diambil dari default config.yaml.
    tanpa_bukti: True = tanggal yang folder buktinya kosong tetap dikirim tanpa lampiran.
    Tanggal yang sudah ada di portal otomatis dilewati."""
    try:
        cfg = load()
        if tanpa_bukti is not None:
            cfg["tanpa_bukti"] = tanpa_bukti
        rows = build_rows(cfg, tanggal, entri)
        page = await logged_in_page(cfg)
        siap, masalah, sudah = plan(cfg, rows, await portal_dates(page))
    except Gagal as e:
        return str(e)
    if not siap:
        return json.dumps({"pesan": "Tidak ada log yang siap dikirim.", "bermasalah": masalah,
                           "sudah_di_portal_dilewati": len(sudah)}, ensure_ascii=False, indent=1)
    kode = kode_for(siap, bool(cfg.get("tanpa_bukti")))

    if kode_konfirmasi is None or kode_konfirmasi.strip().upper() != kode:
        draf = [{"tanggal": iso(r["tanggal"]), "jam": f"{r['jam_mulai']}-{r['jam_selesai']}",
                 "tipe": r["tipe"], "lokasi": r["lokasi"], "kegiatan": r["keterangan"],
                 "bukti": describe_bukti(b)} for r, b in siap]
        return json.dumps({
            "status": "DRAF (belum dikirim)" if kode_konfirmasi is None
                      else "Kode tidak cocok (data berubah). Ini draf terbaru, minta persetujuan ulang.",
            "akan_dikirim": draf, "bermasalah": masalah, "sudah_di_portal_dilewati": len(sudah),
            "kode_konfirmasi": kode,
            "instruksi": "Tampilkan draf ini ke user. Kirim ulang dengan kode_konfirmasi hanya jika user setuju.",
        }, ensure_ascii=False, indent=1)

    onclick = await page.get_attribute("a:has-text('Tambah')", "onclick") or ""
    m = re.search(r"OpenModal\('([^']+)'", onclick)
    if not m:
        return "Tombol Tambah tidak ditemukan di halaman log."
    add_url = m.group(1)

    hasil = []
    for r, bukti in siap:
        with guarded():
            fp = core.merge_images(bukti, r["tanggal"]) if isinstance(bukti, list) else bukti
        args = {
            "tambahUrl": add_url, "listUrl": page.url,
            "waktu": r["tanggal"].strftime("%d/%m/%Y"), "mulai": r["jam_mulai"], "selesai": r["jam_selesai"],
            "jenis": core.JENIS[r["jenis_kegiatan"].lower()], "tipe": core.TIPE[r["tipe"]],
            "lokasi": r["lokasi"], "ket": r["keterangan"],
            "dosen": None if r["dosen"] == "semua" else [n.lower() for n in r["dosen"]],
            "file": None if fp is None else {
                "b64": base64.b64encode(Path(fp).read_bytes()).decode(),
                "type": core.MIME.get(Path(fp).suffix.lower(), "application/octet-stream"),
                "name": Path(fp).name},
        }
        try:
            res = await page.evaluate(core.SUBMIT_JS, args)
        except Exception as e:
            if "SESI_HABIS" in str(e):
                hasil.append({"tanggal": iso(r["tanggal"]), "hasil": "GAGAL: sesi login terputus"})
                break
            hasil.append({"tanggal": iso(r["tanggal"]), "hasil": f"ERROR: {e}"})
            continue
        ok = r["tanggal"] in core.dates_from_texts(res["texts"])
        hasil.append({"tanggal": iso(r["tanggal"]),
                      "hasil": "tersimpan" if ok else f"GAGAL: {res['msg'] or 'tidak muncul di tabel portal'}"})
        await page.wait_for_timeout(int(cfg.get("jeda_detik", 1) * 1000))

    n_ok = sum(h["hasil"] == "tersimpan" for h in hasil)
    pesan = f"{n_ok}/{len(siap)} tersimpan."
    if len(hasil) < len(siap):
        pesan += " Sesi login terputus: minta user login ulang, lalu jalankan kirim_log lagi (yang sudah masuk tidak dobel)."
    return json.dumps({"ringkasan": pesan, "hasil": hasil}, ensure_ascii=False, indent=1)



if __name__ == "__main__":
    mcp.run()
