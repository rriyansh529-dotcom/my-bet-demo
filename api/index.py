import os
import sqlite3
import time
from flask import Flask, request, jsonify, render_template_string, session
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "club-arena-demo-secret-2026")
DB_FILE = "/tmp/club_arena_demo.db"


def get_db():
    conn = sqlite3.connect(DB_FILE, timeout=15, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            uid TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            invite_code TEXT NOT NULL,
            referred_by TEXT DEFAULT '',
            balance REAL NOT NULL DEFAULT 2500.0,
            last_spin_ts INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS rounds_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            mode_name TEXT NOT NULL,
            selection TEXT NOT NULL,
            stake REAL NOT NULL,
            multiplier REAL NOT NULL,
            payout REAL NOT NULL,
            net_change REAL NOT NULL,
            status TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS redeemed_codes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            code_norm TEXT NOT NULL,
            reward REAL NOT NULL
        )
    """)
    conn.commit()
    return conn


def get_user(conn):
    uid = session.get("user_id")
    if not uid:
        return None
    return conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()


def serialize_user(row):
    if not row:
        return None
    now = int(time.time())
    rem = max(0, 86400 - (now - int(row["last_spin_ts"] or 0)))
    return {
        "id": row["id"],
        "uid": row["uid"],
        "email": row["email"],
        "phone": row["phone"],
        "invite_code": row["invite_code"],
        "referred_by": row["referred_by"],
        "balance": round(float(row["balance"]), 2),
        "can_spin": rem == 0,
        "spin_rem_sec": rem,
    }


HTML_PAGE = r"""
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>CLUB ARENA — Color, Lottery, Spin & Wallet Demo</title>
  <style>
    :root {
      --bg: #f4f6fa;
      --card: #ffffff;
      --soft: #eef2f7;
      --green: #16a34a;
      --red: #dc2626;
      --purple: #7c3aed;
      --gold: #d97706;
      --text: #111827;
      --muted: #6b7280;
      --border: #e5e7eb;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; }
    body { background: var(--bg); color: var(--text); min-height: 100vh; padding-bottom: 84px; }

    /* Splash */
    #splash {
      position: fixed; inset: 0; z-index: 100;
      background: linear-gradient(160deg, #14532d 0%, #0f172a 100%);
      color: #fff; display: flex; flex-direction: column; align-items: center; justify-content: center;
      padding: 20px; text-align: center;
    }
    .splash-box {
      width: 100%; max-width: 360px; background: rgba(255,255,255,0.08);
      border: 1px solid rgba(255,255,255,0.18); border-radius: 20px; padding: 20px;
    }
    .bar { width: 100%; height: 6px; background: rgba(255,255,255,0.18); border-radius: 999px; overflow: hidden; margin-top: 14px; }
    .bar-fill { height: 100%; width: 0%; background: #4ade80; animation: fill1s 1s linear forwards; }
    @keyframes fill1s { from { width: 0%; } to { width: 100%; } }

    /* Auth */
    #authWrap {
      display: none; min-height: 100vh; padding: 18px;
      align-items: center; justify-content: center;
    }
    .auth-card {
      width: 100%; max-width: 410px; background: var(--card);
      border: 1px solid var(--border); border-radius: 18px; padding: 20px; display: grid; gap: 12px;
    }
    .row-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
    .tab-btn {
      padding: 10px; border-radius: 10px; border: 1px solid var(--border);
      background: var(--soft); font-weight: 800; cursor: pointer;
    }
    .tab-btn.active { background: var(--green); color: #fff; border-color: var(--green); }
    input, select {
      width: 100%; border: 1px solid var(--border); border-radius: 10px;
      padding: 10px 12px; font-size: 0.9rem; background: #fff; outline: none;
    }
    .btn-main {
      width: 100%; background: var(--green); color: #fff; border: none;
      border-radius: 11px; padding: 11px; font-weight: 800; font-size: 0.92rem; cursor: pointer;
    }
    .btn-sec {
      background: var(--soft); color: var(--text); border: 1px solid var(--border);
      border-radius: 10px; padding: 9px 12px; font-weight: 700; font-size: 0.82rem; cursor: pointer;
    }

    /* Main Shell */
    #appWrap { display: none; }
    header.top {
      position: sticky; top: 0; z-index: 30;
      background: rgba(255,255,255,0.95); backdrop-filter: blur(8px);
      border-bottom: 1px solid var(--border);
      padding: 10px 14px; display: flex; justify-content: space-between; align-items: center;
    }
    .brand { font-weight: 900; font-size: 1.08rem; color: var(--green); }
    .bal-chip {
      background: #ecfdf5; border: 1px solid #bbf7d0; color: var(--green);
      border-radius: 999px; padding: 6px 12px; font-weight: 900; font-size: 0.85rem;
    }
    .container { max-width: 920px; margin: 0 auto; padding: 14px; display: grid; gap: 14px; }
    .card {
      background: var(--card); border: 1px solid var(--border);
      border-radius: 16px; padding: 14px; display: grid; gap: 10px;
    }
    .welcome-box {
      background: linear-gradient(135deg, #16a34a, #0f766e);
      color: #fff; border-radius: 16px; padding: 16px;
      display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px;
    }

    /* Color & Game Tiles */
    .color-row { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
    .c-btn {
      border: none; border-radius: 10px; padding: 11px 8px; color: #fff;
      font-weight: 900; font-size: 0.84rem; cursor: pointer;
    }
    .c-green { background: var(--green); }
    .c-violet { background: var(--purple); }
    .c-red { background: var(--red); }

    .games-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; }
    @media (min-width: 640px) { .games-grid { grid-template-columns: repeat(4, 1fr); } }
    .g-tile {
      background: var(--soft); border: 1px solid var(--border); border-radius: 12px;
      padding: 11px; display: flex; flex-direction: column; justify-content: space-between; gap: 8px;
    }
    .g-name { font-weight: 800; font-size: 0.9rem; }
    .g-meta { font-size: 0.75rem; color: var(--muted); }

    .hist-row {
      background: var(--soft); border-radius: 10px; padding: 10px 12px;
      display: flex; justify-content: space-between; align-items: center; font-size: 0.82rem;
    }

    /* Bottom Nav */
    .bnav {
      position: fixed; left: 0; right: 0; bottom: 0; height: 60px; z-index: 40;
      background: #fff; border-top: 1px solid var(--border);
      display: grid; grid-template-columns: repeat(5, 1fr);
    }
    .bnav-btn {
      background: none; border: none; color: var(--muted);
      display: flex; flex-direction: column; align-items: center; justify-content: center;
      font-size: 0.68rem; font-weight: 800; gap: 2px; cursor: pointer;
    }
    .bnav-btn.active { color: var(--green); }

    .toast {
      position: fixed; top: 62px; left: 50%; transform: translateX(-50%); z-index: 80;
      background: #111827; color: #fff; padding: 9px 14px; border-radius: 999px;
      font-size: 0.78rem; font-weight: 700; display: none; white-space: nowrap;
    }
  </style>
</head>
<body>
  <div id="splash">
    <div class="splash-box">
      <div style="font-size:1.35rem;font-weight:900;">CLUB ARENA</div>
      <div style="font-size:0.82rem;opacity:0.85;margin-top:4px;">Loading Lobby, Color Rounds & 24h Spin...</div>
      <div class="bar"><div class="bar-fill"></div></div>
    </div>
  </div>

  <div id="authWrap">
    <div class="auth-card">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <strong style="font-size:1.1rem;color:var(--green);">CLUB ARENA</strong>
        <span style="font-size:0.74rem;color:var(--muted);">Demo Credit Mode</span>
      </div>
      <div class="row-2">
        <button class="tab-btn active" id="mReg" onclick="setMode('reg')">Register</button>
        <button class="tab-btn" id="mLog" onclick="setMode('log')">Login</button>
      </div>

      <div id="formReg" style="display:grid;gap:9px;">
        <input id="rEmail" type="email" placeholder="Gmail / Email address*" />
        <input id="rPass" type="password" placeholder="Password*" />
        <input id="rPhone" type="tel" placeholder="Mobile number*" />
        <input id="rInvite" type="text" placeholder="Invitation code (Optional)" />
        <button class="btn-main" onclick="doRegister()">REGISTER & SAVE</button>
      </div>

      <div id="formLog" style="display:none;gap:9px;">
        <input id="lEmail" type="email" placeholder="Gmail address*" />
        <input id="lPass" type="password" placeholder="Password*" />
        <button class="btn-main" onclick="doLogin()">LOGIN</button>
      </div>
    </div>
  </div>

  <div id="appWrap">
    <header class="top">
      <div class="brand">CLUB ARENA</div>
      <div class="bal-chip" id="topBal">₹0.00</div>
    </header>

    <div class="toast" id="toast"></div>

    <!-- TAB 1: ARENA & COLOR/GAMES -->
    <div class="container" id="sec-arena">
      <div class="welcome-box">
        <div>
          <h2 id="wTitle">Welcome!</h2>
          <div style="font-size:0.8rem;opacity:0.92;" id="wSub">UID: - • Mobile: -</div>
        </div>
        <div style="display:flex;gap:8px;">
          <button class="btn-sec" onclick="doSpin()">🎡 24h Spin</button>
          <button class="btn-sec" onclick="doLogout()">Logout</button>
        </div>
      </div>

      <div class="card">
        <strong>🎨 WinGo / Color Round (2.0x)</strong>
        <div style="display:flex;gap:8px;align-items:center;">
          <input id="colorStake" type="number" value="50" min="10" step="10" placeholder="Stake ₹" />
          <span style="font-size:0.78rem;color:var(--muted);white-space:nowrap;">Pick Color:</span>
        </div>
        <div class="color-row">
          <button class="c-btn c-green" onclick="playRound('WinGo Color', 'Green', 2.0, Number(colorStake.value))">Green (2x)</button>
          <button class="c-btn c-violet" onclick="playRound('WinGo Color', 'Violet', 4.5, Number(colorStake.value))">Violet (4.5x)</button>
          <button class="c-btn c-red" onclick="playRound('WinGo Color', 'Red', 2.0, Number(colorStake.value))">Red (2x)</button>
        </div>
      </div>

      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <strong>🎮 Arcade, Lottery & Sports Lobby</strong>
          <input id="searchBox" type="text" placeholder="Search game..." oninput="renderLobby()" style="max-width:170px;padding:7px 10px;font-size:0.8rem;" />
        </div>
        <div class="games-grid" id="lobbyGrid"></div>
      </div>
    </div>

    <!-- TAB 2: REWARDS & GIFT CODE -->
    <div class="container" id="sec-rewards" style="display:none;">
      <div class="card">
        <h3>🎡 24-Hour Daily Spin</h3>
        <p style="font-size:0.82rem;color:var(--muted);" id="spinStatus">Checking spin status...</p>
        <button class="btn-main" id="spinActionBtn" onclick="doSpin()">CLAIM 24H SPIN REWARD</button>
      </div>

      <div class="card">
        <h3>🎁 Gift / Redemption Code (Demo)</h3>
        <p style="font-size:0.82rem;color:var(--muted);">Try code: <strong>CLUB100</strong> or <strong>BONUS50</strong></p>
        <div style="display:flex;gap:8px;">
          <input id="giftInput" type="text" placeholder="Enter gift code (e.g. CLUB100)" />
          <button class="btn-main" style="width:auto;padding:0 16px;" onclick="redeemCode()">Redeem</button>
        </div>
      </div>
    </div>

    <!-- TAB 3: PROMOTION / INVITE -->
    <div class="container" id="sec-promo" style="display:none;">
      <div class="card">
        <h3>🤝 Agency & Invitation</h3>
        <div style="font-size:0.86rem;"><strong>Your Invite Code:</strong> <span id="pInvite">-</span></div>
        <div style="font-size:0.82rem;color:var(--muted);">Referred By: <span id="pRefBy">None</span></div>
        <button class="btn-sec" onclick="copyInvite()">Copy Invite Code</button>
      </div>
    </div>

    <!-- TAB 4: WALLET -->
    <div class="container" id="sec-wallet" style="display:none;">
      <div class="card">
        <h3>💳 Demo Credit Wallet</h3>
        <div style="font-size:1.35rem;font-weight:900;color:var(--green);" id="wBigBal">₹0.00</div>
        <div class="row-2">
          <button class="btn-main" onclick="topupWallet(1000)">+ ₹1,000 Demo Credit</button>
          <button class="btn-sec" onclick="withdrawWallet(200)">Withdraw ₹200 (Demo)</button>
        </div>
      </div>
    </div>

    <!-- TAB 5: HISTORY & PROFILE -->
    <div class="container" id="sec-profile" style="display:none;">
      <div class="card">
        <h3>👤 Profile</h3>
        <div id="pDetails" style="font-size:0.86rem;line-height:1.7;"></div>
      </div>
      <div class="card">
        <h3>📜 Rounds & Wallet History</h3>
        <div id="histBox" style="display:grid;gap:8px;"></div>
      </div>
    </div>

    <nav class="bnav">
      <button class="bnav-btn active" id="b-arena" onclick="openSec('arena')"><span>🎮</span><span>Lobby</span></button>
      <button class="bnav-btn" id="b-rewards" onclick="openSec('rewards')"><span>🎁</span><span>Spin/Gift</span></button>
      <button class="bnav-btn" id="b-promo" onclick="openSec('promo')"><span>🤝</span><span>Invite</span></button>
      <button class="bnav-btn" id="b-wallet" onclick="openSec('wallet')"><span>💰</span><span>Wallet</span></button>
      <button class="bnav-btn" id="b-profile" onclick="openSec('profile')"><span>👤</span><span>Profile</span></button>
    </nav>
  </div>

  <script>
    const LOBBY_GAMES = [
      ["WinGo 1Min", "Color", 20, 1.96],
      ["WinGo 3Min", "Color", 20, 1.96],
      ["5D Lottery", "Lottery", 20, 2.25],
      ["TRX Wingo", "Lottery", 20, 1.98],
      ["K3 Dice", "Lottery", 20, 2.10],
      ["Zoo Roulette", "Arcade", 20, 2.40],
      ["Aviator Crash", "Crash", 20, 2.20],
      ["Cricket Odds", "Sports", 50, 1.88],
    ];

    let state = { user: null, history: [] };

    function toast(msg) {
      const el = document.getElementById("toast");
      el.textContent = msg;
      el.style.display = "block";
      clearTimeout(window._tt);
      window._tt = setTimeout(() => { el.style.display = "none"; }, 2600);
    }

    function setMode(m) {
      document.getElementById("mReg").classList.toggle("active", m === "reg");
      document.getElementById("mLog").classList.toggle("active", m === "log");
      document.getElementById("formReg").style.display = m === "reg" ? "grid" : "none";
      document.getElementById("formLog").style.display = m === "log" ? "grid" : "none";
    }

    function openSec(sec) {
      ["arena", "rewards", "promo", "wallet", "profile"].forEach(s => {
        document.getElementById("sec-" + s).style.display = s === sec ? "grid" : "none";
        document.getElementById("b-" + s).classList.toggle("active", s === sec);
      });
    }

    function renderLobby() {
      const q = (document.getElementById("searchBox")?.value || "").toLowerCase().trim();
      const list = q ? LOBBY_GAMES.filter(g => g[0].toLowerCase().includes(q) || g[1].toLowerCase().includes(q)) : LOBBY_GAMES;
      document.getElementById("lobbyGrid").innerHTML = list.map(g => `
        <div class="g-tile">
          <div>
            <div class="g-name">${g[0]}</div>
            <div class="g-meta">${g[1]} • Min ₹${g[2]} • ${g[3]}x</div>
          </div>
          <button class="btn-sec" onclick="playRound('${g[0]}', '${g[1]}', ${g[3]}, ${g[2]})">Play ₹${g[2]}</button>
        </div>
      `).join("");
    }

    function renderUI() {
      const u = state.user;
      if (!u) return;
      document.getElementById("topBal").textContent = `₹${Number(u.balance).toFixed(2)}`;
      document.getElementById("wBigBal").textContent = `₹${Number(u.balance).toFixed(2)}`;
      document.getElementById("wTitle").textContent = `Welcome, ${u.email.split("@")[0]}!`;
      document.getElementById("wSub").textContent = `UID: ${u.uid} • Mobile: ${u.phone}`;
      document.getElementById("pInvite").textContent = u.invite_code;
      document.getElementById("pRefBy").textContent = u.referred_by || "None";

      document.getElementById("pDetails").innerHTML = `
        <div><strong>UID:</strong> ${u.uid}</div>
        <div><strong>Gmail:</strong> ${u.email}</div>
        <div><strong>Mobile:</strong> ${u.phone}</div>
        <div><strong>Invite Code:</strong> ${u.invite_code}</div>
        <div><strong>Balance:</strong> ₹${Number(u.balance).toFixed(2)}</div>
      `;

      const sBtn = document.getElementById("spinActionBtn");
      const sTxt = document.getElementById("spinStatus");
      if (u.can_spin) {
        sBtn.disabled = false;
        sTxt.textContent = "24h Free Spin is READY right now!";
      } else {
        sBtn.disabled = true;
        const h = Math.floor(u.spin_rem_sec / 3600);
        const m = Math.floor((u.spin_rem_sec % 3600) / 60);
        sTxt.textContent = `Next spin available in ${h}h ${m}m.`;
      }

      const hb = document.getElementById("histBox");
      hb.innerHTML = state.history.length ? state.history.map(h => `
        <div class="hist-row">
          <div>
            <strong>${h.mode_name}</strong> (${h.selection})<br/>
            <span style="color:var(--muted);font-size:0.74rem;">Stake: ₹${h.stake} • ${h.status}</span>
          </div>
          <strong style="color:${Number(h.net_change) >= 0 ? '#16a34a' : '#dc2626'};">
            ${Number(h.net_change) >= 0 ? '+' : ''}₹${Number(h.net_change).toFixed(2)}
          </strong>
        </div>
      `).join("") : `<div style="color:var(--muted);font-size:0.82rem;">No history yet.</div>`;
    }

    async function refreshAll() {
      const res = await fetch("/api/state");
      const data = await res.json();
      state = data;
      if (data.user) {
        document.getElementById("authWrap").style.display = "none";
        document.getElementById("appWrap").style.display = "block";
        renderLobby();
        renderUI();
      } else {
        document.getElementById("appWrap").style.display = "none";
        document.getElementById("authWrap").style.display = "flex";
      }
    }

    async function doRegister() {
      const res = await fetch("/api/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: rEmail.value.trim(),
          password: rPass.value,
          phone: rPhone.value.trim(),
          invite_code: rInvite.value.trim()
        })
      });
      const d = await res.json();
      if (!res.ok) return alert(d.error || "Register failed");
      await refreshAll();
      toast("Registered!");
    }

    async function doLogin() {
      const res = await fetch("/api/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: lEmail.value.trim(), password: lPass.value })
      });
      const d = await res.json();
      if (!res.ok) return alert(d.error || "Login failed");
      await refreshAll();
      toast("Logged in!");
    }

    async function doLogout() {
      await fetch("/api/logout", { method: "POST" });
      await refreshAll();
    }

    async function playRound(mode_name, selection, multiplier, stake) {
      const res = await fetch("/api/round", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mode_name, selection, multiplier, stake })
      });
      const d = await res.json();
      if (!res.ok) return toast(d.error || "Round failed");
      toast(d.message);
      await refreshAll();
    }

    async function doSpin() {
      const res = await fetch("/api/spin", { method: "POST" });
      const d = await res.json();
      if (!res.ok) return toast(d.error || "Spin unavailable");
      toast(d.message);
      await refreshAll();
    }

    async function redeemCode() {
      const res = await fetch("/api/redeem", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code: giftInput.value.trim() })
      });
      const d = await res.json();
      if (!res.ok) return toast(d.error || "Invalid code");
      giftInput.value = "";
      toast(d.message);
      await refreshAll();
    }

    async function topupWallet(amount) {
      const res = await fetch("/api/wallet", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "topup", amount })
      });
      const d = await res.json();
      if (!res.ok) return toast(d.error || "Failed");
      toast(d.message);
      await refreshAll();
    }

    async function withdrawWallet(amount) {
      const res = await fetch("/api/wallet", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "withdraw", amount })
      });
      const d = await res.json();
      if (!res.ok) return toast(d.error || "Failed");
      toast(d.message);
      await refreshAll();
    }

    function copyInvite() {
      const c = document.getElementById("pInvite").textContent;
      navigator.clipboard?.writeText(c);
      toast("Copied: " + c);
    }

    setTimeout(() => {
      document.getElementById("splash").style.display = "none";
      refreshAll();
    }, 1000);
  </script>
