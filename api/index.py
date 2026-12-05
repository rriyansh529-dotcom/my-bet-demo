import os
import sqlite3
from flask import Flask, request, jsonify, render_template_string, session
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "green-lobby-demo-secret-2026")
DB_FILE = "/tmp/green_lobby_demo.db"


def get_db():
    conn = sqlite3.connect(DB_FILE, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            uid TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            balance REAL NOT NULL DEFAULT 500.0,
            bonus REAL NOT NULL DEFAULT 0.0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            kind TEXT NOT NULL,
            title TEXT NOT NULL,
            amount REAL NOT NULL,
            status TEXT NOT NULL DEFAULT 'SUCCESS',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    return conn


def current_user(conn):
    uid = session.get("user_id")
    if not uid:
        return None
    return conn.execute(
        "SELECT id, uid, email, phone, balance, bonus FROM users WHERE id = ?",
        (uid,),
    ).fetchone()


HTML_TEMPLATE = r"""
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>WinHub — Demo Gaming & Rewards Lobby</title>
  <style>
    :root {
      --bg: #f4f6f8;
      --white: #ffffff;
      --green: #16a34a;
      --green-dark: #15803d;
      --green-soft: #dcfce7;
      --text: #111827;
      --muted: #6b7280;
      --border: #e5e7eb;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; }
    body { background: var(--bg); color: var(--text); min-height: 100vh; padding-bottom: 88px; }

    /* Top Notice Bar */
    .notice-bar {
      background: #ffffff; border-bottom: 1px solid var(--border);
      padding: 8px 12px; display: flex; align-items: center; justify-content: space-between; gap: 8px;
      font-size: 0.76rem; color: var(--text);
    }
    .pill-btn {
      background: var(--green); color: #fff; border: none; border-radius: 999px;
      padding: 4px 11px; font-weight: 700; font-size: 0.72rem; cursor: pointer; white-space: nowrap;
    }

    .container { max-width: 520px; margin: 0 auto; padding: 10px 12px; display: grid; gap: 12px; }

    /* Promo & Quick Cards */
    .banner-hero {
      background: linear-gradient(135deg, #16a34a 0%, #0f766e 100%);
      color: #fff; border-radius: 14px; padding: 16px;
      display: flex; justify-content: space-between; align-items: center; gap: 10px;
    }
    .banner-hero h1 { font-size: 1.15rem; margin-bottom: 4px; }
    .banner-hero p { font-size: 0.8rem; opacity: 0.92; }
    .btn-white {
      background: #fff; color: var(--green-dark); border: none; border-radius: 999px;
      padding: 8px 13px; font-weight: 800; font-size: 0.78rem; cursor: pointer; white-space: nowrap;
    }

    .quick-cards { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
    .q-card {
      border-radius: 12px; padding: 12px; color: #111827; font-weight: 800; font-size: 0.9rem;
      display: flex; flex-direction: column; justify-content: space-between; min-height: 76px;
      border: 1px solid var(--border); cursor: pointer;
    }
    .q-wheel { background: linear-gradient(135deg, #dbeafe, #ede9fe); }
    .q-bonus { background: linear-gradient(135deg, #dcfce7, #fef9c3); }
    .q-sub { font-size: 0.72rem; font-weight: 600; color: #374151; margin-top: 4px; }

    /* Category Tabs */
    .cat-tabs {
      display: flex; gap: 16px; overflow-x: auto; padding: 6px 2px;
      border-bottom: 1px solid var(--border); scrollbar-width: none;
    }
    .cat-tabs::-webkit-scrollbar { display: none; }
    .cat-tab {
      background: none; border: none; font-size: 0.9rem; font-weight: 700; color: var(--muted);
      padding-bottom: 6px; cursor: pointer; white-space: nowrap;
    }
    .cat-tab.active { color: var(--green); border-bottom: 2.5px solid var(--green); }

    /* Section & Game Grid */
    .sec-head { display: flex; justify-content: space-between; align-items: center; }
    .sec-head h3 { font-size: 0.95rem; font-weight: 800; display: flex; align-items: center; gap: 6px; }
    .all-chip {
      background: #fff; border: 1px solid var(--border); color: var(--muted);
      border-radius: 8px; padding: 3px 9px; font-size: 0.74rem; font-weight: 700; cursor: pointer;
    }

    .game-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 9px; }
    .game-card {
      background: #fff; border: 1px solid var(--border); border-radius: 12px;
      overflow: hidden; cursor: pointer; transition: transform 0.12s ease;
    }
    .game-card:active { transform: scale(0.98); }
    .game-art {
      height: 84px; display: flex; align-items: center; justify-content: center;
      font-weight: 900; color: #fff; font-size: 0.88rem; text-align: center; padding: 6px;
    }
    .g-1 { background: linear-gradient(135deg, #10b981, #0284c7); }
    .g-2 { background: linear-gradient(135deg, #a855f7, #ec4899); }
    .g-3 { background: linear-gradient(135deg, #f97316, #ef4444); }
    .g-4 { background: linear-gradient(135deg, #16a34a, #15803d); }
    .g-5 { background: linear-gradient(135deg, #2563eb, #1d4ed8); }
    .g-6 { background: linear-gradient(135deg, #d97706, #92400e); }
    .game-meta { padding: 7px 8px; }
    .game-name { font-size: 0.78rem; font-weight: 800; color: var(--text); }
    .game-cat { font-size: 0.68rem; color: var(--muted); }

    /* Cards for Activity, Agency, Account */
    .card {
      background: #fff; border: 1px solid var(--border); border-radius: 14px;
      padding: 14px; display: grid; gap: 10px;
    }
    .green-stat-box {
      background: linear-gradient(135deg, #22c55e, #16a34a); color: #fff;
      border-radius: 14px; padding: 16px; text-align: center; display: grid; gap: 8px;
    }
    .two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
    .mini-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; text-align: center; }
    .mini-item { font-size: 0.72rem; font-weight: 700; color: #374151; cursor: pointer; }
    .mini-icon {
      width: 44px; height: 44px; margin: 0 auto 5px; border-radius: 12px;
      background: var(--green-soft); color: var(--green-dark);
      display: flex; align-items: center; justify-content: center; font-size: 1.15rem;
    }

    .action-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; text-align: center; }
    .act-btn {
      background: #f9fafb; border: 1px solid var(--border); border-radius: 10px;
      padding: 9px 4px; font-size: 0.72rem; font-weight: 700; cursor: pointer;
    }
    .history-row {
      display: flex; justify-content: space-between; align-items: center;
      padding: 9px 10px; background: #f9fafb; border-radius: 10px; font-size: 0.78rem;
    }

    /* Bottom Navigation with Center Wheel */
    .bottom-bar {
      position: fixed; left: 0; right: 0; bottom: 0; height: 64px; z-index: 40;
      background: #fff; border-top: 1px solid var(--border);
      display: grid; grid-template-columns: repeat(5, 1fr); align-items: center;
    }
    .b-btn {
      background: none; border: none; color: var(--muted);
      display: flex; flex-direction: column; align-items: center; justify-content: center;
      gap: 2px; font-size: 0.68rem; font-weight: 700; cursor: pointer;
    }
    .b-btn.active { color: var(--green); }
    .center-wheel-btn {
      position: relative; top: -12px;
      background: linear-gradient(135deg, #22c55e, #15803d);
      color: #fff; border: 3px solid #fff; border-radius: 999px;
      padding: 8px 6px; font-size: 0.68rem; font-weight: 900;
      box-shadow: 0 6px 16px rgba(21,128,61,0.35); cursor: pointer;
      display: flex; flex-direction: column; align-items: center;
    }

    /* Modal & Toast */
    .modal {
      display: none; position: fixed; inset: 0; z-index: 60;
      background: rgba(0,0,0,0.55); align-items: center; justify-content: center; padding: 14px;
    }
    .modal.open { display: flex; }
    .modal-card {
      background: #fff; border-radius: 16px; width: 100%; max-width: 400px;
      padding: 16px; display: grid; gap: 10px;
    }
    input {
      width: 100%; border: 1px solid var(--border); border-radius: 10px;
      padding: 10px; font-size: 0.88rem; outline: none;
    }
    .btn-green-block {
      width: 100%; background: var(--green); color: #fff; border: none;
      border-radius: 10px; padding: 11px; font-weight: 800; font-size: 0.9rem; cursor: pointer;
    }
    .btn-outline-block {
      width: 100%; background: #fff; color: var(--text); border: 1px solid var(--border);
      border-radius: 10px; padding: 10px; font-weight: 700; font-size: 0.86rem; cursor: pointer;
    }
    .toast {
      position: fixed; top: 54px; left: 50%; transform: translateX(-50%); z-index: 70;
      background: #111827; color: #fff; padding: 9px 14px; border-radius: 999px;
      font-size: 0.78rem; font-weight: 700; display: none; white-space: nowrap;
    }
  </style>
</head>
<body>
  <div class="notice-bar">
    <span>🔊 Welcome to WinHub Demo Lobby! Virtual balance & rewards for testing.</span>
    <button class="pill-btn" onclick="openAuthModal()">Login / Sign up</button>
  </div>

  <div class="toast" id="toast"></div>

  <!-- TAB 1: HOME -->
  <div class="container" id="tab-home">
    <div class="banner-hero">
      <div>
        <h1>Demo Bonus & Instant Lobby</h1>
        <p id="homeBalanceLine">Sign in to save Gmail, mobile & wallet in demo DB.</p>
      </div>
      <button class="btn-white" onclick="claimDemoBonus(50, 'Welcome Bonus')">+ ₹50 Claim</button>
    </div>

    <div class="quick-cards">
      <div class="q-card q-wheel" onclick="spinWheel()">
        <div>🎡 Wheel of fortune</div>
        <div class="q-sub">Spin for demo coins →</div>
      </div>
      <div class="q-card q-bonus" onclick="switchTab('activity')">
        <div>💎 Welcome Bonus</div>
        <div class="q-sub">Daily & mission rewards →</div>
      </div>
    </div>

    <div class="cat-tabs" id="catTabs">
      <button class="cat-tab active" onclick="setCategory('Lobby', this)">Lobby</button>
      <button class="cat-tab" onclick="setCategory('Slots', this)">Slots</button>
      <button class="cat-tab" onclick="setCategory('Lottery', this)">Lottery</button>
      <button class="cat-tab" onclick="setCategory('Sports', this)">Sports</button>
      <button class="cat-tab" onclick="setCategory('Casino', this)">Casino</button>
    </div>

    <div class="sec-head">
      <h3 id="gamesHeading">🎮 Lobby Games</h3>
      <button class="all-chip" onclick="setCategory('All', null)">All ›</button>
    </div>
    <div class="game-grid" id="gamesGrid"></div>
  </div>

  <!-- TAB 2: ACTIVITY -->
  <div class="container" id="tab-activity" style="display:none;">
    <div class="green-stat-box">
      <div style="font-size:0.85rem;opacity:0.9;">Activity & Bonus Center</div>
      <div class="two-col" style="margin-top:4px;">
        <div>
          <div style="font-size:1.1rem;font-weight:900;" id="actTodayBonus">₹0.00</div>
          <div style="font-size:0.74rem;opacity:0.9;">Today's bonus</div>
        </div>
        <div>
          <div style="font-size:1.1rem;font-weight:900;" id="actTotalBonus">₹0.00</div>
          <div style="font-size:0.74rem;opacity:0.9;">Total bonus</div>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="mini-grid">
        <div class="mini-item" onclick="claimDemoBonus(25, 'Activity Award')"><div class="mini-icon">🏅</div>Activity</div>
        <div class="mini-item" onclick="claimDemoBonus(40, 'Invitation Bonus')"><div class="mini-icon">👥</div>Invite</div>
        <div class="mini-item" onclick="claimDemoBonus(15, 'Rebate Bonus')"><div class="mini-icon">💰</div>Rebate</div>
        <div class="mini-item" onclick="claimDemoBonus(100, 'Jackpot Bonus')"><div class="mini-icon">🏆</div>Jackpot</div>
      </div>
    </div>

    <div class="two-col">
      <div class="card" style="cursor:pointer;" onclick="claimDemoBonus(30, 'Gift Code Reward')">
        <strong>🎁 Gifts</strong>
        <span style="font-size:0.76rem;color:var(--muted);">Tap to claim instant demo gift</span>
      </div>
      <div class="card" style="cursor:pointer;" onclick="claimDemoBonus(20, 'Attendance Bonus')">
        <strong>📅 Attendance bonus</strong>
        <span style="font-size:0.76rem;color:var(--muted);">Daily check-in demo reward</span>
      </div>
    </div>
  </div>

  <!-- TAB 3: PROMOTION / AGENCY -->
  <div class="container" id="tab-promotion" style="display:none;">
    <div class="green-stat-box">
      <div style="font-size:1.4rem;font-weight:900;" id="promoCommission">0</div>
      <div style="font-size:0.8rem;opacity:0.95;">Yesterday's total commission (Demo)</div>
    </div>

    <div class="card">
      <div class="two-col" style="text-align:center;">
        <div>
          <div style="font-weight:800;font-size:0.84rem;color:var(--green-dark);margin-bottom:8px;">Direct subordinates</div>
          <div style="font-weight:800;">0</div><div style="font-size:0.72rem;color:var(--muted);margin-bottom:6px;">Number of register</div>
          <div style="font-weight:800;">0</div><div style="font-size:0.72rem;color:var(--muted);">Deposit number</div>
        </div>
        <div>
          <div style="font-weight:800;font-size:0.84rem;color:var(--green-dark);margin-bottom:8px;">Team subordinates</div>
          <div style="font-weight:800;">0</div><div style="font-size:0.72rem;color:var(--muted);margin-bottom:6px;">Number of register</div>
          <div style="font-weight:800;">0</div><div style="font-size:0.72rem;color:var(--muted);">Deposit number</div>
        </div>
      </div>
      <button class="btn-green-block" onclick="copyInvite()">INVITATION LINK</button>
      <div style="display:flex;justify-content:space-between;align-items:center;font-size:0.82rem;padding-top:4px;">
        <span style="color:var(--muted);">Invitation code</span>
        <strong id="inviteCodeText" onclick="copyInvite()" style="cursor:pointer;">799686283292 📋</strong>
      </div>
    </div>
  </div>

  <!-- TAB 4: ACCOUNT -->
  <div class="container" id="tab-account" style="display:none;">
    <div class="green-stat-box" style="text-align:left;">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <div>
          <div style="font-weight:900;font-size:1rem;" id="accEmail">GUEST USER</div>
          <div style="font-size:0.76rem;opacity:0.92;" id="accMeta">UID: 000000 • Mobile: -</div>
        </div>
        <button class="btn-white" onclick="openAuthModal()">Login / Register</button>
      </div>
    </div>

    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <div>
          <div style="font-size:0.78rem;color:var(--muted);">Total balance</div>
          <div style="font-size:1.35rem;font-weight:900;" id="accBalance">₹0.00</div>
        </div>
        <button class="pill-btn" style="padding:8px 14px;font-size:0.8rem;" onclick="demoDeposit(500)">+ ₹500 Deposit</button>
      </div>

      <div class="action-grid">
        <button class="act-btn" onclick="demoDeposit(500)">💳<br/>Deposit</button>
        <button class="act-btn" onclick="demoWithdraw(100)">🏦<br/>Withdraw</button>
        <button class="act-btn" onclick="claimDemoBonus(50, 'VIP Reward')">👑<br/>VIP</button>
        <button class="act-btn" onclick="demoLogout()">🚪<br/>Logout</button>
      </div>
    </div>

    <div class="card">
      <strong style="font-size:0.9rem;">📜 Recent Demo Transactions</strong>
      <div id="txList" style="display:grid;gap:7px;">
        <div style="font-size:0.8rem;color:var(--muted);">No transactions yet.</div>
      </div>
    </div>
  </div>

  <!-- BOTTOM BAR -->
  <nav class="bottom-bar">
    <button class="b-btn active" id="nav-home" onclick="switchTab('home')"><span>🎮</span><span>Home</span></button>
    <button class="b-btn" id="nav-activity" onclick="switchTab('activity')"><span>🎁</span><span>Activity</span></button>
    <button class="center-wheel-btn" onclick="spinWheel()"><span>🎡</span><span>Get ₹500</span></button>
    <button class="b-btn" id="nav-promotion" onclick="switchTab('promotion')"><span>💎</span><span>Promotion</span></button>
    <button class="b-btn" id="nav-account" onclick="switchTab('account')"><span>👤</span><span>Account</span></button>
  </nav>

  <!-- AUTH MODAL (REGISTER WITH GMAIL + MOBILE + PASSWORD OR LOGIN) -->
  <div class="modal" id="authModal">
    <div class="modal-card">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <strong id="authTitle">Register / Log in</strong>
        <button class="all-chip" onclick="closeAuthModal()">✕</button>
      </div>

      <div class="two-col">
        <button class="btn-outline-block" id="btnModeReg" onclick="setAuthMode('reg')">Registration</button>
        <button class="btn-outline-block" id="btnModeLogin" onclick="setAuthMode('login')">Log in</button>
      </div>

      <div id="boxReg" style="display:grid;gap:8px;">
        <input id="regEmail" type="email" placeholder="Gmail / Email address*" />
        <input id="regPhone" type="tel" placeholder="Mobile number*" />
        <input id="regPass" type="password" placeholder="Password*" />
        <button class="btn-green-block" onclick="doRegister()">Create Account</button>
      </div>

      <div id="boxLogin" style="display:none;gap:8px;">
        <input id="loginEmail" type="email" placeholder="Gmail / Email address*" />
        <input id="loginPass" type="password" placeholder="Password*" />
        <button class="btn-green-block" onclick="doLogin()">Log in</button>
      </div>
    </div>
  </div>

  <script>
    const GAMES = [
      { name: "5D Lottery", cat: "Lottery", artClass: "g-1", stake: 50, mult: 1.9 },
      { name: "TRX Wingo", cat: "Lottery", artClass: "g-2", stake: 50, mult: 1.95 },
      { name: "Moto Racing", cat: "Lottery", artClass: "g-3", stake: 50, mult: 2.0 },
      { name: "Cricket & Sports", cat: "Sports", artClass: "g-4", stake: 100, mult: 1.85 },
      { name: "Slots Spin", cat: "Slots", artClass: "g-5", stake: 50, mult: 2.1 },
      { name: "Live Casino", cat: "Casino", artClass: "g-6", stake: 100, mult: 1.92 }
    ];

    let state = { user: null, txs: [] };
    let selectedCat = "Lobby";

    function toast(msg) {
      const el = document.getElementById("toast");
      el.textContent = msg;
      el.style.display = "block";
      clearTimeout(window._t);
      window._t = setTimeout(() => { el.style.display = "none"; }, 2600);
    }

    function openAuthModal() {
      document.getElementById("authModal").classList.add("open");
      setAuthMode("reg");
    }

    function closeAuthModal() {
      document.getElementById("authModal").classList.remove("open");
    }

    function setAuthMode(mode) {
      document.getElementById("boxReg").style.display = mode === "reg" ? "grid" : "none";
      document.getElementById("boxLogin").style.display = mode === "login" ? "grid" : "none";
    }

    function switchTab(tab) {
      ["home", "activity", "promotion", "account"].forEach(t => {
        document.getElementById("tab-" + t).style.display = t === tab ? "grid" : "none";
        const nav = document.getElementById("nav-" + t);
        if (nav) nav.classList.toggle("active", t === tab);
      });
    }

    function setCategory(cat, btn) {
      selectedCat = cat;
      if (btn) {
        document.querySelectorAll(".cat-tab").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
      }
      document.getElementById("gamesHeading").textContent = `🎮 ${cat} Games`;
      renderGames();
    }

    function renderGames() {
      const list = (selectedCat === "Lobby" || selectedCat === "All")
        ? GAMES
        : GAMES.filter(g => g.cat === selectedCat);
      document.getElementById("gamesGrid").innerHTML = list.map(g => `
        <div class="game-card" onclick="playGame('${g.name}', ${g.stake}, ${g.mult})">
          <div class="game-art ${g.artClass}">${g.name}</div>
          <div class="game-meta">
            <div class="game-name">${g.name}</div>
            <div class="game-cat">${g.cat} • Demo ₹${g.stake}</div>
          </div>
        </div>
      `).join("");
    }

    function renderAll() {
      const u = state.user;
      if (u) {
        document.getElementById("homeBalanceLine").textContent = `Balance: ₹${Number(u.balance).toFixed(2)} • ${u.email}`;
        document.getElementById("accEmail").textContent = u.email.toUpperCase();
        document.getElementById("accMeta").textContent = `UID: ${u.uid} • Mobile: ${u.phone}`;
        document.getElementById("accBalance").textContent = `₹${Number(u.balance).toFixed(2)}`;
        document.getElementById("actTodayBonus").textContent = `₹${Number(u.bonus).toFixed(2)}`;
        document.getElementById("actTotalBonus").textContent = `₹${Number(u.bonus).toFixed(2)}`;
      } else {
        document.getElementById("homeBalanceLine").textContent = "Sign in to save Gmail, mobile & wallet in demo DB.";
        document.getElementById("accEmail").textContent = "GUEST USER";
        document.getElementById("accMeta").textContent = "UID: 000000 • Mobile: -";
        document.getElementById("accBalance").textContent = "₹0.00";
        document.getElementById("actTodayBonus").textContent = "₹0.00";
        document.getElementById("actTotalBonus").textContent = "₹0.00";
      }

      const txBox = document.getElementById("txList");
      if (!state.txs.length) {
        txBox.innerHTML = `<div style="font-size:0.8rem;color:var(--muted);">No transactions yet.</div>`;
      } else {
        txBox.innerHTML = state.txs.map(t => `
          <div class="history-row">
            <div>
              <strong>${t.title}</strong><br/>
              <span style="color:var(--muted);font-size:0.72rem;">${t.kind}</span>
            </div>
            <strong style="color:${Number(t.amount) >= 0 ? '#15803d' : '#dc2626'};">
              ${Number(t.amount) >= 0 ? '+' : ''}₹${Number(t.amount).toFixed(2)}
            </strong>
          </div>
        `).join("");
      }
    }

    async function refreshState() {
      const res = await fetch("/api/state");
      const data = await res.json();
      state.user = data.user || null;
      state.txs = data.txs || [];
      renderAll();
    }

    async function doRegister() {
      const email = document.getElementById("regEmail").value.trim();
      const phone = document.getElementById("regPhone").value.trim();
      const password = document.getElementById("regPass").value;
      const res = await fetch("/api/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, phone, password })
      });
      const data = await res.json();
      if (!res.ok) return toast(data.error || "Registration failed");
      closeAuthModal();
      toast("Registered & logged in!");
      refreshState();
    }

    async function doLogin() {
      const email = document.getElementById("loginEmail").value.trim();
      const password = document.getElementById("loginPass").value;
      const res = await fetch("/api/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password })
      });
      const data = await res.json();
      if (!res.ok) return toast(data.error || "Login failed");
      closeAuthModal();
      toast("Logged in!");
      refreshState();
    }

    async function demoLogout() {
      await fetch("/api/logout", { method: "POST" });
      toast("Logged out");
      refreshState();
    }

    async function claimDemoBonus(amount, title) {
      const res = await fetch("/api/bonus", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ amount, title })
      });
      const data = await res.json();
      if (!res.ok) return toast(data.error || "Login first");
      toast(data.message);
      refreshState();
    }

    async function spinWheel() {
      const rewards = [25, 50, 100, 150, 500];
      const pick = rewards[Math.floor(Math.random() * rewards.length)];
      await claimDemoBonus(pick, `Lucky Wheel (${pick})`);
    }

    async function demoDeposit(amount) {
      const res = await fetch("/api/deposit", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ amount })
      });
      const data = await res.json();
      if (!res.ok) return toast(data.error || "Login first");
      toast(data.message);
      refreshState();
    }

    async function demoWithdraw(amount) {
      const res = await fetch("/api/withdraw", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ amount })
      });
      const data = await res.json();
      if (!res.ok) return toast(data.error || "Withdraw failed");
      toast(data.message);
      refreshState();
    }

    async function playGame(name, stake, mult) {
      const res = await fetch("/api/play", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, stake, mult })
      });
      const data = await res.json();
      if (!res.ok) return toast(data.error || "Login first");
      toast(data.message);
      refreshState();
    }

    function copyInvite() {
      const code = document.getElementById("inviteCodeText").textContent.replace("📋", "").trim();
      navigator.clipboard?.writeText(code);
      toast("Invite code copied: " + code);
    }

    renderGames();
    refreshState();
  </script>
</body>
</html>
"""


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def index(path):
    return render_template_string(HTML_TEMPLATE)


@app.get("/api/state")
def api_state():
    conn = get_db()
    try:
        user = current_user(conn)
        txs = []
        if user:
            txs = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM transactions WHERE user_id = ? ORDER BY id DESC LIMIT 25",
                    (user["id"],),
                ).fetchall()
            ]
        return jsonify({
            "user": dict(user) if user else None,
            "txs": txs,
        })
    finally:
        conn.close()


