import os
import sqlite3
from flask import Flask, request, jsonify, render_template_string, session
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "melpro-demo-secret-key-2026")
DB_FILE = "/tmp/melpro_sportsbook.db"


def get_db():
    conn = sqlite3.connect(DB_FILE, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            phone TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            balance REAL NOT NULL DEFAULT 5000.0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS matches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL DEFAULT 'Live',
            sport TEXT NOT NULL,
            league TEXT NOT NULL,
            team1 TEXT NOT NULL,
            team2 TEXT NOT NULL,
            score_time TEXT NOT NULL DEFAULT '0 - 0',
            w1 REAL NOT NULL DEFAULT 1.85,
            draw_odds REAL NOT NULL DEFAULT 3.20,
            w2 REAL NOT NULL DEFAULT 2.05,
            status TEXT NOT NULL DEFAULT 'OPEN'
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS bets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            match_id INTEGER,
            match_label TEXT NOT NULL,
            pick TEXT NOT NULL,
            odds REAL NOT NULL,
            stake REAL NOT NULL,
            status TEXT NOT NULL DEFAULT 'OPEN'
        )
    """)

    count = conn.execute("SELECT COUNT(*) AS c FROM matches").fetchone()["c"]
    if count == 0:
        seed_matches = [
            ("Live", "Cricket", "Women's Series", "India A (Women)", "England A (Women)", "5/0 (0.4) vs 195/5", 1.79, 30.0, 2.064),
            ("Sports", "Cricket", "Big Bash League", "Melbourne Renegades", "Perth Scorchers", "12/12 14:40", 2.515, 25.0, 1.557),
            ("Esports", "CS 2", "ESL Pro League", "NAVI", "Team Spirit", "Map 1 • 8-6", 1.88, 12.0, 1.92),
            ("Esports", "Dota 2", "DreamLeague", "Team Liquid", "Gaimin Gladiators", "Live • 24m", 1.74, 15.0, 2.10),
            ("Sports", "Tennis", "ATP Masters", "C. Alcaraz", "J. Sinner", "Set 1 • 4-3", 1.82, 18.0, 1.98),
            ("Sports", "Football", "UEFA Champions League", "Real Madrid", "Arsenal", "20:00", 1.92, 3.45, 3.80),
        ]
        conn.executemany(
            """
            INSERT INTO matches (category, sport, league, team1, team2, score_time, w1, draw_odds, w2)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            seed_matches,
        )
    conn.commit()
    return conn


def get_current_user(conn):
    uid = session.get("user_id")
    if not uid:
        return None
    return conn.execute("SELECT id, email, phone, balance FROM users WHERE id = ?", (uid,)).fetchone()