</body>
</html>
"""


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def home(path):
    return render_template_string(HTML_PAGE)


@app.get("/api/state")
def api_state():
    conn = get_db()
    try:
        u = get_user(conn)
        history = []
        if u:
            history = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM rounds_history WHERE user_id = ? ORDER BY id DESC LIMIT 35",
                    (u["id"],),
                ).fetchall()
            ]
        return jsonify({"user": serialize_user(u), "history": history})
    finally:
        conn.close()


@app.post("/api/register")
def api_register():
    data = request.get_json(force=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    phone = str(data.get("phone", "")).strip()
    invite_in = str(data.get("invite_code", "")).strip().upper()

    if "@" not in email or "." not in email:
        return jsonify({"error": "Valid Gmail daalein."}), 400
    if len(password) < 4:
        return jsonify({"error": "Password kam se kam 4 chars ka ho."}), 400
    if len(phone) < 7:
        return jsonify({"error": "Valid mobile number daalein."}), 400

    conn = get_db()
    try:
        if conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone():
            return jsonify({"error": "Gmail already registered."}), 400
        cnt = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
        uid = str(200000 + ((cnt + 1) * 193) % 799999)
        my_code = f"CA{uid}"
        start_bal = 2600.0 if invite_in else 2500.0
        cur = conn.execute(
            """
            INSERT INTO users (uid, email, phone, password_hash, invite_code, referred_by, balance)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (uid, email, phone, generate_password_hash(password), my_code, invite_in, start_bal),
        )
        uid_row = cur.lastrowid
        conn.execute(
            """
            INSERT INTO rounds_history (user_id, mode_name, selection, stake, multiplier, payout, net_change, status)
            VALUES (?, 'Welcome Bonus', 'Signup', 0, 1.0, ?, ?, 'CREDITED')
            """,
            (uid_row, start_bal, start_bal),
        )
        conn.commit()
        session["user_id"] = uid_row
        return jsonify({"message": "OK"})
    finally:
        conn.close()