@app.post("/api/register")
def api_register():
    data = request.get_json(force=True) or {}
    email = str(data.get("email", "")).strip().lower()
    phone = str(data.get("phone", "")).strip()
    password = str(data.get("password", ""))

    if "@" not in email or "." not in email:
        return jsonify({"error": "Valid Gmail / Email daalein."}), 400
    if len(phone) < 7:
        return jsonify({"error": "Valid mobile number daalein."}), 400
    if len(password) < 4:
        return jsonify({"error": "Password kam se kam 4 characters ka ho."}), 400

    conn = get_db()
    try:
        if conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone():
            return jsonify({"error": "Yeh Gmail pehle se registered hai. Log in karein."}), 400

        uid = str(100000 + (conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"] * 137) % 899999)
        pw_hash = generate_password_hash(password)
        cur = conn.execute(
            "INSERT INTO users (uid, email, phone, password_hash, balance, bonus) VALUES (?, ?, ?, ?, 500.0, 50.0)",
            (uid, email, phone, pw_hash),
        )
        user_id = cur.lastrowid
        conn.execute(
            "INSERT INTO transactions (user_id, kind, title, amount) VALUES (?, 'BONUS', 'Signup Demo Bonus', 500.0)",
            (user_id,),
        )
        conn.commit()
        session["user_id"] = user_id
        return jsonify({"message": "Registered successfully."})
    finally:
        conn.close()


@app.post("/api/login")
def api_login():
    data = request.get_json(force=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    conn = get_db()
    try:
        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not user or not check_password_hash(user["password_hash"], password):
            return jsonify({"error": "Galat Gmail ya password."}), 401
        session["user_id"] = user["id"]
        return jsonify({"message": "Logged in."})
    finally:
        conn.close()


@app.post("/api/logout")
def api_logout():
    session.pop("user_id", None)
    return jsonify({"message": "Logged out."})


@app.post("/api/bonus")
def api_bonus():
    data = request.get_json(force=True) or {}
    amount = float(data.get("amount", 25))
    title = str(data.get("title", "Demo Bonus")).strip() or "Demo Bonus"
    if amount <= 0 or amount > 2000:
        return jsonify({"error": "Invalid bonus amount."}), 400

    conn = get_db()
    try:
        user = current_user(conn)
        if not user:
            return jsonify({"error": "Pehle Register ya Log in karein."}), 401
        conn.execute(
            "UPDATE users SET balance = balance + ?, bonus = bonus + ? WHERE id = ?",
            (amount, amount, user["id"]),
        )
        conn.execute(
            "INSERT INTO transactions (user_id, kind, title, amount) VALUES (?, 'BONUS', ?, ?)",
            (user["id"], title, amount),
        )
        conn.commit()
        return jsonify({"message": f"+₹{amount:.0f} {title} added!"})
    finally:
        conn.close()


@app.post("/api/deposit")
def api_deposit():
    data = request.get_json(force=True) or {}
    amount = float(data.get("amount", 500))
    if amount <= 0:
        return jsonify({"error": "Invalid amount."}), 400

    conn = get_db()
    try:
        user = current_user(conn)
        if not user:
            return jsonify({"error": "Pehle Register ya Log in karein."}), 401
        conn.execute("UPDATE users SET balance = balance + ? WHERE id = ?", (amount, user["id"]))
        conn.execute(
            "INSERT INTO transactions (user_id, kind, title, amount) VALUES (?, 'DEPOSIT', 'Demo Deposit', ?)",
            (user["id"], amount),
        )
        conn.commit()
        return jsonify({"message": f"+₹{amount:.0f} demo deposit added."})
    finally:
        conn.close()


@app.post("/api/withdraw")
def api_withdraw():
    data = request.get_json(force=True) or {}
    amount = float(data.get("amount", 100))
    if amount <= 0:
        return jsonify({"error": "Invalid amount."}), 400

    conn = get_db()
    try:
        user = current_user(conn)
        if not user:
            return jsonify({"error": "Pehle Register ya Log in karein."}), 401
        if amount > user["balance"]:
            return jsonify({"error": "Insufficient demo balance."}), 400
        conn.execute("UPDATE users SET balance = balance - ? WHERE id = ?", (amount, user["id"]))
        conn.execute(
            "INSERT INTO transactions (user_id, kind, title, amount) VALUES (?, 'WITHDRAW', 'Demo Withdraw', ?)",
            (user["id"], -amount),
        )
        conn.commit()
        return jsonify({"message": f"₹{amount:.0f} demo withdraw recorded."})
    finally:
        conn.close()


@app.post("/api/play")
def api_play():
    data = request.get_json(force=True) or {}
    name = str(data.get("name", "Demo Game")).strip()
    stake = float(data.get("stake", 50))
    mult = float(data.get("mult", 1.9))
    if stake <= 0 or mult <= 1:
        return jsonify({"error": "Invalid round."}), 400

    conn = get_db()
    try:
        user = current_user(conn)
        if not user:
            return jsonify({"error": "Pehle Register ya Log in karein."}), 401
        if stake > user["balance"]:
            return jsonify({"error": "Insufficient demo balance."}), 400

        # Simple 50/50 demo outcome
        won = (int(user["balance"] * 100) + len(name) + len(str(user["id"]))) % 2 == 0
        if won:
            payout = round(stake * mult, 2)
            net = round(payout - stake, 2)
            conn.execute("UPDATE users SET balance = balance + ? WHERE id = ?", (net, user["id"]))
            conn.execute(
                "INSERT INTO transactions (user_id, kind, title, amount) VALUES (?, 'WIN', ?, ?)",
                (user["id"], f"{name} Win ({mult}x)", net),
            )
            msg = f"{name}: WON +₹{net:.2f}!"
        else:
            conn.execute("UPDATE users SET balance = balance - ? WHERE id = ?", (stake, user["id"]))
            conn.execute(
                "INSERT INTO transactions (user_id, kind, title, amount) VALUES (?, 'PLAY', ?, ?)",
                (user["id"], f"{name} Round", -stake),
            )
            msg = f"{name}: Round -₹{stake:.2f}"
        conn.commit()
        return jsonify({"message": msg})
    finally:
        conn.close()
