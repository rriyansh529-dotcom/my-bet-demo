import os
import sqlite3
import time
from flask import Flask, request, jsonify, render_template_string, session
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "velvet-bet-club-secret-2026")
DB_FILE = "/tmp/velvet_bet_club.db"


def get_db():
    conn = sqlite3.connect(DB_FILE, timeout=15, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            uid TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            phone TEXT NOT NULL,
            invite_code TEXT NOT NULL,
            referred_by TEXT DEFAULT '',
            credit REAL NOT NULL DEFAULT 2500.0,
            vip_xp INTEGER NOT NULL DEFAULT 120,
            last_spin_ts INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS bets_ledger (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            game_name TEXT NOT NULL,
            category TEXT NOT NULL,
            stake REAL NOT NULL,
            multiplier REAL NOT NULL,
            payout REAL NOT NULL,
            net_change REAL NOT NULL,
            status TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS custom_games (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            min_bet REAL NOT NULL DEFAULT 10.0,
            multiplier REAL NOT NULL DEFAULT 1.95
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
    elapsed = now - int(row["last_spin_ts"] or 0)
    cooldown_sec = 86400
    remaining = max(0, cooldown_sec - elapsed)
    return {
        "id": row["id"],
        "uid": row["uid"],
        "email": row["email"],
        "phone": row["phone"],
        "invite_code": row["invite_code"],
        "referred_by": row["referred_by"],
        "credit": round(float(row["credit"]), 2),
        "vip_xp": int(row["vip_xp"]),
        "can_spin": remaining == 0,
        "spin_remaining_sec": remaining,
    }


HTML_PAGE = r"""
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>VELVET CLUB — 50+ Games & Sports Arena</title>
  <style>
    :root {
      --bg: #09070e;
      --surface: #14101f;
      --surface-2: #1e182e;
      --surface-3: #2a2140;
      --pink: #ff2e93;
      --gold: #fbbf24;
      --cyan: #22d3ee;
      --green: #22c55e;
      --red: #ef4444;
      --text: #f8fafc;
      --muted: #a1a1aa;
      --border: rgba(255,255,255,0.09);
    }
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; }
    body { background: var(--bg); color: var(--text); min-height: 100vh; padding-bottom: 84px; }

    /* Splash & 1s Loader */
    #splashScreen {
      position: fixed; inset: 0; z-index: 100;
      background: radial-gradient(circle at top, #3b0d38 0%, #09070e 70%);
      display: flex; flex-direction: column; align-items: center; justify-content: center;
      padding: 20px; text-align: center; transition: opacity 0.35s ease;
    }
    .splash-card {
      width: 100%; max-width: 380px;
      background: rgba(20, 16, 31, 0.85);
      border: 1px solid rgba(255, 46, 147, 0.35);
      border-radius: 22px; padding: 18px;
      box-shadow: 0 20px 60px rgba(255, 46, 147, 0.22);
    }
    .loader-bar {
      width: 100%; height: 6px; background: var(--surface-3);
      border-radius: 999px; overflow: hidden; margin-top: 14px;
    }
    .loader-fill {
      height: 100%; width: 0%;
      background: linear-gradient(90deg, var(--pink), var(--gold));
      animation: load1s 1s linear forwards;
    }
    @keyframes load1s { from { width: 0%; } to { width: 100%; } }

    /* Auth Screen */
    #authScreen {
      display: none; min-height: 100vh; padding: 18px;
      align-items: center; justify-content: center;
      background: radial-gradient(circle at top right, rgba(255,46,147,0.16), transparent 45%), var(--bg);
    }
    .auth-box {
      width: 100%; max-width: 420px; background: var(--surface);
      border: 1px solid var(--border); border-radius: 18px; padding: 20px;
      display: grid; gap: 14px;
    }
    .auth-brand { display: flex; justify-content: space-between; align-items: center; }
    .logo { font-weight: 900; font-size: 1.25rem; letter-spacing: 0.6px; }
    .logo span { color: var(--pink); }
    .pill-gold {
      background: rgba(251,191,36,0.14); color: var(--gold); border: 1px solid rgba(251,191,36,0.35);
      padding: 4px 10px; border-radius: 999px; font-size: 0.72rem; font-weight: 800;
    }
    .mode-switch { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
    .mode-btn {
      padding: 10px; border-radius: 10px; border: 1px solid var(--border);
      background: var(--surface-2); color: var(--muted); font-weight: 800; cursor: pointer;
    }
    .mode-btn.active { background: var(--pink); color: #fff; border-color: var(--pink); }
    .field-group { display: grid; gap: 10px; }
    input, select {
      width: 100%; background: var(--surface-2); color: var(--text);
      border: 1px solid var(--border); border-radius: 10px; padding: 11px 12px;
      font-size: 0.9rem; outline: none;
    }
    input:focus { border-color: var(--pink); }
    .btn-neon {
      width: 100%; background: linear-gradient(90deg, var(--pink), #e11d48);
      color: #fff; border: none; border-radius: 11px; padding: 12px;
      font-weight: 900; font-size: 0.94rem; cursor: pointer;
    }
    .btn-gold {
      background: var(--gold); color: #111; border: none; border-radius: 10px;
      padding: 9px 12px; font-weight: 800; font-size: 0.82rem; cursor: pointer;
    }
    .btn-ghost {
      background: var(--surface-2); color: var(--text); border: 1px solid var(--border);
      border-radius: 10px; padding: 9px 12px; font-weight: 700; font-size: 0.82rem; cursor: pointer;
    }

    /* Main App Shell */
    #appShell { display: none; }
    header.topbar {
      position: sticky; top: 0; z-index: 30;
      background: rgba(9, 7, 14, 0.92); backdrop-filter: blur(12px);
      border-bottom: 1px solid var(--border);
      padding: 10px 14px; display: flex; justify-content: space-between; align-items: center; gap: 8px;
    }
    .credit-chip {
      background: var(--surface-2); border: 1px solid rgba(251,191,36,0.35);
      border-radius: 999px; padding: 6px 12px; font-weight: 900; font-size: 0.86rem; color: var(--gold);
      display: flex; align-items: center; gap: 8px;
    }
    .container { max-width: 980px; margin: 0 auto; padding: 14px; display: grid; gap: 14px; }

    .welcome-banner {
      background: linear-gradient(125deg, #2d1138 0%, #161229 55%, #102336 100%);
      border: 1px solid rgba(255,46,147,0.28); border-radius: 16px; padding: 16px;
      display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px;
    }
    .welcome-banner h1 { font-size: 1.25rem; font-weight: 900; }
    .welcome-banner p { color: var(--muted); font-size: 0.84rem; margin-top: 3px; }

    .controls-row { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
    .cat-bar { display: flex; gap: 8px; overflow-x: auto; padding-bottom: 4px; scrollbar-width: none; }
    .cat-bar::-webkit-scrollbar { display: none; }
    .cat-pill {
      background: var(--surface); border: 1px solid var(--border); color: var(--muted);
      padding: 7px 13px; border-radius: 999px; font-size: 0.8rem; font-weight: 700;
      white-space: nowrap; cursor: pointer;
    }
    .cat-pill.active { background: var(--pink); color: #fff; border-color: var(--pink); }

    .games-grid {
      display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px;
    }
    @media (min-width: 640px) { .games-grid { grid-template-columns: repeat(4, 1fr); } }

    .g-card {
      background: var(--surface); border: 1px solid var(--border); border-radius: 14px;
      padding: 12px; display: flex; flex-direction: column; justify-content: space-between; gap: 10px;
      transition: transform 0.12s ease, border-color 0.12s ease;
    }
    .g-card:hover { transform: translateY(-2px); border-color: rgba(255,46,147,0.45); }
    .g-badge { font-size: 0.68rem; font-weight: 800; color: var(--cyan); text-transform: uppercase; }
    .g-title { font-size: 0.94rem; font-weight: 800; margin-top: 2px; }
    .g-odds { font-size: 0.78rem; color: var(--gold); font-weight: 700; margin-top: 4px; }
    .g-play {
      width: 100%; background: var(--surface-2); color: #fff; border: 1px solid var(--border);
      border-radius: 9px; padding: 8px; font-weight: 800; font-size: 0.8rem; cursor: pointer;
    }
    .g-play:hover { background: var(--pink); border-color: var(--pink); }

    /* Spin Wheel Card */
    .panel {
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 16px; padding: 16px; display: grid; gap: 12px;
    }
    .wheel-box {
      display: flex; flex-direction: column; align-items: center; gap: 12px; padding: 10px 0;
    }
    .wheel-disc {
      width: 170px; height: 170px; border-radius: 50%;
      border: 6px solid var(--gold);
      background: conic-gradient(
        #ff2e93 0deg 60deg,
        #2563eb 60deg 120deg,
        #16a34a 120deg 180deg,
        #f59e0b 180deg 240deg,
        #9333ea 240deg 300deg,
        #06b6d4 300deg 360deg
      );
      display: flex; align-items: center; justify-content: center;
      box-shadow: 0 0 28px rgba(251,191,36,0.28);
      transition: transform 2.2s cubic-bezier(0.17, 0.67, 0.12, 0.99);
    }
    .wheel-center {
      width: 54px; height: 54px; border-radius: 50%;
      background: var(--bg); color: var(--gold); border: 2px solid var(--gold);
      display: flex; align-items: center; justify-content: center;
      font-weight: 900; font-size: 0.78rem;
    }

    .history-item {
      background: var(--surface-2); border: 1px solid var(--border); border-radius: 10px;
      padding: 10px 12px; display: flex; justify-content: space-between; align-items: center;
      font-size: 0.82rem; gap: 8px;
    }
    .win-txt { color: var(--green); font-weight: 800; }
    .loss-txt { color: var(--red); font-weight: 800; }

    /* Bottom Bar */
    .bottom-nav {
      position: fixed; left: 0; right: 0; bottom: 0; height: 60px; z-index: 40;
      background: rgba(14, 11, 22, 0.96); border-top: 1px solid var(--border);
      display: grid; grid-template-columns: repeat(5, 1fr);
    }
    .nav-item {
      background: none; border: none; color: var(--muted);
      display: flex; flex-direction: column; align-items: center; justify-content: center;
      font-size: 0.68rem; font-weight: 700; gap: 2px; cursor: pointer;
    }
    .nav-item.active { color: var(--pink); }

    /* Play Modal */
    .modal {
      display: none; position: fixed; inset: 0; z-index: 60;
      background: rgba(0,0,0,0.75); align-items: center; justify-content: center; padding: 14px;
    }
    .modal.open { display: flex; }
    .modal-card {
      width: 100%; max-width: 390px; background: var(--surface);
      border: 1px solid var(--border); border-radius: 16px; padding: 16px; display: grid; gap: 10px;
    }
    .toast {
      position: fixed; top: 62px; right: 12px; z-index: 80;
      background: var(--surface-3); color: var(--gold); border: 1px solid var(--gold);
      padding: 10px 14px; border-radius: 10px; font-size: 0.8rem; font-weight: 800; display: none;
    }
  </style>
</head>
<body>
  <!-- 1. SPLASH SCREEN WITH 1s LOADER -->
  <div id="splashScreen">
    <div class="splash-card">
      <svg viewBox="0 0 240 160" width="100%" height="145" style="border-radius:14px;background:#1a102b;">
        <defs>
          <linearGradient id="neonGrad" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#ff2e93"/>
            <stop offset="100%" stop-color="#fbbf24"/>
          </linearGradient>
        </defs>
        <circle cx="120" cy="72" r="52" fill="url(#neonGrad)" opacity="0.22"/>
        <circle cx="120" cy="54" r="22" fill="#fbcfe8"/>
        <path d="M95 46 Q120 18 146 46 Q142 30 120 26 Q98 30 95 46 Z" fill="#ff2e93"/>
        <path d="M84 135 Q88 84 120 84 Q152 84 156 135 Z" fill="url(#neonGrad)"/>
        <text x="120" y="152" text-anchor="middle" fill="#fbbf24" font-size="13" font-weight="900">VELVET VIP ARENA</text>
      </svg>
      <div style="font-weight:900;font-size:1.1rem;margin-top:10px;">Loading VIP Arena...</div>
      <div style="font-size:0.78rem;color:var(--muted);margin-top:3px;">Preparing 50+ games & daily spin</div>
      <div class="loader-bar"><div class="loader-fill"></div></div>
    </div>
  </div>

  <!-- 2. REGISTER / LOGIN SCREEN -->
  <div id="authScreen">
    <div class="auth-box">
      <div class="auth-brand">
        <div class="logo">VELVET <span>CLUB</span></div>
        <span class="pill-gold">24H FREE SPIN</span>
      </div>

      <div class="mode-switch">
        <button class="mode-btn active" id="btnShowReg" onclick="switchAuthMode('reg')">Register</button>
        <button class="mode-btn" id="btnShowLogin" onclick="switchAuthMode('login')">Login</button>
      </div>

      <!-- Register: Gmail, Password, Mobile Number, Invitation Code (Optional) -->
      <div id="regBox" class="field-group">
        <input id="regEmail" type="email" placeholder="Gmail / Email address*" />
        <input id="regPassword" type="password" placeholder="Password*" />
        <input id="regPhone" type="tel" placeholder="Mobile number*" />
        <input id="regInvite" type="text" placeholder="Invitation code (Optional)" />
        <button class="btn-neon" onclick="handleRegister()">CREATE ACCOUNT & ENTER</button>
      </div>

      <!-- Login: Gmail & Password Only -->
      <div id="loginBox" class="field-group" style="display:none;">
        <input id="loginEmail" type="email" placeholder="Gmail address*" />
        <input id="loginPassword" type="password" placeholder="Password*" />
        <button class="btn-neon" onclick="handleLogin()">LOGIN TO ARENA</button>
      </div>
    </div>
  </div>

  <!-- 3. MAIN LOBBY & FEATURES -->
  <div id="appShell">
    <header class="topbar">
      <div class="logo" style="font-size:1.05rem;">VELVET <span>CLUB</span></div>
      <div class="credit-chip">
        <span id="topCredit">₹0.00</span>
        <button class="btn-gold" style="padding:3px 8px;font-size:0.72rem;" onclick="addCredit(1000, 'Demo Credit Top-up')">+₹1000</button>
      </div>
    </header>

    <div class="toast" id="toastBox"></div>

    <!-- TAB: LOBBY (50+ GAMES) -->
    <div class="container" id="view-lobby">
      <div class="welcome-banner">
        <div>
          <h1 id="welcomeTitle">Welcome!</h1>
          <p id="welcomeSub">UID: - • Mobile: - • 50+ Instant & Sports Games Ready</p>
        </div>
        <div class="controls-row">
          <button class="btn-gold" onclick="switchView('spin')">🎡 24h Spin</button>
          <button class="btn-ghost" onclick="handleLogout()">Logout</button>
        </div>
      </div>

      <div class="controls-row">
        <input id="gameSearch" type="text" placeholder="Search among 50+ games (Aviator, Color, Slots, Cricket...)" oninput="renderGames()" style="flex:1;" />
        <select id="stakeFilter" onchange="renderGames()" style="width:auto;">
          <option value="all">All Stakes</option>
          <option value="10">Min ₹10</option>
          <option value="50">Min ₹50</option>
          <option value="100">Min ₹100</option>
        </select>
      </div>

      <div class="cat-bar" id="catBar"></div>
      <div style="font-size:0.84rem;color:var(--muted);" id="gameCountText"></div>
      <div class="games-grid" id="gamesGrid"></div>
    </div>

    <!-- TAB: 24-HOUR SPIN -->
    <div class="container" id="view-spin" style="display:none;">
      <div class="panel">
        <h2>🎡 24-Hour Daily Spin Wheel</h2>
        <p style="font-size:0.84rem;color:var(--muted);">Har 24 hours mein 1 baar free spin karke bonus credit jeetein.</p>
        <div class="wheel-box">
          <div class="wheel-disc" id="wheelDisc">
            <div class="wheel-center">SPIN</div>
          </div>
          <button class="btn-neon" style="max-width:260px;" id="spinBtn" onclick="doDailySpin()">SPIN NOW</button>
          <div id="spinTimerText" style="font-size:0.84rem;color:var(--gold);font-weight:700;"></div>
        </div>
      </div>
    </div>

    <!-- TAB: WALLET & PROMO -->
    <div class="container" id="view-wallet" style="display:none;">
      <div class="panel">
        <h2>💳 Credit Wallet & Referral</h2>
        <div style="font-size:1.3rem;font-weight:900;color:var(--gold);" id="walletBalanceBig">₹0.00</div>
        <div class="controls-row">
          <button class="btn-gold" onclick="addCredit(1000, 'Demo Deposit')">+ ₹1,000 Demo Credit</button>
          <button class="btn-ghost" onclick="demoWithdraw(200)">Withdraw ₹200 (Demo)</button>
        </div>
        <div style="background:var(--surface-2);padding:12px;border-radius:10px;font-size:0.84rem;">
          <div><strong>Your Invite Code:</strong> <span id="myInviteCode" style="color:var(--cyan);font-weight:800;">-</span></div>
          <div style="color:var(--muted);margin-top:4px;">Referred By: <span id="myRefBy">None</span></div>
        </div>
      </div>

      <div class="panel">
        <h3>➕ Add Custom Game / Match</h3>
        <div style="display:grid;gap:8px;">
          <input id="newGameName" placeholder="Game or Match Name (e.g. India vs Pak T20)" />
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;">
            <select id="newGameCat">
              <option value="Sports">Sports</option>
              <option value="Crash">Crash</option>
              <option value="Casino">Casino</option>
              <option value="Lottery">Lottery</option>
              <option value="Slots">Slots</option>
            </select>
            <input id="newGameMult" type="number" step="0.05" value="2.10" placeholder="Multiplier (2.10)" />
          </div>
          <button class="btn-neon" onclick="addCustomGame()">Add to Lobby</button>
        </div>
      </div>
    </div>

    <!-- TAB: HISTORY -->
    <div class="container" id="view-history" style="display:none;">
      <div class="panel">
        <h2>📜 Bet & Credit History</h2>
        <div id="historyList" style="display:grid;gap:8px;"></div>
      </div>
    </div>

    <!-- TAB: PROFILE -->
    <div class="container" id="view-profile" style="display:none;">
      <div class="panel">
        <h2>👤 Member Profile</h2>
        <div id="profileDetails" style="font-size:0.88rem;line-height:1.7;"></div>
        <button class="btn-ghost" onclick="handleLogout()">Log out</button>
      </div>
    </div>

    <nav class="bottom-nav">
      <button class="nav-item active" id="nav-lobby" onclick="switchView('lobby')"><span>🎮</span><span>50+ Games</span></button>
      <button class="nav-item" id="nav-spin" onclick="switchView('spin')"><span>🎡</span><span>24h Spin</span></button>
      <button class="nav-item" id="nav-wallet" onclick="switchView('wallet')"><span>💰</span><span>Wallet</span></button>
      <button class="nav-item" id="nav-history" onclick="switchView('history')"><span>📜</span><span>History</span></button>
      <button class="nav-item" id="nav-profile" onclick="switchView('profile')"><span>👤</span><span>Profile</span></button>
    </nav>
  </div>

  <!-- PLAY GAME MODAL -->
  <div class="modal" id="playModal">
    <div class="modal-card">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <strong id="playModalTitle">Play Game</strong>
        <button class="btn-ghost" style="padding:4px 9px;" onclick="closePlayModal()">✕</button>
      </div>
      <div style="font-size:0.82rem;color:var(--muted);" id="playModalMeta"></div>
      <label style="font-size:0.78rem;color:var(--muted);">Enter Credit Amount (₹)</label>
      <input id="playStakeInput" type="number" value="50" min="10" step="10" />
      <button class="btn-neon" onclick="confirmPlayGame()">PLACE CREDIT & PLAY</button>
      <div id="playResultBox" style="font-size:0.86rem;font-weight:800;min-height:20px;"></div>
    </div>
  </div>

  <script>
    const BASE_GAMES = [
      // Crash & Fast (10)
      ["Aviator X", "Crash", 10, 2.20], ["JetX Turbo", "Crash", 10, 2.40], ["Spaceman", "Crash", 10, 1.95],
      ["Balloon Pop", "Crash", 10, 1.85], ["Rocket Crash", "Crash", 20, 2.50], ["Astro Rush", "Crash", 10, 2.05],
      ["Sky High", "Crash", 10, 1.90], ["Nitro Drift", "Crash", 20, 2.30], ["Meteor Run", "Crash", 10, 2.15],
      ["Moonshot", "Crash", 50, 2.80],
      // Lottery & Color (10)
      ["WinGo 30s", "Lottery", 10, 1.96], ["WinGo 1m", "Lottery", 10, 1.96], ["5D Lotre", "Lottery", 10, 2.25],
      ["TRX Hash", "Lottery", 10, 1.98], ["K3 Dice", "Lottery", 10, 2.10], ["Moto Racing", "Lottery", 20, 2.00],
      ["Number Dash", "Lottery", 10, 1.90], ["Lucky Ball 7", "Lottery", 10, 2.40], ["Color Blitz", "Lottery", 10, 1.95],
      ["Jackpot Pick", "Lottery", 50, 3.00],
      // Casino & Card (12)
      ["Teen Patti", "Casino", 20, 1.92], ["Andar Bahar", "Casino", 20, 1.90], ["Dragon Tiger", "Casino", 20, 1.95],
      ["Baccarat VIP", "Casino", 50, 1.98], ["Roulette Royale", "Casino", 20, 2.20], ["Blackjack Pro", "Casino", 50, 2.00],
      ["Minesweeper", "Casino", 10, 2.15], ["Plinko Drop", "Casino", 10, 2.35], ["Hi-Lo Card", "Casino", 10, 1.88],
      ["Dice Duel", "Casino", 10, 1.92], ["Limbo Target", "Casino", 10, 2.05], ["Wheel Spin Pro", "Casino", 20, 2.50],
      // Slots (12)
      ["Sweet Bonanza", "Slots", 10, 2.40], ["Gates of Olympus", "Slots", 20, 2.60], ["Fortune Tiger", "Slots", 10, 2.20],
      ["Money Coming", "Slots", 10, 2.10], ["Super Ace", "Slots", 20, 2.50], ["Golden Empire", "Slots", 20, 2.30],
      ["Boxing King", "Slots", 10, 2.05], ["Lucky Neko", "Slots", 10, 2.15], ["Wild Bandito", "Slots", 20, 2.45],
      ["Phoenix Rises", "Slots", 10, 2.00], ["Gem Rush", "Slots", 10, 1.95], ["Royal 777", "Slots", 50, 2.80],
      // Sports & Esports (10)
      ["IND vs AUS T20", "Sports", 50, 1.88], ["IPL Match Odds", "Sports", 50, 1.92], ["UCL Football", "Sports", 50, 2.05],
      ["NBA Hoops", "Sports", 20, 1.90], ["ATP Tennis", "Sports", 20, 1.85], ["CS2 Majors", "Sports", 20, 1.95],
      ["Dota 2 Pro", "Sports", 20, 2.00], ["Valorant Cup", "Sports", 20, 1.92], ["BGMI Showdown", "Sports", 10, 2.10],
      ["Kabaddi League", "Sports", 20, 1.88]
    ];

    const CATEGORIES = ["All", "Crash", "Lottery", "Casino", "Slots", "Sports"];
    let activeCat = "All";
    let appState = { user: null, history: [], custom_games: [] };
    let activeGame = null;
    let wheelAngle = 0;

    function showToast(msg) {
      const el = document.getElementById("toastBox");
      el.textContent = msg;
      el.style.display = "block";
      clearTimeout(window._toastT);
      window._toastT = setTimeout(() => { el.style.display = "none"; }, 2800);
    }

    function switchAuthMode(mode) {
      document.getElementById("btnShowReg").classList.toggle("active", mode === "reg");
      document.getElementById("btnShowLogin").classList.toggle("active", mode === "login");
      document.getElementById("regBox").style.display = mode === "reg" ? "grid" : "none";
      document.getElementById("loginBox").style.display = mode === "login" ? "grid" : "none";
    }

    function switchView(view) {
      ["lobby", "spin", "wallet", "history", "profile"].forEach(v => {
        document.getElementById("view-" + v).style.display = v === view ? "grid" : "none";
        document.getElementById("nav-" + v).classList.toggle("active", v === view);
      });
    }

    function renderCategories() {
      document.getElementById("catBar").innerHTML = CATEGORIES.map(c => `
        <button class="cat-pill ${c === activeCat ? 'active' : ''}" onclick="selectCat('${c}')">${c}</button>
      `).join("");
    }

    function selectCat(cat) {
      activeCat = cat;
      renderCategories();
      renderGames();
    }

    function getAllGames() {
      const custom = (appState.custom_games || []).map(g => [g.name, g.category, Number(g.min_bet || 10), Number(g.multiplier || 2.0)]);
      return [...custom, ...BASE_GAMES];
    }

    function renderGames() {
      const q = (document.getElementById("gameSearch")?.value || "").toLowerCase().trim();
      const minStake = parseFloat(document.getElementById("stakeFilter")?.value || "0") || 0;
      let games = getAllGames();
      if (activeCat !== "All") games = games.filter(g => g[1] === activeCat);
      if (minStake > 0) games = games.filter(g => g[2] >= minStake);
      if (q) games = games.filter(g => `${g[0]} ${g[1]}`.toLowerCase().includes(q));

      document.getElementById("gameCountText").textContent = `Showing ${games.length} of ${getAllGames().length} games`;
      document.getElementById("gamesGrid").innerHTML = games.map(g => `
        <div class="g-card">
          <div>
            <div class="g-badge">${g[1]}</div>
            <div class="g-title">${g[0]}</div>
            <div class="g-odds">Min ₹${g[2]} • ${Number(g[3]).toFixed(2)}x</div>
          </div>
          <button class="g-play" onclick="openPlayModal('${g[0].replace(/'/g, "\\'")}', '${g[1]}', ${g[2]}, ${g[3]})">Play Credit</button>
        </div>
      `).join("");
    }

    function openPlayModal(name, cat, minBet, mult) {
      activeGame = { name, cat, minBet, mult };
      document.getElementById("playModalTitle").textContent = name;
      document.getElementById("playModalMeta").textContent = `${cat} • Win Multiplier: ${mult}x • Min Stake: ₹${minBet}`;
      document.getElementById("playStakeInput").value = Math.max(50, minBet);
      document.getElementById("playResultBox").textContent = "";
      document.getElementById("playModal").classList.add("open");
    }

    function closePlayModal() {
      document.getElementById("playModal").classList.remove("open");
    }

    function formatTimer(sec) {
      const h = Math.floor(sec / 3600);
      const m = Math.floor((sec % 3600) / 60);
      const s = sec % 60;
      return `${String(h).padStart(2,'0')}h : ${String(m).padStart(2,'0')}m : ${String(s).padStart(2,'0')}s`;
    }

    function renderUserUI() {
      const u = appState.user;
      if (!u) return;
      document.getElementById("topCredit").textContent = `₹${Number(u.credit).toFixed(2)}`;
      document.getElementById("walletBalanceBig").textContent = `₹${Number(u.credit).toFixed(2)}`;
      document.getElementById("welcomeTitle").textContent = `Welcome, ${u.email.split("@")[0]}!`;
      document.getElementById("welcomeSub").textContent = `UID: ${u.uid} • Mobile: ${u.phone} • VIP XP: ${u.vip_xp}`;
      document.getElementById("myInviteCode").textContent = u.invite_code;
      document.getElementById("myRefBy").textContent = u.referred_by || "Direct Member";

      document.getElementById("profileDetails").innerHTML = `
        <div><strong>UID:</strong> ${u.uid}</div>
        <div><strong>Gmail:</strong> ${u.email}</div>
        <div><strong>Mobile Number:</strong> ${u.phone}</div>
        <div><strong>Invite Code:</strong> ${u.invite_code}</div>
        <div><strong>Credit Balance:</strong> ₹${Number(u.credit).toFixed(2)}</div>
      `;

      const spinBtn = document.getElementById("spinBtn");
      const timerTxt = document.getElementById("spinTimerText");
      if (u.can_spin) {
        spinBtn.disabled = false;
        spinBtn.style.opacity = "1";
        timerTxt.textContent = "Your 24h Free Spin is READY!";
      } else {
        spinBtn.disabled = true;
        spinBtn.style.opacity = "0.55";
        timerTxt.textContent = `Next free spin in: ${formatTimer(u.spin_remaining_sec)}`;
      }

      const histEl = document.getElementById("historyList");
      if (!appState.history.length) {
        histEl.innerHTML = `<div style="color:var(--muted);font-size:0.84rem;">No rounds or transactions yet.</div>`;
      } else {
        histEl.innerHTML = appState.history.map(h => `
          <div class="history-item">
            <div>
              <strong>${h.game_name}</strong> <span style="color:var(--muted);">(${h.category})</span><br/>
              <span style="color:var(--muted);font-size:0.74rem;">Stake: ₹${h.stake} • Mult: ${h.multiplier}x • ${h.status}</span>
            </div>
            <div class="${Number(h.net_change) >= 0 ? 'win-txt' : 'loss-txt'}">
              ${Number(h.net_change) >= 0 ? '+' : ''}₹${Number(h.net_change).toFixed(2)}
            </div>
          </div>
        `).join("");
      }
    }

    async function syncState() {
      const res = await fetch("/api/state");
      const data = await res.json();
      appState = data;
      const authEl = document.getElementById("authScreen");
      const shellEl = document.getElementById("appShell");
      if (data.user) {
        authEl.style.display = "none";
        shellEl.style.display = "block";
        renderUserUI();
        renderGames();
      } else {
        shellEl.style.display = "none";
        authEl.style.display = "flex";
      }
    }

    async function handleRegister() {
      const email = document.getElementById("regEmail").value.trim();
      const password = document.getElementById("regPassword").value;
      const phone = document.getElementById("regPhone").value.trim();
      const invite_code = document.getElementById("regInvite").value.trim();

      const res = await fetch("/api/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password, phone, invite_code })
      });
      const data = await res.json();
      if (!res.ok) return alert(data.error || "Registration failed");
      await syncState();
      showToast("Account registered & saved!");
    }

    async function handleLogin() {
      const email = document.getElementById("loginEmail").value.trim();
      const password = document.getElementById("loginPassword").value;
      const res = await fetch("/api/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password })
      });
      const data = await res.json();
      if (!res.ok) return alert(data.error || "Invalid credentials");
      await syncState();
      showToast("Logged in!");
    }

    async function handleLogout() {
      await fetch("/api/logout", { method: "POST" });
      await syncState();
    }

    async function confirmPlayGame() {
      if (!activeGame) return;
      const stake = parseFloat(document.getElementById("playStakeInput").value);
      const res = await fetch("/api/play", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: activeGame.name,
          category: activeGame.cat,
          stake,
          multiplier: activeGame.mult
        })
      });
      const data = await res.json();
      const out = document.getElementById("playResultBox");
      if (!res.ok) {
        out.style.color = "var(--red)";
        out.textContent = data.error || "Could not place bet";
        return;
      }
      out.style.color = data.won ? "var(--green)" : "var(--gold)";
      out.textContent = data.message;
      await syncState();
    }

    async function doDailySpin() {
      wheelAngle += 1440 + Math.floor(Math.random() * 360);
      document.getElementById("wheelDisc").style.transform = `rotate(${wheelAngle}deg)`;
      const res = await fetch("/api/spin", { method: "POST" });
      const data = await res.json();
      setTimeout(async () => {
        if (!res.ok) return showToast(data.error || "Spin not available yet");
        showToast(data.message);
        await syncState();
      }, 2200);
    }

    async function addCredit(amount, title) {
      const res = await fetch("/api/credit", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ amount, title })
      });
      const data = await res.json();
      if (!res.ok) return showToast(data.error || "Failed");
      showToast(data.message);
      await syncState();
    }

    async function demoWithdraw(amount) {
      const res = await fetch("/api/withdraw", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ amount })
      });
      const data = await res.json();
      if (!res.ok) return showToast(data.error || "Withdraw failed");
      showToast(data.message);
      await syncState();
    }

    async function addCustomGame() {
      const name = document.getElementById("newGameName").value.trim();
      const category = document.getElementById("newGameCat").value;
      const multiplier = parseFloat(document.getElementById("newGameMult").value || "2.0");
      const res = await fetch("/api/custom-game", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, category, min_bet: 10, multiplier })
      });
      const data = await res.json();
      if (!res.ok) return showToast(data.error || "Enter game name");
      document.getElementById("newGameName").value = "";
      showToast("Game added to lobby!");
      await syncState();
      switchView("lobby");
    }

    renderCategories();
    setTimeout(() => {
      const sp = document.getElementById("splashScreen");
      sp.style.opacity = "0";
      setTimeout(() => {
        sp.style.display = "none";
        syncState();
      }, 320);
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
        user_row = get_user(conn)
        history = []
        if user_row:
            history = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM bets_ledger WHERE user_id = ? ORDER BY id DESC LIMIT 40",
                    (user_row["id"],),
                ).fetchall()
            ]
        custom_games = [
            dict(r)
            for r in conn.execute("SELECT * FROM custom_games ORDER BY id DESC").fetchall()
        ]
        return jsonify({
            "user": serialize_user(user_row),
            "history": history,
            "custom_games": custom_games,
        })
    finally:
        conn.close()


@app.post("/api/register")
def api_register():
    data = request.get_json(force=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    phone = str(data.get("phone", "")).strip()
    invite_code_in = str(data.get("invite_code", "")).strip().upper()

    if "@" not in email or "." not in email:
        return jsonify({"error": "Valid Gmail / Email daalein."}), 400
    if len(password) < 4:
        return jsonify({"error": "Password kam se kam 4 characters ka ho."}), 400
    if len(phone) < 7:
        return jsonify({"error": "Valid mobile number daalein."}), 400

    conn = get_db()
    try:
        if conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone():
            return jsonify({"error": "Yeh Gmail pehle se registered hai. Login karein."}), 400

        count = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
        uid = str(100000 + ((count + 1) * 263) % 899999)
        my_code = f"VC{uid}"
        start_credit = 2600.0 if invite_code_in else 2500.0

        cur = conn.execute(
            """
            INSERT INTO users (uid, email, password_hash, phone, invite_code, referred_by, credit, vip_xp, last_spin_ts)
            VALUES (?, ?, ?, ?, ?, ?, ?, 150, 0)
            """,
            (uid, email, generate_password_hash(password), phone, my_code, invite_code_in, start_credit),
        )
        user_id = cur.lastrowid
        conn.execute(
            """
            INSERT INTO bets_ledger (user_id, game_name, category, stake, multiplier, payout, net_change, status)
            VALUES (?, 'Welcome Credit', 'Bonus', 0, 1.0, ?, ?, 'CREDITED')
            """,
            (user_id, start_credit, start_credit),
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


@app.post("/api/play")
def api_play():
    data = request.get_json(force=True) or {}
    name = str(data.get("name", "Arena Game")).strip()
    category = str(data.get("category", "Casino")).strip()
    stake = float(data.get("stake", 0))
    mult = float(data.get("multiplier", 2.0))

    if stake < 10 or mult <= 1:
        return jsonify({"error": "Minimum stake ₹10 hona chahiye."}), 400

    conn = get_db()
    try:
        user = get_user(conn)
        if not user:
            return jsonify({"error": "Login zaroori hai."}), 401
        if stake > float(user["credit"]):
            return jsonify({"error": "Insufficient credit balance."}), 400

        # Server-side outcome check (45% win chance for balanced demo play)
        seed_val = (int(time.time() * 100) + int(user["id"]) * 17 + int(stake)) % 100
        won = seed_val < 45

        if won:
            payout = round(stake * mult, 2)
            net = round(payout - stake, 2)
            new_credit = round(float(user["credit"]) + net, 2)
            status = "WON"
            msg = f"{name}: WON! Payout ₹{payout:.2f} (+₹{net:.2f})"
        else:
            payout = 0.0
            net = round(-stake, 2)
            new_credit = round(float(user["credit"]) - stake, 2)
            status = "LOST"
            msg = f"{name}: Round ended (-₹{stake:.2f})"

        conn.execute(
            "UPDATE users SET credit = ?, vip_xp = vip_xp + 10 WHERE id = ?",
            (new_credit, user["id"]),
        )
        conn.execute(
            """
            INSERT INTO bets_ledger (user_id, game_name, category, stake, multiplier, payout, net_change, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (user["id"], name, category, stake, mult, payout, net, status),
        )
        conn.commit()
        return jsonify({"message": msg, "won": won})
    finally:
        conn.close()


@app.post("/api/spin")
def api_spin():
    conn = get_db()
    try:
        user = get_user(conn)
        if not user:
            return jsonify({"error": "Login zaroori hai."}), 401

        now = int(time.time())
        elapsed = now - int(user["last_spin_ts"] or 0)
        if elapsed < 86400:
            rem = 86400 - elapsed
            return jsonify({"error": f"24h cooldown active. {rem // 3600}h {(rem % 3600) // 60}m baaki hain."}), 429

        rewards = [25.0, 50.0, 100.0, 150.0, 250.0, 500.0]
        prize = rewards[(now + int(user["id"])) % len(rewards)]
        new_credit = round(float(user["credit"]) + prize, 2)

        conn.execute(
            "UPDATE users SET credit = ?, last_spin_ts = ?, vip_xp = vip_xp + 25 WHERE id = ?",
            (new_credit, now, user["id"]),
        )
        conn.execute(
            """
            INSERT INTO bets_ledger (user_id, game_name, category, stake, multiplier, payout, net_change, status)
            VALUES (?, '24h Daily Spin', 'Reward', 0, 1.0, ?, ?, 'SPIN_WIN')
            """,
            (user["id"], prize, prize),
        )
        conn.commit()
        return jsonify({"message": f"Spin Reward: +₹{prize:.0f} credit added!"})
    finally:
        conn.close()


@app.post("/api/credit")
def api_credit():
    data = request.get_json(force=True) or {}
    amount = float(data.get("amount", 1000))
    title = str(data.get("title", "Demo Credit")).strip()
    if amount <= 0 or amount > 50000:
        return jsonify({"error": "Invalid amount."}), 400

    conn = get_db()
    try:
        user = get_user(conn)
        if not user:
            return jsonify({"error": "Login zaroori hai."}), 401
        new_credit = round(float(user["credit"]) + amount, 2)
        conn.execute("UPDATE users SET credit = ? WHERE id = ?", (new_credit, user["id"]))
        conn.execute(
            """
            INSERT INTO bets_ledger (user_id, game_name, category, stake, multiplier, payout, net_change, status)
            VALUES (?, ?, 'Wallet', 0, 1.0, ?, ?, 'CREDITED')
            """,
            (user["id"], title, amount, amount),
        )
        conn.commit()
        return jsonify({"message": f"+₹{amount:.0f} credit added."})
    finally:
        conn.close()


@app.post("/api/withdraw")
def api_withdraw():
    data = request.get_json(force=True) or {}
    amount = float(data.get("amount", 200))
    if amount <= 0:
        return jsonify({"error": "Invalid amount."}), 400

    conn = get_db()
    try:
        user = get_user(conn)
        if not user:
            return jsonify({"error": "Login zaroori hai."}), 401
        if amount > float(user["credit"]):
            return jsonify({"error": "Insufficient credit."}), 400
        new_credit = round(float(user["credit"]) - amount, 2)
        conn.execute("UPDATE users SET credit = ? WHERE id = ?", (new_credit, user["id"]))
        conn.execute(
            """
            INSERT INTO bets_ledger (user_id, game_name, category, stake, multiplier, payout, net_change, status)
            VALUES (?, 'Demo Withdraw Request', 'Wallet', ?, 1.0, 0, ?, 'WITHDRAWN')
            """,
            (user["id"], amount, -amount),
        )
        conn.commit()
        return jsonify({"message": f"₹{amount:.0f} demo withdraw processed."})
    finally:
        conn.close()


@app.post("/api/custom-game")
def api_custom_game():
    data = request.get_json(force=True) or {}
    name = str(data.get("name", "")).strip()
    category = str(data.get("category", "Sports")).strip() or "Sports"
    min_bet = float(data.get("min_bet", 10))
    mult = float(data.get("multiplier", 2.0))
    if not name or mult <= 1:
        return jsonify({"error": "Game name aur valid multiplier (>1) zaroori hai."}), 400

    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO custom_games (name, category, min_bet, multiplier) VALUES (?, ?, ?, ?)",
            (name, category, max(10.0, min_bet), mult),
        )
        conn.commit()
        return jsonify({"message": "Custom game added."})
    finally:
        conn.close()