@app.post("/api/login")
def api_login():
    data = request.get_json(force=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    conn = get_db()
    try:
        u = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not u or not check_password_hash(u["password_hash"], password):
            return jsonify({"error": "Invalid Gmail or password."}), 401
        session["user_id"] = u["id"]
        return jsonify({"message": "OK"})
    finally:
        conn.close()


@app.post("/api/logout")
def api_logout():
    session.pop("user_id", None)
    return jsonify({"message": "OK"})


@app.post("/api/round")
def api_round():
    data = request.get_json(force=True) or {}
    mode_name = str(data.get("mode_name", "Round")).strip()
    selection = str(data.get("selection", "Pick")).strip()
    mult = float(data.get("multiplier", 2.0))
    stake = float(data.get("stake", 0))
    if stake < 10 or mult <= 1:
        return jsonify({"error": "Min stake ₹10."}), 400

    conn = get_db()
    try:
        u = get_user(conn)
        if not u:
            return jsonify({"error": "Login required."}), 401
        if stake > float(u["balance"]):
            return jsonify({"error": "Insufficient balance."}), 400

        won = ((int(time.time() * 100) + int(u["id"]) * 13 + int(stake)) % 100) < 45
        if won:
            payout = round(stake * mult, 2)
            net = round(payout - stake, 2)
            new_bal = round(float(u["balance"]) + net, 2)
            status = "WON"
            msg = f"{mode_name} ({selection}): WON +₹{net:.2f}"
        else:
            payout = 0.0
            net = round(-stake, 2)
            new_bal = round(float(u["balance"]) - stake, 2)
            status = "LOST"
            msg = f"{mode_name} ({selection}): LOST -₹{stake:.2f}"

        conn.execute("UPDATE users SET balance = ? WHERE id = ?", (new_bal, u["id"]))
        conn.execute(
            """
            INSERT INTO rounds_history (user_id, mode_name, selection, stake, multiplier, payout, net_change, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (u["id"], mode_name, selection, stake, mult, payout, net, status),
        )
        conn.commit()
        return jsonify({"message": msg})
    finally:
        conn.close()


@app.post("/api/spin")
def api_spin():
    conn = get_db()
    try:
        u = get_user(conn)
        if not u:
            return jsonify({"error": "Login required."}), 401
        now = int(time.time())
        if now - int(u["last_spin_ts"] or 0) < 86400:
            return jsonify({"error": "24h spin already claimed."}), 429
        rewards = [25.0, 50.0, 100.0, 200.0]
        prize = rewards[(now + int(u["id"])) % len(rewards)]
        new_bal = round(float(u["balance"]) + prize, 2)
        conn.execute("UPDATE users SET balance = ?, last_spin_ts = ? WHERE id = ?", (new_bal, now, u["id"]))
        conn.execute(
            """
            INSERT INTO rounds_history (user_id, mode_name, selection, stake, multiplier, payout, net_change, status)
            VALUES (?, '24h Spin', 'Free Spin', 0, 1.0, ?, ?, 'SPIN_WIN')
            """,
            (u["id"], prize, prize),
        )
        conn.commit()
        return jsonify({"message": f"Spin Won: +₹{prize:.0f}!"})
    finally:
        conn.close()


@app.post("/api/redeem")
def api_redeem():
    data = request.get_json(force=True) or {}
    code = str(data.get("code", "")).strip().upper()
    catalog = {"CLUB100": 100.0, "BONUS50": 50.0}
    if code not in catalog:
        return jsonify({"error": "Invalid gift code."}), 400

    conn = get_db()
    try:
        u = get_user(conn)
        if not u:
            return jsonify({"error": "Login required."}), 401
        already = conn.execute(
            "SELECT id FROM redeemed_codes WHERE user_id = ? AND code_norm = ?",
            (u["id"], code),
        ).fetchone()
        if already:
            return jsonify({"error": "Code already redeemed."}), 400

        amt = catalog[code]
        new_bal = round(float(u["balance"]) + amt, 2)
        conn.execute("UPDATE users SET balance = ? WHERE id = ?", (new_bal, u["id"]))
        conn.execute("INSERT INTO redeemed_codes (user_id, code_norm, reward) VALUES (?, ?, ?)", (u["id"], code, amt))
        conn.execute(
            """
            INSERT INTO rounds_history (user_id, mode_name, selection, stake, multiplier, payout, net_change, status)
            VALUES (?, 'Gift Code', ?, 0, 1.0, ?, ?, 'REDEEMED')
            """,
            (u["id"], code, amt, amt),
        )
        conn.commit()
        return jsonify({"message": f"Redeemed {code}: +₹{amt:.0f}"})
    finally:
        conn.close()


@app.post("/api/wallet")
def api_wallet():
    data = request.get_json(force=True) or {}
    action = str(data.get("action", "topup"))
    amt = float(data.get("amount", 0))
    if amt <= 0:
        return jsonify({"error": "Invalid amount."}), 400

    conn = get_db()
    try:
        u = get_user(conn)
        if not u:
            return jsonify({"error": "Login required."}), 401
        if action == "withdraw":
            if amt > float(u["balance"]):
                return jsonify({"error": "Insufficient balance."}), 400
            new_bal = round(float(u["balance"]) - amt, 2)
            conn.execute("UPDATE users SET balance = ? WHERE id = ?", (new_bal, u["id"]))
            conn.execute(
                """
                INSERT INTO rounds_history (user_id, mode_name, selection, stake, multiplier, payout, net_change, status)
                VALUES (?, 'Demo Withdraw', 'Wallet', ?, 1.0, 0, ?, 'WITHDRAWN')
                """,
                (u["id"], amt, -amt),
            )
            conn.commit()
            return jsonify({"message": f"₹{amt:.0f} demo withdraw recorded."})
        else:
            new_bal = round(float(u["balance"]) + amt, 2)
            conn.execute("UPDATE users SET balance = ? WHERE id = ?", (new_bal, u["id"]))
            conn.execute(
                """
                INSERT INTO rounds_history (user_id, mode_name, selection, stake, multiplier, payout, net_change, status)
                VALUES (?, 'Demo Top-up', 'Wallet', 0, 1.0, ?, ?, 'CREDITED')
                """,
                (u["id"], amt, amt),
            )
            conn.commit()
            return jsonify({"message": f"+₹{amt:.0f} demo credit added."})
    finally:
        conn.close()