HTML_TEMPLATE = r"""
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>MEL PRO — Sports, Live, Esports & Casino</title>
  <style>
    :root {
      --bg: #121316;
      --surface: #1b1d22;
      --surface-2: #24272e;
      --surface-3: #2d313a;
      --yellow: #f6b800;
      --yellow-hover: #ffca28;
      --text: #f5f6f8;
      --muted: #9aa0ad;
      --border: rgba(255,255,255,0.08);
      --green: #22c55e;
      --red: #ef4444;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; }
    body { background: var(--bg); color: var(--text); min-height: 100vh; padding-bottom: 118px; }

    /* Top App Strip */
    .app-banner {
      background: #17181c;
      border-bottom: 1px solid var(--border);
      padding: 8px 12px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 0.78rem;
    }
    .app-banner-left { display: flex; align-items: center; gap: 8px; }
    .app-badge {
      background: var(--yellow); color: #111; font-weight: 900;
      padding: 4px 7px; border-radius: 6px; font-size: 0.72rem; letter-spacing: 0.4px;
    }
    .stars { color: var(--yellow); font-size: 0.72rem; }
    .web-pro-tag { font-weight: 800; font-size: 0.72rem; letter-spacing: 0.5px; color: var(--text); }

    /* Main Header */
    .main-header {
      position: sticky; top: 0; z-index: 30;
      background: rgba(18, 19, 22, 0.96); backdrop-filter: blur(10px);
      border-bottom: 1px solid var(--border);
      padding: 10px 12px;
      display: flex; justify-content: space-between; align-items: center; gap: 8px;
    }
    .brand { display: flex; align-items: center; gap: 6px; font-weight: 900; font-size: 1.15rem; letter-spacing: 0.5px; }
    .brand span { color: var(--yellow); }
    .flag { font-size: 1rem; }
    .header-actions { display: flex; align-items: center; gap: 6px; }
    .btn-login {
      background: var(--surface-2); color: var(--text); border: 1px solid var(--border);
      padding: 7px 11px; border-radius: 7px; font-weight: 700; font-size: 0.8rem; cursor: pointer;
    }
    .btn-reg {
      background: var(--yellow); color: #111; border: none;
      padding: 7px 11px; border-radius: 7px; font-weight: 800; font-size: 0.8rem; cursor: pointer;
    }
    .wallet-box {
      background: var(--surface-2); border: 1px solid var(--border);
      border-radius: 7px; padding: 5px 8px; display: flex; align-items: center; gap: 7px;
      font-size: 0.82rem; font-weight: 800; color: var(--yellow);
    }
    .btn-plus {
      background: var(--yellow); color: #111; border: none; border-radius: 5px;
      padding: 3px 7px; font-weight: 900; font-size: 0.75rem; cursor: pointer;
    }

    /* Section Bar & Sport Pills */
    .sub-bar {
      background: var(--surface); border-bottom: 1px solid var(--border);
      padding: 10px 12px; display: flex; justify-content: space-between; align-items: center;
    }
    .sub-title { font-weight: 800; font-size: 0.98rem; display: flex; align-items: center; gap: 6px; }
    .sport-pills {
      display: flex; gap: 8px; overflow-x: auto; padding: 10px 12px;
      background: #15171b; border-bottom: 1px solid var(--border);
      scrollbar-width: none;
    }
    .sport-pills::-webkit-scrollbar { display: none; }
    .pill {
      background: var(--surface-2); color: var(--text); border: 1px solid var(--border);
      border-radius: 8px; padding: 8px 14px; font-size: 0.8rem; font-weight: 700;
      white-space: nowrap; cursor: pointer; display: flex; align-items: center; gap: 6px;
    }
    .pill.active { border-color: var(--yellow); color: var(--yellow); background: rgba(246,184,0,0.08); }

    /* Search & Promo */
    .wrap { max-width: 980px; margin: 0 auto; padding: 12px; display: grid; gap: 12px; }
    .search-box {
      display: flex; background: var(--surface-2); border: 1px solid var(--border);
      border-radius: 8px; overflow: hidden;
    }
    .search-box input {
      flex: 1; background: transparent; border: none; color: var(--text);
      padding: 10px 12px; font-size: 0.86rem; outline: none;
    }
    .search-box button {
      background: var(--surface-3); border: none; color: var(--text);
      padding: 0 14px; font-size: 0.95rem; cursor: pointer;
    }
    .promo-card {
      background: linear-gradient(120deg, #2a1d08 0%, #191b20 65%);
      border: 1px solid rgba(246,184,0,0.25); border-radius: 12px; padding: 16px;
    }
    .promo-tag { color: var(--yellow); font-size: 0.72rem; font-weight: 800; letter-spacing: 0.7px; margin-bottom: 5px; }
    .promo-card h2 { font-size: 1.15rem; margin-bottom: 5px; }
    .promo-card p { color: var(--muted); font-size: 0.84rem; margin-bottom: 12px; }
    .btn-yellow-sm {
      background: var(--yellow); color: #111; border: none; border-radius: 7px;
      padding: 8px 13px; font-weight: 800; font-size: 0.8rem; cursor: pointer;
    }

    /* Quick Game Tiles */
    .tiles-row { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
    .game-tile {
      border-radius: 10px; padding: 12px 10px; color: #fff; cursor: pointer;
      display: flex; flex-direction: column; justify-content: space-between; min-height: 82px;
      border: 1px solid rgba(255,255,255,0.12);
    }
    .tile-blue { background: linear-gradient(135deg, #1d4ed8, #1e3a8a); }
    .tile-red { background: linear-gradient(135deg, #b91c1c, #7f1d1d); }
    .tile-green { background: linear-gradient(135deg, #15803d, #14532d); }
    .tile-title { font-weight: 800; font-size: 0.9rem; }
    .tile-sub { font-size: 0.72rem; opacity: 0.88; margin-top: 8px; }

    /* Match Cards */
    .section-hdr { display: flex; justify-content: space-between; align-items: center; margin-top: 4px; }
    .section-hdr h3 { font-size: 0.98rem; font-weight: 800; }
    .link-yellow { color: var(--yellow); font-size: 0.8rem; font-weight: 700; cursor: pointer; background: none; border: none; }

    .match-card {
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 10px; padding: 12px; display: grid; gap: 10px;
    }
    .match-top { display: flex; justify-content: space-between; align-items: center; font-size: 0.75rem; color: var(--muted); }
    .live-dot { color: var(--yellow); font-weight: 800; }
    .teams-line { font-weight: 800; font-size: 0.94rem; }
    .odds-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 7px; }
    .odd-cell {
      background: var(--surface-2); border: 1px solid var(--border); border-radius: 7px;
      padding: 7px 6px; text-align: center; cursor: pointer; transition: 0.12s;
    }
    .odd-cell:hover, .odd-cell.selected {
      border-color: var(--yellow); background: rgba(246,184,0,0.14); color: var(--yellow);
    }
    .odd-lbl { display: block; font-size: 0.7rem; color: var(--muted); }
    .odd-val { display: block; font-weight: 800; font-size: 0.85rem; margin-top: 2px; }

    /* Menu & Admin Panel */
    .panel-card {
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 10px; padding: 14px; display: grid; gap: 10px;
    }
    .menu-link-row {
      background: var(--surface-2); border: 1px solid var(--border);
      border-radius: 8px; padding: 12px; display: flex; justify-content: space-between; align-items: center;
      font-weight: 700; font-size: 0.88rem; cursor: pointer;
    }
    .form-grid { display: grid; gap: 8px; }
    .form-grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
    .form-grid-3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
    input, select {
      width: 100%; background: var(--surface-2); color: var(--text);
      border: 1px solid var(--border); border-radius: 8px; padding: 10px; font-size: 0.86rem;
    }
    .btn-block-yellow {
      width: 100%; background: var(--yellow); color: #111; border: none;
      border-radius: 8px; padding: 11px; font-weight: 800; font-size: 0.88rem; cursor: pointer;
    }
    .btn-sm-dark {
      background: var(--surface-3); color: var(--text); border: 1px solid var(--border);
      border-radius: 6px; padding: 5px 8px; font-size: 0.75rem; font-weight: 700; cursor: pointer;
    }

    /* Bet History */
    .bet-item {
      background: var(--surface-2); border: 1px solid var(--border);
      border-radius: 8px; padding: 10px; display: flex; justify-content: space-between; align-items: center;
      gap: 8px; font-size: 0.82rem;
    }
    .tag { padding: 3px 7px; border-radius: 6px; font-size: 0.7rem; font-weight: 800; }
    .tag-open { background: rgba(246,184,0,0.18); color: var(--yellow); }
    .tag-won { background: rgba(34,197,94,0.2); color: #4ade80; }
    .tag-lost { background: rgba(239,68,68,0.2); color: #f87171; }

    /* Quick Bet Slip Bar + Bottom Nav */
    .quick-slip-wrap {
      position: fixed; left: 0; right: 0; bottom: 56px; z-index: 35;
      background: var(--surface-2); border-top: 1px solid var(--border);
    }
    .quick-slip-bar {
      padding: 8px 12px; display: flex; justify-content: space-between; align-items: center;
      font-size: 0.82rem; font-weight: 700; cursor: pointer;
    }
    .slip-badge {
      background: #fff3c4; color: #111; font-weight: 900;
      padding: 3px 10px; border-radius: 6px; font-size: 0.78rem;
    }
    .slip-drawer {
      display: none; padding: 10px 12px 12px; background: var(--surface);
      border-top: 1px solid var(--border);
    }
    .slip-drawer.open { display: block; }

    .bottom-nav {
      position: fixed; left: 0; right: 0; bottom: 0; height: 56px; z-index: 40;
      background: #15171c; border-top: 1px solid var(--border);
      display: grid; grid-template-columns: repeat(5, 1fr);
    }
    .nav-btn {
      background: none; border: none; color: var(--muted);
      display: flex; flex-direction: column; align-items: center; justify-content: center;
      gap: 2px; font-size: 0.7rem; font-weight: 700; cursor: pointer;
    }
    .nav-btn.active { color: var(--yellow); border-top: 2px solid var(--yellow); }

    /* Auth Modal */
    .modal-backdrop {
      display: none; position: fixed; inset: 0; z-index: 60;
      background: rgba(0,0,0,0.72); align-items: center; justify-content: center; padding: 14px;
    }
    .modal-backdrop.open { display: flex; }
    .modal-box {
      width: 100%; max-width: 410px; background: var(--surface);
      border: 1px solid var(--border); border-radius: 12px; padding: 16px; display: grid; gap: 10px;
    }
    .modal-tabs { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
    .tab-btn {
      padding: 9px; border-radius: 7px; border: 1px solid var(--border);
      background: var(--surface-2); color: var(--text); font-weight: 800; font-size: 0.82rem; cursor: pointer;
    }
    .tab-btn.active { background: var(--yellow); color: #111; border-color: var(--yellow); }
    .toast {
      position: fixed; top: 64px; right: 12px; z-index: 70;
      background: var(--surface-3); color: var(--yellow); border: 1px solid var(--yellow);
      padding: 9px 12px; border-radius: 8px; font-size: 0.8rem; font-weight: 700; display: none;
    }
  </style>
</head>
<body>
  <div class="app-banner">
    <div class="app-banner-left">
      <span class="app-badge">MEL</span>
      <div>
        <div style="font-weight:800;">MelPro App</div>
        <div class="stars">★★★★★</div>
      </div>
    </div>
    <div class="web-pro-tag">WEB PRO ↓</div>
  </div>

  <header class="main-header">
    <div class="brand">MEL <span>PRO</span> <span class="flag">🇮🇳</span></div>
    <div class="header-actions" id="headerRight">
      <button class="btn-login" onclick="openAuth('login')">Log in</button>
      <button class="btn-reg" onclick="openAuth('register')">Registration</button>
    </div>
  </header>

  <div class="sub-bar">
    <div class="sub-title" id="sectionHeading">🔥 Sports & Live</div>
    <div style="font-size:0.78rem;color:var(--muted);" id="userEmailLabel">Guest Mode</div>
  </div>

  <div class="sport-pills" id="sportPills">
    <button class="pill active" onclick="filterSport('All', this)">🔥 All</button>
    <button class="pill" onclick="filterSport('Cricket', this)">🏏 Cricket</button>
    <button class="pill" onclick="filterSport('Football', this)">⚽ Football</button>
    <button class="pill" onclick="filterSport('Tennis', this)">🎾 Tennis</button>
    <button class="pill" onclick="filterSport('CS 2', this)">🎮 CS 2</button>
    <button class="pill" onclick="filterSport('Dota 2', this)">🛡️ Dota 2</button>
  </div>

  <div class="toast" id="toastBox"></div>

  <!-- VIEW 1: SPORTS / LIVE / ESPORTS / CASINO -->
  <div class="wrap" id="viewMain">
    <div class="search-box">
      <input id="searchInput" type="text" placeholder="Search for matches, competitions..." oninput="renderMatches()" />
      <button type="button" onclick="renderMatches()">🔍</button>
    </div>

    <div class="promo-card">
      <div class="promo-tag">CRICKET & ESPORTS FEST</div>
      <h2>Play Smart — Instant Live Odds</h2>
      <p>Register with Gmail, Mobile & Password or start with instant demo balance.</p>
      <button class="btn-yellow-sm" onclick="openAuth('register')">Register & Get Demo Bonus</button>
    </div>

    <div class="section-hdr">
      <h3>🎲 Popular Games & Disciplines</h3>
      <button class="link-yellow" onclick="switchTab('casino')">Casino & Slots »</button>
    </div>
    <div class="tiles-row">
      <div class="game-tile tile-blue" onclick="playInstantGame('Aviator')">
        <div class="tile-title">✈️ Aviator</div>
        <div class="tile-sub">Instant Win</div>
      </div>
      <div class="game-tile tile-red" onclick="switchTab('esports')">
        <div class="tile-title">🎯 CS 2</div>
        <div class="tile-sub">Esports Live</div>
      </div>
      <div class="game-tile tile-green" onclick="switchTab('sports')">
        <div class="tile-title">🏏 Cricket</div>
        <div class="tile-sub">In-Play</div>
      </div>
    </div>

    <div class="section-hdr">
      <h3 id="matchesTitle">Matches & Odds</h3>
      <button class="link-yellow" onclick="switchTab('menu')">+ Admin Match</button>
    </div>
    <div id="matchesList" style="display:grid;gap:10px;"></div>
  </div>

  <!-- VIEW 2: ACCOUNT & MY BETS -->
  <div class="wrap" id="viewAccount" style="display:none;">
    <div class="panel-card">
      <h3>👤 Account & Wallet</h3>
      <div id="accountInfoBox" style="font-size:0.86rem;color:var(--muted);">Not logged in.</div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button class="btn-yellow-sm" onclick="topUpDemo()">+ ₹1,000 Demo Top-up</button>
        <button class="btn-login" onclick="openAuth('login')">Switch / Log in</button>
        <button class="btn-login" onclick="logoutUser()">Log out</button>
      </div>
    </div>

    <div class="panel-card">
      <h3>🎫 My Bets</h3>
      <div id="myBetsList" style="display:grid;gap:8px;"></div>
    </div>
  </div>

  <!-- VIEW 3: MENU & ADMIN CONTROLS -->
  <div class="wrap" id="viewMenu" style="display:none;">
    <div class="panel-card">
      <h3>☰ Menu & Admin Controls</h3>
      <div class="menu-link-row" onclick="switchTab('sports')"><span>🏠 Main Page & Sports</span><span>›</span></div>
      <div class="menu-link-row" onclick="switchTab('live')"><span>🔴 Live Events</span><span>›</span></div>
      <div class="menu-link-row" onclick="switchTab('esports')"><span>🎮 Esports</span><span>›</span></div>
      <div class="menu-link-row" onclick="switchTab('account')"><span>🎫 My Bets & Wallet</span><span>›</span></div>
    </div>

    <div class="panel-card">
      <h3>⚙️ Admin: Add / Publish Match</h3>
      <div class="form-grid">
        <select id="admCategory">
          <option value="Live">Live</option>
          <option value="Sports">Sports</option>
          <option value="Esports">Esports</option>
        </select>
        <input id="admSport" placeholder="Sport (Cricket, Football, CS 2)" />
        <input id="admLeague" placeholder="League (e.g. IPL 2026)" />
        <div class="form-grid-2">
          <input id="admTeam1" placeholder="Team 1" />
          <input id="admTeam2" placeholder="Team 2" />
        </div>
        <input id="admScore" placeholder="Score / Time (e.g. 120/2 (14.1))" />
        <div class="form-grid-3">
          <input id="admW1" type="number" step="0.01" value="1.85" placeholder="W1 (1.85)" />
          <input id="admDraw" type="number" step="0.01" value="3.20" placeholder="Draw" />
          <input id="admW2" type="number" step="0.01" value="2.05" placeholder="W2 (2.05)" />
        </div>
        <button class="btn-block-yellow" onclick="publishMatch()">+ Publish Match</button>
      </div>
    </div>

    <div class="panel-card">
      <h3>⚖️ Admin: Settle Open Bets</h3>
      <div id="adminBetsList" style="display:grid;gap:8px;"></div>
    </div>
  </div>

  <!-- QUICK BET SLIP BAR -->
  <div class="quick-slip-wrap">
    <div class="slip-drawer" id="slipDrawer">
      <div style="font-size:0.82rem;margin-bottom:6px;">
        <strong>Selected:</strong> <span id="slipPickText">Tap any odds button</span>
      </div>
      <div style="display:flex;gap:8px;align-items:center;">
        <input id="slipStake" type="number" value="200" min="10" step="10" style="padding:8px;" />
        <button class="btn-reg" style="white-space:nowrap;padding:9px 14px;" onclick="placeBet()">Place Bet</button>
      </div>
    </div>
    <div class="quick-slip-bar" onclick="toggleSlip()">
      <span>🎟️ Quick bet slip ▲</span>
      <span class="slip-badge" id="slipOddsBadge">-</span>
    </div>
  </div>

  <!-- BOTTOM NAV -->
  <nav class="bottom-nav">
    <button class="nav-btn" id="nav-casino" onclick="switchTab('casino')"><span>🎰</span><span>Casino</span></button>
    <button class="nav-btn" id="nav-live" onclick="switchTab('live')"><span>🔥</span><span>Live</span></button>
    <button class="nav-btn active" id="nav-sports" onclick="switchTab('sports')"><span>⚽</span><span>Sports</span></button>
    <button class="nav-btn" id="nav-esports" onclick="switchTab('esports')"><span>🎮</span><span>Esports</span></button>
    <button class="nav-btn" id="nav-menu" onclick="switchTab('menu')"><span>☰</span><span>Menu</span></button>
  </nav>

  <!-- REGISTER / LOGIN MODAL -->
  <div class="modal-backdrop" id="authModal">
    <div class="modal-box">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <strong style="font-size:0.98rem;">MEL PRO Account</strong>
        <button class="btn-sm-dark" onclick="closeAuth()">✕</button>
      </div>
      <div class="modal-tabs">
        <button class="tab-btn active" id="tabLogin" onclick="setAuthMode('login')">Log in</button>
        <button class="tab-btn" id="tabRegister" onclick="setAuthMode('register')">Registration</button>
      </div>

      <div id="loginForm" class="form-grid">
        <input id="loginEmail" type="email" placeholder="Gmail / Email address*" />
        <input id="loginPassword" type="password" placeholder="Password*" />
        <button class="btn-block-yellow" onclick="submitLogin()">LOG IN</button>
      </div>

      <div id="registerForm" class="form-grid" style="display:none;">
        <input id="regEmail" type="email" placeholder="Gmail / Email address*" />
        <input id="regPhone" type="tel" placeholder="Mobile number (e.g. 9876543210)*" />
        <input id="regPassword" type="password" placeholder="Create password*" />
        <button class="btn-block-yellow" onclick="submitRegister()">REGISTER ACCOUNT</button>
      </div>
    </div>
  </div>

  <script>
    let state = { user: null, matches: [], bets: [] };
    let activeTab = "sports";
    let selectedSport = "All";
    let selectedPick = null;
    let authMode = "login";

    function showToast(msg) {
      const box = document.getElementById("toastBox");
      box.textContent = msg;
      box.style.display = "block";
      clearTimeout(window._toastTimer);
      window._toastTimer = setTimeout(() => { box.style.display = "none"; }, 2800);
    }

    function openAuth(mode) {
      setAuthMode(mode);
      document.getElementById("authModal").classList.add("open");
    }

    function closeAuth() {
      document.getElementById("authModal").classList.remove("open");
    }

    function setAuthMode(mode) {
      authMode = mode;
      document.getElementById("tabLogin").classList.toggle("active", mode === "login");
      document.getElementById("tabRegister").classList.toggle("active", mode === "register");
      document.getElementById("loginForm").style.display = mode === "login" ? "grid" : "none";
      document.getElementById("registerForm").style.display = mode === "register" ? "grid" : "none";
    }

    function toggleSlip() {
      document.getElementById("slipDrawer").classList.toggle("open");
    }

    function filterSport(sport, btn) {
      selectedSport = sport;
      document.querySelectorAll("#sportPills .pill").forEach(p => p.classList.remove("active"));
      if (btn) btn.classList.add("active");
      renderMatches();
    }

    function switchTab(tab) {
      activeTab = tab;
      document.querySelectorAll(".nav-btn").forEach(b => b.classList.remove("active"));
      const navEl = document.getElementById("nav-" + tab);
      if (navEl) navEl.classList.add("active");

      const headings = {
        casino: "🎰 Casino & Instant Games",
        live: "🔴 Live Events",
        sports: "🔥 Sports & Live",
        esports: "🎮 Esports",
        menu: "☰ Menu & Admin Controls",
        account: "👤 Account & My Bets"
      };
      document.getElementById("sectionHeading").textContent = headings[tab] || "MEL PRO";

      document.getElementById("viewMain").style.display = (tab === "menu" || tab === "account") ? "none" : "grid";
      document.getElementById("viewMenu").style.display = tab === "menu" ? "grid" : "none";
      document.getElementById("viewAccount").style.display = tab === "account" ? "grid" : "none";
      renderMatches();
      renderBets();
    }

    function pickOdds(matchId, label, pick, odds, el) {
      document.querySelectorAll(".odd-cell").forEach(c => c.classList.remove("selected"));
      if (el) el.classList.add("selected");
      selectedPick = { match_id: matchId, match_label: label, pick, odds };
      document.getElementById("slipOddsBadge").textContent = Number(odds).toFixed(2);
      document.getElementById("slipPickText").textContent = `${pick} (${label}) @ ${Number(odds).toFixed(2)}`;
      document.getElementById("slipDrawer").classList.add("open");
    }

    function renderHeader() {
      const right = document.getElementById("headerRight");
      const label = document.getElementById("userEmailLabel");
      if (state.user) {
        label.textContent = `${state.user.email} • ${state.user.phone}`;
        right.innerHTML = `
          <div class="wallet-box">
            <span>₹${Number(state.user.balance).toFixed(2)}</span>
            <button class="btn-plus" onclick="topUpDemo()">+₹1000</button>
          </div>
          <button class="btn-login" onclick="switchTab('account')">Account</button>
        `;
      } else {
        label.textContent = "Guest Mode";
        right.innerHTML = `
          <button class="btn-login" onclick="openAuth('login')">Log in</button>
          <button class="btn-reg" onclick="openAuth('register')">Registration</button>
        `;
      }

      const accBox = document.getElementById("accountInfoBox");
      if (accBox) {
        accBox.innerHTML = state.user
          ? `<strong>Email:</strong> ${state.user.email}<br/><strong>Mobile:</strong> ${state.user.phone}<br/><strong>Balance:</strong> ₹${Number(state.user.balance).toFixed(2)}`
          : `Please Log in or Register with your Gmail, Mobile Number & Password.`;
      }
    }

    function renderMatches() {
      const q = (document.getElementById("searchInput")?.value || "").toLowerCase().trim();
      let list = state.matches || [];

      if (activeTab === "live") list = list.filter(m => m.category === "Live");
      else if (activeTab === "esports") list = list.filter(m => m.category === "Esports");

      if (selectedSport !== "All") {
        list = list.filter(m => m.sport.toLowerCase() === selectedSport.toLowerCase());
      }

      if (q) {
        list = list.filter(m =>
          `${m.sport} ${m.league} ${m.team1} ${m.team2}`.toLowerCase().includes(q)
        );
      }

      const container = document.getElementById("matchesList");
      if (!list.length) {
        container.innerHTML = `<div class="panel-card" style="color:var(--muted);">No matches found. Add one from Menu -> Admin.</div>`;
        return;
      }

      container.innerHTML = list.map(m => {
        const label = `${m.team1} vs ${m.team2}`;
        return `
          <div class="match-card">
            <div class="match-top">
              <span>${m.sport} • ${m.league}</span>
              <span class="live-dot">${m.category === "Live" ? "● LIVE" : m.score_time}</span>
            </div>
            <div style="display:flex;justify-content:space-between;gap:8px;align-items:center;">
              <div class="teams-line">${m.team1}<br/>${m.team2}</div>
              <div style="font-size:0.78rem;color:var(--muted);text-align:right;">${m.score_time}</div>
            </div>
            <div class="odds-grid">
              <div class="odd-cell" onclick="pickOdds(${m.id}, '${label.replace(/'/g, "\\'")}', 'W1 (${m.team1.replace(/'/g, "\\'")})', ${m.w1}, this)">
                <span class="odd-lbl">W1</span>
                <span class="odd-val">${Number(m.w1).toFixed(2)}</span>
              </div>
              <div class="odd-cell" onclick="pickOdds(${m.id}, '${label.replace(/'/g, "\\'")}', 'Draw', ${m.draw_odds}, this)">
                <span class="odd-lbl">DRAW</span>
                <span class="odd-val">${Number(m.draw_odds).toFixed(2)}</span>
              </div>
              <div class="odd-cell" onclick="pickOdds(${m.id}, '${label.replace(/'/g, "\\'")}', 'W2 (${m.team2.replace(/'/g, "\\'")})', ${m.w2}, this)">
                <span class="odd-lbl">W2</span>
                <span class="odd-val">${Number(m.w2).toFixed(2)}</span>
              </div>
            </div>
          </div>
        `;
      }).join("");
    }

    function renderBets() {
      const myBetsEl = document.getElementById("myBetsList");
      const admBetsEl = document.getElementById("adminBetsList");
      const bets = state.bets || [];

      if (myBetsEl) {
        myBetsEl.innerHTML = bets.length ? bets.map(b => `
          <div class="bet-item">
            <div>
              <strong>${b.pick}</strong> • <span style="color:var(--yellow);">@${b.odds}</span><br/>
              <span style="color:var(--muted);">${b.match_label} • Stake: ₹${b.stake}</span>
            </div>
            <span class="tag tag-${String(b.status).toLowerCase()}">${b.status}</span>
          </div>
        `).join("") : `<div style="color:var(--muted);font-size:0.84rem;">No bets yet.</div>`;
      }

      if (admBetsEl) {
        const openBets = bets.filter(b => b.status === "OPEN");
        admBetsEl.innerHTML = openBets.length ? openBets.map(b => `
          <div class="bet-item">
            <div>
              <strong>#${b.id} ${b.pick}</strong> (₹${b.stake} @ ${b.odds})<br/>
              <span style="color:var(--muted);">${b.match_label}</span>
            </div>
            <div style="display:flex;gap:5px;">
              <button class="btn-sm-dark" onclick="settleBet(${b.id}, 'WON')">Win</button>
              <button class="btn-sm-dark" onclick="settleBet(${b.id}, 'LOST')">Lose</button>
            </div>
          </div>
        `).join("") : `<div style="color:var(--muted);font-size:0.84rem;">No open bets to settle.</div>`;
      }
    }

    async function loadState() {
      const res = await fetch("/api/state");
      const data = await res.json();
      state.user = data.user || null;
      state.matches = data.matches || [];
      state.bets = data.bets || [];
      renderHeader();
      renderMatches();
      renderBets();
    }

    async function submitRegister() {
      const email = document.getElementById("regEmail").value.trim();
      const phone = document.getElementById("regPhone").value.trim();
      const password = document.getElementById("regPassword").value;
      const res = await fetch("/api/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, phone, password })
      });
      const data = await res.json();
      if (!res.ok) return showToast(data.error || "Registration failed");
      closeAuth();
      showToast("Registered & logged in!");
      loadState();
    }

    async function submitLogin() {
      const email = document.getElementById("loginEmail").value.trim();
      const password = document.getElementById("loginPassword").value;
      const res = await fetch("/api/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password })
      });
      const data = await res.json();
      if (!res.ok) return showToast(data.error || "Login failed");
      closeAuth();
      showToast("Logged in successfully!");
      loadState();
    }

    async function logoutUser() {
      await fetch("/api/logout", { method: "POST" });
      showToast("Logged out");
      loadState();
    }

    async function topUpDemo() {
      const res = await fetch("/api/topup", { method: "POST" });
      const data = await res.json();
      if (!res.ok) return showToast(data.error || "Please login first");
      showToast(data.message);
      loadState();
    }

    async function placeBet() {
      if (!selectedPick) return showToast("Pehle kisi match ka odds select karein");
      const stake = parseFloat(document.getElementById("slipStake").value);
      const res = await fetch("/api/bet", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...selectedPick, stake })
      });
      const data = await res.json();
      if (!res.ok) return showToast(data.error || "Bet failed");
      showToast(data.message);
      loadState();
    }

    async function playInstantGame(name) {
      const stake = 100;
      const odds = 1.90;
      const res = await fetch("/api/bet", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          match_id: null,
          match_label: `${name} Instant Round`,
          pick: `${name} Spin`,
          odds,
          stake
        })
      });
      const data = await res.json();
      if (!res.ok) return showToast(data.error || "Login to play demo round");
      showToast(`${name} demo round placed (₹100 @ 1.90)`);
      loadState();
    }

    async function publishMatch() {
      const payload = {
        category: document.getElementById("admCategory").value,
        sport: document.getElementById("admSport").value.trim(),
        league: document.getElementById("admLeague").value.trim(),
        team1: document.getElementById("admTeam1").value.trim(),
        team2: document.getElementById("admTeam2").value.trim(),
        score_time: document.getElementById("admScore").value.trim() || "Upcoming",
        w1: parseFloat(document.getElementById("admW1").value || 1.85),
        draw_odds: parseFloat(document.getElementById("admDraw").value || 3.20),
        w2: parseFloat(document.getElementById("admW2").value || 2.05)
      };
      const res = await fetch("/api/admin/match", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      const data = await res.json();
      if (!res.ok) return showToast(data.error || "Fill Sport, Team 1 & Team 2");
      showToast("Match published!");
      loadState();
    }

    async function settleBet(id, outcome) {
      const res = await fetch("/api/admin/settle", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id, outcome })
      });
      const data = await res.json();
      if (!res.ok) return showToast(data.error || "Settle failed");
      showToast(data.message);
      loadState();
    }

    loadState();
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
        user = get_current_user(conn)
        matches = [dict(r) for r in conn.execute("SELECT * FROM matches ORDER BY id DESC").fetchall()]
        bets = []
        if user:
            bets = [
                dict(r)
                for r in conn.execute("SELECT * FROM bets WHERE user_id = ? ORDER BY id DESC LIMIT 30", (user["id"],)).fetchall()
            ]
        return jsonify({
            "user": dict(user) if user else None,
            "matches": matches,
            "bets": bets,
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
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            return jsonify({"error": "Yeh Gmail pehle se registered hai. Log in karein."}), 400

        pw_hash = generate_password_hash(password)
        cur = conn.execute(
            "INSERT INTO users (email, phone, password_hash, balance) VALUES (?, ?, ?, 5000.0)",
            (email, phone, pw_hash),
        )
        conn.commit()
        session["user_id"] = cur.lastrowid
        return jsonify({"message": "Account created successfully."})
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
        return jsonify({"message": "Login successful."})
    finally:
        conn.close()


@app.post("/api/logout")
def api_logout():
    session.pop("user_id", None)
    return jsonify({"message": "Logged out."})


@app.post("/api/topup")
def api_topup():
    conn = get_db()
    try:
        user = get_current_user(conn)
        if not user:
            return jsonify({"error": "Pehle Log in ya Register karein."}), 401
        conn.execute("UPDATE users SET balance = balance + 1000.0 WHERE id = ?", (user["id"],))
        conn.commit()
        return jsonify({"message": "₹1,000 demo balance added."})
    finally:
        conn.close()


@app.post("/api/bet")
def api_bet():
    data = request.get_json(force=True) or {}
    match_id = data.get("match_id")
    match_label = str(data.get("match_label", "")).strip()
    pick = str(data.get("pick", "")).strip()
    odds = float(data.get("odds", 0))
    stake = float(data.get("stake", 0))

    if not match_label or not pick or odds <= 1 or stake <= 0:
        return jsonify({"error": "Invalid bet details."}), 400

    conn = get_db()
    try:
        user = get_current_user(conn)
        if not user:
            return jsonify({"error": "Bet lagane ke liye Log in ya Register karein."}), 401
        if stake > user["balance"]:
            return jsonify({"error": "Insufficient balance."}), 400

        conn.execute("UPDATE users SET balance = balance - ? WHERE id = ?", (stake, user["id"]))
        conn.execute(
            """
            INSERT INTO bets (user_id, match_id, match_label, pick, odds, stake, status)
            VALUES (?, ?, ?, ?, ?, ?, 'OPEN')
            """,
            (user["id"], match_id, match_label, pick, odds, stake),
        )
        conn.commit()
        return jsonify({"message": f"Bet placed: {pick} @ {odds} (₹{stake})"})
    finally:
        conn.close()


@app.post("/api/admin/match")
def api_admin_match():
    data = request.get_json(force=True) or {}
    category = str(data.get("category", "Live")).strip() or "Live"
    sport = str(data.get("sport", "")).strip()
    league = str(data.get("league", "")).strip() or "Featured League"
    team1 = str(data.get("team1", "")).strip()
    team2 = str(data.get("team2", "")).strip()
    score_time = str(data.get("score_time", "")).strip() or "Upcoming"
    w1 = float(data.get("w1", 1.85))
    draw_odds = float(data.get("draw_odds", 3.20))
    w2 = float(data.get("w2", 2.05))

    if not sport or not team1 or not team2:
        return jsonify({"error": "Sport, Team 1 aur Team 2 zaroori hain."}), 400

    conn = get_db()
    try:
        conn.execute(
            """
            INSERT INTO matches (category, sport, league, team1, team2, score_time, w1, draw_odds, w2)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (category, sport, league, team1, team2, score_time, w1, draw_odds, w2),
        )
        conn.commit()
        return jsonify({"message": "Match published."})
    finally:
        conn.close()


@app.post("/api/admin/settle")
def api_admin_settle():
    data = request.get_json(force=True) or {}
    bet_id = int(data.get("id", 0))
    outcome = str(data.get("outcome", "")).upper()
    if outcome not in ("WON", "LOST"):
        return jsonify({"error": "Invalid outcome."}), 400

    conn = get_db()
    try:
        bet = conn.execute("SELECT * FROM bets WHERE id = ? AND status = 'OPEN'", (bet_id,)).fetchone()
        if not bet:
            return jsonify({"error": "Open bet nahi mila."}), 404

        if outcome == "WON":
            payout = round(bet["stake"] * bet["odds"], 2)
            conn.execute("UPDATE users SET balance = balance + ? WHERE id = ?", (payout, bet["user_id"]))
            msg = f"Bet #{bet_id} WON! ₹{payout} credit hua."
        else:
            msg = f"Bet #{bet_id} LOST settle hua."

        conn.execute("UPDATE bets SET status = ? WHERE id = ?", (outcome, bet_id))
        conn.commit()
        return jsonify({"message": msg})
    finally:
        conn.close()
