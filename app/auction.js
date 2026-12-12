import {auctionAnalytics} from './auction-analytics.mjs';
import {bidBlockReason} from './action-feedback.mjs';
import {SIMULATION_VERSION} from '../sim/engine.mjs';
import {validAuctionSave} from './saved-game.mjs';
import {aiCompletionReserve} from './auction-ai.mjs';
import { AUCTION_SET_DEFINITIONS, setId, setCards, preparePool, setProgress } from './auction-sets.mjs';
import { bestLineup, lineupIssues, completeSquads, auctionConfigurationIssue } from './franchise-tools.mjs';
import { createAuctionFeatures } from './auction-features.mjs';
import { applyFranchiseTheme } from "./franchise-theme.mjs?v=stats-1";
import { SEASON_2026 } from "./auction-2026.mjs?v=context-runs-1";
// Powerplay · IPL Auction System V5
// 1. Interactive 2026 Retention Chooser: customize your franchise retentions with real-time BCCI deduction slabs
// 2. Real-Time Multiplayer Auction Room: join via code or direct shareable link, in-room chat, instant franchise switching, retention selection, synchronized live bidding, and host controls
// 3. Expanded 2026 Active Pool: 379 modern IPL players (~350-370 in auction pool)

import {
  AUCTION_SETS,
  DEFAULT_FRANCHISES,
  AUCTION_PLAYERS,
  ALL_PLAYERS_2026,
  AUCTION_MODES,
  MEGA_RETENTION_COSTS,
  MEGA_UNCAPPED_COST,
  FULL_PURSE,
  getNextBid,
  getQuickBid,
  formatPurse,
  calculatePurse
} from "./auction-data.js?v=stats-1";
import { SQUAD, MAX_OVERSEAS, MIN_BOWLERS, chemistry, shifts } from "./rules.mjs";

export function createAuction(ctx) {
  if (ctx.data?.cards) {
    ctx.data.officialContracts2026 = SEASON_2026.finalSquads;
    ctx.data.officialSquads2026 = Object.fromEntries(Object.entries(SEASON_2026.finalSquads).map(([code, squad]) => [SEASON_2026.franchises[code].name, squad.map(p => p.key)]));
    if (!ctx.data.ratingMetadata) Object.assign(ctx.data.cards, SEASON_2026.cards);
    // Every format reads the same performance rating as its displayed card.
    for (const p of [...AUCTION_PLAYERS, ...ALL_PLAYERS_2026]) {
      const c=ctx.data.cards[p.key];
      if(c) Object.assign(p,{bat:c.bat,bowl:c.bowl,overall:c.overall});
    }
  }
  const {
    data,
    card,
    playerCard,
    icon,
    esc,
    place,
    side,
    nameParts,
    openSheet,
    closeSheet,
    inspect,
    render: parentRender,
    state: appState,
    sim,
    createSeason
  } = ctx;

  const SAVE_KEY = "powerplay_auction_v9";
  const BC_NAME = "powerplay_auction_room_v9";

  // Audio synthesizer for wooden gavel & auction blips
  let audioCtx = null;
  function playSound(type) {
    if (!session.sound) return;
    try {
      audioCtx ??= new (window.AudioContext || window.webkitAudioContext)();
      if (audioCtx.state === "suspended") audioCtx.resume().catch(()=>{});
      const t = audioCtx.currentTime;

      if (type === "gavel") {
        const osc = audioCtx.createOscillator();
        const gain = audioCtx.createGain();
        osc.type = "triangle";
        osc.frequency.setValueAtTime(140, t);
        osc.frequency.exponentialRampToValueAtTime(30, t + 0.12);
        gain.gain.setValueAtTime(0.8, t);
        gain.gain.exponentialRampToValueAtTime(0.01, t + 0.12);
        osc.connect(gain);
        gain.connect(audioCtx.destination);
        osc.start(t);
        osc.stop(t + 0.12);
      } else if (type === "bid") {
        const osc = audioCtx.createOscillator();
        const gain = audioCtx.createGain();
        osc.type = "sine";
        osc.frequency.setValueAtTime(540, t);
        osc.frequency.exponentialRampToValueAtTime(720, t + 0.08);
        gain.gain.setValueAtTime(0.3, t);
        gain.gain.exponentialRampToValueAtTime(0.01, t + 0.08);
        osc.connect(gain);
        gain.connect(audioCtx.destination);
        osc.start(t);
        osc.stop(t + 0.08);
      } else if (type === "tick") {
        const osc = audioCtx.createOscillator();
        const gain = audioCtx.createGain();
        osc.type = "sine";
        osc.frequency.setValueAtTime(880, t);
        osc.frequency.exponentialRampToValueAtTime(440, t + 0.04);
        gain.gain.setValueAtTime(0.2, t);
        gain.gain.exponentialRampToValueAtTime(0.01, t + 0.04);
        osc.connect(gain);
        gain.connect(audioCtx.destination);
        osc.start(t);
        osc.stop(t + 0.04);
      } else if (type === "sold") {
        playSound("gavel");
        setTimeout(() => playSound("gavel"), 160);
      }
    } catch {}
  }

  // Toast notification for link sharing and quick alerts
  function showToast(msg) {
    if (typeof document === "undefined") return;
    try {
      let t = document.getElementById("auc-toast");
      if (!t) {
        t = document.createElement("div");
        t.id = "auc-toast";
        t.style.cssText = "position:fixed;bottom:24px;left:50%;transform:translateX(-50%) translateY(0);background:#0f172a;color:#fff;border:1px solid var(--gold);padding:10px 20px;border-radius:999px;font:600 13px var(--text);box-shadow:0 8px 32px rgba(0,0,0,0.7);z-index:99999;pointer-events:none;transition:opacity 0.25s ease,transform 0.25s ease;";
        document.body.appendChild(t);
      }
      t.textContent = msg;
      t.style.opacity = "1";
      t.style.transform = "translateX(-50%) translateY(0)";
      clearTimeout(t._timer);
      t._timer = setTimeout(() => {
        t.style.opacity = "0";
        t.style.transform = "translateX(-50%) translateY(12px)";
      }, 3000);
    } catch {}
  }

  // Celebration Confetti on player sold
  function launchConfetti() {
    if (typeof window === "undefined" || typeof document === "undefined") return;
    try {
      let canvas = document.getElementById("auc-confetti-canvas");
      if (!canvas) {
        canvas = document.createElement("canvas");
        canvas.id = "auc-confetti-canvas";
        canvas.style.cssText = "position:fixed;top:0;left:0;width:100vw;height:100vh;pointer-events:none;z-index:9999;";
        document.body.appendChild(canvas);
      }
      const ctx = canvas.getContext("2d");
      const width = canvas.width = window.innerWidth;
      const height = canvas.height = window.innerHeight;
      const colors = ["#ffc72c", "#ff4655", "#00d2ff", "#a855f7", "#10b981", "#ffffff", "#f97316"];
      const particles = Array.from({ length: 65 }, () => ({
        x: width * (0.35 + Math.random() * 0.3),
        y: height * 0.45,
        vx: (Math.random() - 0.5) * 16,
        vy: -Math.random() * 12 - 5,
        size: Math.random() * 8 + 4,
        color: colors[Math.floor(Math.random() * colors.length)],
        rotation: Math.random() * 360,
        rotSpeed: (Math.random() - 0.5) * 10,
        alpha: 1.0
      }));
      const startTime = Date.now();
      function draw() {
        const elapsed = Date.now() - startTime;
        if (elapsed > 2500) {
          ctx.clearRect(0, 0, width, height);
          canvas.remove();
          return;
        }
        ctx.clearRect(0, 0, width, height);
        for (const p of particles) {
          p.x += p.vx;
          p.y += p.vy;
          p.vy += 0.35;
          p.rotation += p.rotSpeed;
          p.alpha = Math.max(0, 1 - elapsed / 2500);
          ctx.save();
          ctx.globalAlpha = p.alpha;
          ctx.translate(p.x, p.y);
          ctx.rotate((p.rotation * Math.PI) / 180);
          ctx.fillStyle = p.color;
          ctx.fillRect(-p.size / 2, -p.size / 2, p.size, p.size * 0.6);
          ctx.restore();
        }
        requestAnimationFrame(draw);
      }
      requestAnimationFrame(draw);
    } catch {}
  }

  // Build mode initial setup
  function buildModeSetup(modeKey) {
    const franchises = JSON.parse(JSON.stringify(DEFAULT_FRANCHISES));
    if (modeKey === "retentions_2026") {
      for (const [code, source] of Object.entries(SEASON_2026.franchises)) {
        franchises[code] = structuredClone(source);
        const f = franchises[code];
        f.retentions = structuredClone(f.startingSquad);
        f.squad = f.retentions.map(p => ({ ...p, retention: true }));
        f.purse = f.startingPurse;
      }
      const retained = new Set(Object.values(franchises).flatMap(f => f.squad.map(p => p.key)));
      return { franchises, pool: structuredClone(SEASON_2026.pool.filter(p => !retained.has(p.key))) };
    }
    if (modeKey === "mega_2026" || modeKey === "mega") {
      for (const [code, roster] of Object.entries(SEASON_2026.finalSquads)) {
        const f = franchises[code];
        f.eligibleRoster = structuredClone(roster);
        f.retentions = roster.filter(p => !p.uncapped).sort((a,b) => b.overall-a.overall).slice(0,5);
      }
    }

    if (modeKey === "full_2026" || modeKey === "full") {
      for (const code in franchises) {
        const f = franchises[code];
        f.retentions = [];
        f.squad = [];
        f.purse = FULL_PURSE;
      }
      return {
        franchises,
        pool: structuredClone([...new Map([...Object.values(SEASON_2026.finalSquads).flat(), ...SEASON_2026.pool].map(p=>[p.key,p])).values()])
      };
    }

    if (modeKey === "mega_2026" || modeKey === "mega") {
      const retainedHashes = new Set();
      for (const code in franchises) {
        const f = franchises[code];
        const sortedRets = [...f.retentions].sort((a, b) => (b.overall || 70) - (a.overall || 70)).slice(0, 6);
        let spent = 0;
        let cappedIdx = 0;
        const finalRets = [];

        sortedRets.forEach(r => {
          let cost = 18;
          if (r.uncapped) {
            cost = MEGA_UNCAPPED_COST;
          } else {
            cost = MEGA_RETENTION_COSTS[cappedIdx] || 11;
            cappedIdx++;
          }
          spent += cost;
          finalRets.push({ ...r, price: cost });
          if (r.key) retainedHashes.add(r.key.split(":")[0]);
        });

        f.retentions = finalRets;
        f.purse = +(FULL_PURSE - spent).toFixed(2);
        f.squad = finalRets.map(r => ({
          key: r.key,
          name: r.name,
          price: r.price,
          role: r.role,
          overseas: r.overseas,
          uncapped: r.uncapped,
          overall: r.overall,
          retention: true
        }));
      }

      const pool = [...new Map([...Object.values(SEASON_2026.finalSquads).flat(), ...SEASON_2026.pool].map(p => [p.key, p])).values()].filter(p => {
        const h = p.key ? p.key.split(":")[0] : "";
        return !retainedHashes.has(h);
      });

      return { franchises, pool: JSON.parse(JSON.stringify(pool)) };
    }

    // Default: IPL 2026 Auction Replay (Interactive customizable)
    const retainedKeys = new Set();
    for (const code in franchises) {
      const f = franchises[code];
      f.squad = f.retentions.map(r => {
        retainedKeys.add(r.key);
        return {
          key: r.key,
          name: r.name,
          price: r.price,
          role: r.role,
          overseas: r.overseas,
          uncapped: r.uncapped,
          overall: r.overall,
          retention: true
        };
      });
    }

    const pool = AUCTION_PLAYERS.filter(p => !retainedKeys.has(p.key));

    return {
      franchises,
      pool: JSON.parse(JSON.stringify(pool))
    };
  }

  let auctionSaveRecovery = null, auctionSavePreserved = true, auctionStorageWarning = false;
  function initSession(targetMode = null) {
    let saved = null;
    if (targetMode) {
      try { const previous = JSON.parse(localStorage.getItem(SAVE_KEY)); if (validAuctionSave(previous, auctionSetCards)) saved = previous; } catch {}
    }
    if (!targetMode) {
      let raw;
      try {
        raw = localStorage.getItem(SAVE_KEY);
        saved = JSON.parse(raw);
        if (raw && (!validAuctionSave(saved, auctionSetCards) ||
          (AUCTION_MODES[saved.mode] && saved.dataVersion !== 2026113002))) throw new Error('Incompatible save');
      } catch {
        if (raw) {
          auctionSaveRecovery = raw; auctionSavePreserved = false;
          try { localStorage.setItem(SAVE_KEY + '-recovery', raw); auctionSavePreserved = true; } catch {auctionStorageWarning=true;}
          return {...initSession('retentions_2026'), phase: 'recovery'};
        }
      }
    }

    if(saved?.mode&&!AUCTION_MODES[saved.mode]&&saved.franchises&&Array.isArray(saved.pool)&&!targetMode)return {...saved,phase:'retired',multiplayer:{...saved.multiplayer,active:false}};

    const hasM1 = saved?.pool?.some(p => p.category === "M1" || p.set?.includes("Marquee Set 1"));
    if (saved && saved.franchises && saved.pool && (saved.dataVersion === 2026113002 || (hasM1 && saved.phase === "room")) && !targetMode) {
      if (!saved.bidTimer) saved.bidTimer = 10;
      if(saved.multiplayer?.active)saved.connectionStatus='Syncing room…';
      return saved;
    }

    const requested=targetMode||saved?.mode;
    const mode = AUCTION_MODES[requested]?requested:"retentions_2026";
    const setup = buildModeSetup(mode);

    return {
      mode,
      dataVersion: 2026113002,
      phase: targetMode ? "hub" : (saved?.phase || "hub"), // "hub" | "room" | "squad" | "summary" | "mode" | "mp-lobby" | "mp-hub"
      userTeam: saved?.userTeam || "CSK",
      franchises: setup.franchises,
      pool: setup.pool,
      lotIndex: 0,
      currentBid: setup.pool[0]?.basePrice || 2.0,
      leadingTeam: null,
      gavelCount: 0,
      history: [],
      autoBidMax: null,
      userPassed: false,
      speed: "normal",
      bidTimer: 10,
      sound: true,
      soldList: [],
      unsoldList: [],
      activeFilter: "ALL",
      playingXI: null,
      multiplayer: {
        active: false,
        code: "",
        playerId: "",
        room: null,
        chatOpen: false
      }
    };
  }

  function refreshRatings(target) {
    const franchises=Object.values(target.franchises || {});
    const players=[...(target.pool || []),...(target.soldList || []),...(target.unsoldList || []),...franchises.flatMap(f=>[...(f.squad || []),...(f.retentions || []),...(f.eligibleRoster || []),...(f.startingSquad || [])])];
    for(const p of players) {
      const c=data?.cards?.[p.key];
      if(c) {
        Object.assign(p,{name:c.full||p.name,aliases:c.aliases||p.aliases});
        if(!target.serverDriven)Object.assign(p,{bat:c.bat,bowl:c.bowl,overall:c.overall});
        else if(target.ratingSnapshot?.[p.key])Object.assign(p,target.ratingSnapshot[p.key]);
      }
    }
  }
  const auctionSetCards = setCards(data.cards,ALL_PLAYERS_2026);
  function normalizePool(target) {
    const started=target.phase==='room' || target.lotIndex>0 || target.soldList?.length || target.unsoldList?.length;
    const pool=(target.pool||[]).map(p=>({...p,set:setId(p,auctionSetCards[p.key],target.mode),category:setId(p,auctionSetCards[p.key],target.mode)}));
    target.pool=preparePool(pool,auctionSetCards,started?target.lotIndex+1:0,target.mode);
  }
  let session = initSession();
  normalizePool(session);
  refreshRatings(session);
  let timerId = null;
  let bidCountdownInterval = null;
  let aiBidTimeout = null;
  let bidTimeRemaining = session.bidTimer || 10;
  let bidStartTime = null;
  let bidDurationMs = 10000;
  let autoAdvanceTimer = null;
  let broadcastChannel = null;
  let pollAbortController = null;

  const applyTeamTheme = code => applyFranchiseTheme(code);

  try {
    broadcastChannel = new BroadcastChannel(BC_NAME);
    broadcastChannel.onmessage = e => {
      if (session.multiplayer?.active && e.data?.code === session.multiplayer.code) {
        onRoomUpdated(e.data.room);
      }
    };
  } catch {}

  const NAME_KEY = 'powerplay_display_name_v1';
  function savedDisplayName() { try { return localStorage.getItem(NAME_KEY) || ''; } catch { return ''; } }
  function saveDisplayName(name) { try { localStorage.setItem(NAME_KEY, name); } catch {} }
  function roomSessions() {
    try { return JSON.parse(localStorage.getItem('powerplay-private-rooms-v1')) || {}; } catch { return {}; }
  }
  function rememberRoom() {
    const mp=session.multiplayer;
    if(!mp?.sessionToken)return;
    try { const rooms=roomSessions();rooms[mp.code]={code:mp.code,playerId:mp.playerId,sessionToken:mp.sessionToken,team:session.userTeam,watchlist:session.watchlist||[],watchlistCeilings:session.watchlistCeilings||{}};localStorage.setItem('powerplay-private-rooms-v1',JSON.stringify(rooms)); } catch {}
  }
  function save() {
    rememberRoom();
    try {
      if(!session.multiplayer?.active){
        session.events ??= [];
        for(const item of [...(session.history||[])].reverse()) {
          item.time ??= Date.now();
          item.key ??= session.pool[session.lotIndex]?.key;
          const signature=JSON.stringify(item);
          if(!session.events.some(e=>e.signature===signature))session.events.push({...item,signature,time:Date.now(),type:item.type||'auction'});
        }
      }
      if (auctionSavePreserved) {localStorage.setItem(SAVE_KEY, JSON.stringify(session));auctionStorageWarning=false;}
    } catch {auctionStorageWarning=true;}
  }

  function currentLot() {
    if (session.multiplayer?.active && session.multiplayer.room) {
      const r = session.multiplayer.room;
      return r.pool[r.lotIndex] || null;
    }
    return session.pool[session.lotIndex] || null;
  }

  function userFranchise() {
    if (session.multiplayer?.active && session.multiplayer.room) {
      const myPlayer = session.multiplayer.room.players.find(p => p.id === session.multiplayer.playerId);
      const team = myPlayer?.team || session.userTeam;
      return session.multiplayer.room.franchises[team] || session.franchises[team];
    }
    return session.franchises[session.userTeam];
  }

  function stopTimer() {
    if (timerId) {
      clearTimeout(timerId);
      timerId = null;
    }
    if (aiBidTimeout) {
      clearTimeout(aiBidTimeout);
      aiBidTimeout = null;
    }
    if (bidCountdownInterval) {
      clearInterval(bidCountdownInterval);
      bidCountdownInterval = null;
    }
    if (autoAdvanceTimer) {
      clearTimeout(autoAdvanceTimer);
      autoAdvanceTimer = null;
    }
  }

  let lastTickSecond = -1;
  let lastTickClock = '';
  function updateBidTimerDOM(fraction, secRemaining) {
    const isMp = session.multiplayer?.active;
    const mpRoom = session.multiplayer?.room;
    const duration = isMp && mpRoom?.clockDuration ? mpRoom.clockDuration : (isMp && mpRoom?.bidTimer ? mpRoom.bidTimer : (session.bidTimer || 10));

    if (fraction === undefined) {
      secRemaining = bidTimeRemaining;
      fraction = Math.max(0, Math.min(1, secRemaining / duration));
    }

    // Audio tick on final 5 seconds
    const clock=isMp?mpRoom:session;
    if (clock?.phase==='room' && clock.gavelCount===0 && !clock.paused && secRemaining <= 5 && secRemaining > 0 && secRemaining !== lastTickSecond) {
      playSound("tick");
      lastTickSecond = secRemaining;
    } else if (secRemaining > 5) {
      lastTickSecond = -1;
    }

    const valEl = document.getElementById("auc-bid-timer-val");
    const clockTextEl = document.getElementById("auc-bid-clock-text");
    const barEl = document.getElementById("auc-bid-timer-bar");
    const pillEl = document.getElementById("auc-bid-timer-pill");

    if (valEl) valEl.textContent = `${secRemaining}s`;
    if (clockTextEl) clockTextEl.textContent = `${secRemaining}s`;

    if (barEl) {
      barEl.style.width = `${Math.max(0, Math.min(100, fraction * 100)).toFixed(1)}%`;
      barEl.classList.toggle("urgent", secRemaining <= 3);
      barEl.classList.toggle("warning", secRemaining > 3 && secRemaining <= 5);
    }
    if (pillEl) {
      pillEl.classList.toggle("urgent", secRemaining <= 3);
    }
  }

  function resetBidTimer() {
    const r=session.multiplayer?.active?session.multiplayer.room:session;
    const clockKey=`${r?.code||'solo'}:${currentLot()?.key}:${r?.timerStart??Date.now()}:${r?.gavelCount}`;
    if(lastTickClock!==clockKey){lastTickSecond=-1;lastTickClock=clockKey;}
    if (bidCountdownInterval) {
      clearInterval(bidCountdownInterval);
      bidCountdownInterval = null;
    }
    if (aiBidTimeout) {
      clearTimeout(aiBidTimeout);
      aiBidTimeout = null;
    }

    const isMp = session.multiplayer?.active;
    const mpRoom = session.multiplayer?.room;
    const duration = isMp && mpRoom?.clockDuration ? mpRoom.clockDuration : (isMp && mpRoom?.bidTimer ? mpRoom.bidTimer : (session.bidTimer || 10));

    bidTimeRemaining = duration;
    bidStartTime = isMp && mpRoom?.serverDriven ? (mpRoom.timerEndsAt ? (mpRoom.timerEndsAt-duration)*1000 : mpRoom.timerStart*1000) + (session.clockOffset || 0) : Date.now();
    bidDurationMs = duration * 1000;

    // Immediately snap progress bar to 100% width and clear warning/urgent states
    const initialRemaining=mpRoom?.paused?(mpRoom.pausedRemaining??duration):Math.max(0,duration-(Date.now()-bidStartTime)/1000);
    bidTimeRemaining=Math.ceil(initialRemaining);
    updateBidTimerDOM(initialRemaining/duration,Math.ceil(initialRemaining));

    bidCountdownInterval = setInterval(() => {
      const isRoomPhase = (isMp && mpRoom ? mpRoom.phase : session.phase) === "room";
      const gCount = isMp && mpRoom ? mpRoom.gavelCount : session.gavelCount;
      const lot = currentLot();

      if (!lot || !isRoomPhase || gCount >= 3 || gCount === -1) {
        clearInterval(bidCountdownInterval);
        bidCountdownInterval = null;
        return;
      }

      const elapsed = mpRoom?.paused ? (duration-(mpRoom.pausedRemaining??duration))*1000 : Date.now() - bidStartTime;
      const remainingMs = Math.max(0, bidDurationMs - elapsed);
      const secRemaining = Math.ceil(remainingMs / 1000);
      const fraction = remainingMs / bidDurationMs;

      bidTimeRemaining = secRemaining;
      updateBidTimerDOM(fraction, secRemaining);

      if (remainingMs <= 0) {
        clearInterval(bidCountdownInterval);
        bidCountdownInterval = null;
        if (isMp) {
          const isHost = mpRoom?.players?.find(p => p.id === session.multiplayer.playerId)?.isHost;
          if (!mpRoom?.serverDriven && isHost) {
            mpAct("timeout");
          }
        } else {
          advanceGavelOnTimeout();
        }
      }
    }, 100);

    // Schedule AI counter-bid or multiplayer bot check
    if (isMp) {
      const isHost = mpRoom?.players?.find(p => p.id === session.multiplayer.playerId)?.isHost;
      if (!mpRoom?.serverDriven && isHost && mpRoom?.phase === "room" && mpRoom?.gavelCount < 3 && mpRoom?.gavelCount !== -1) {
        const delay = duration === 5 ? 1600 : 3500;
        aiBidTimeout = setTimeout(() => {
          mpAct("ai-check");
        }, delay);
      }
    } else {
      if (session.phase === "room" && session.gavelCount < 3 && session.gavelCount !== -1) {
        scheduleAiCounterBid();
      }
    }
  }

  function scheduleAiCounterBid() {
    if (aiBidTimeout) {
      clearTimeout(aiBidTimeout);
      aiBidTimeout = null;
    }
    const lot = currentLot();
    if (!lot || session.phase !== "room" || session.gavelCount >= 3 || session.gavelCount === -1) return;

    const nextBid = session.leadingTeam ? getNextBid(session.currentBid) : lot.basePrice;

    // 1. Check user auto-bid first
    if (session.autoBidMax != null && session.autoBidMax >= nextBid && session.leadingTeam !== session.userTeam && !session.userPassed) {
      const user = userFranchise();
      if (user.purse >= nextBid && user.squad.length < 25 && (!lot.overseas || user.squad.filter(p => p.overseas).length < 8)) {
        aiBidTimeout = setTimeout(() => {
          if (session.phase !== "room" || session.gavelCount >= 3 || session.gavelCount === -1) return;
          if(currentLot()?.key!==lot.key||session.userPassed||session.autoBidMax==null||session.autoBidMax<nextBid)return;
          if (session.leadingTeam === session.userTeam) return;
          placeBid(session.userTeam, nextBid);
          updateAuctionRoomDOM();
        }, 700);
        return;
      }
    }

    // 2. Evaluate AI franchises for counter-bid
    const candidates = [];
    for (const code in session.franchises) {
      if (code === session.userTeam) continue;
      if (code === session.leadingTeam) continue;
      const f = session.franchises[code];
      if (f.purse < nextBid || f.squad.length >= 25) continue;
      if (lot.overseas && f.squad.filter(p => p.overseas).length >= 8) continue;
      const valuation = calculateValuation(code, lot);
      if (valuation >= nextBid) {
        candidates.push({ code, valuation });
      }
    }

    if (candidates.length > 0) {
      candidates.sort((a, b) => b.valuation - a.valuation);
      const chosen = candidates[0].code;
      const duration = session.bidTimer || 10;
      const delay = session.speed === "fast" ? 500 : session.speed === "instant" ? 30 :
        (duration === 5 ? (1200 + Math.random() * 1200) : (2500 + Math.random() * 2500));

      aiBidTimeout = setTimeout(() => {
        if (session.phase !== "room" || session.gavelCount >= 3 || session.gavelCount === -1) return;
        placeBid(chosen, nextBid);
        updateAuctionRoomDOM();

        // Check user auto-bid counter
        const user = userFranchise();
        const uNext = getNextBid(nextBid);
        if (session.autoBidMax != null && session.autoBidMax >= uNext && session.leadingTeam !== session.userTeam && !session.userPassed && user.purse >= uNext) {
          setTimeout(() => {
            if (session.phase === "room" && session.gavelCount===0 && currentLot()?.key===lot.key && !session.userPassed && session.leadingTeam !== session.userTeam && session.autoBidMax >= getNextBid(session.currentBid)) {
              placeBid(session.userTeam, getNextBid(session.currentBid));
              updateAuctionRoomDOM();
            }
          }, 700);
        }
      }, delay);
    }
  }

  function scheduleAutoAdvance() {
    if (session.multiplayer?.room?.serverDriven) return;
    if (autoAdvanceTimer) clearTimeout(autoAdvanceTimer);
    autoAdvanceTimer = setTimeout(() => {
      autoAdvanceTimer = null;
      if (session.multiplayer?.active) {
        const isHost = session.multiplayer.room?.players?.find(p => p.id === session.multiplayer.playerId)?.isHost;
        if (isHost && session.multiplayer.room?.phase === "room") {
          mpAct("next-lot");
        }
      } else {
        if (session.phase === "room") {
          actions["auc-next-lot"]();
        }
      }
    }, 2500);
  }

  function advanceGavelOnTimeout() {
    const lot = currentLot();
    if (!lot) return;

    if (session.leadingTeam == null) {
      session.gavelCount = -1;
      session.history.unshift({
        type: "unsold", key:lot.key,
        text: `❌ Mallika: ${lot.name} is UNSOLD at base price ${formatPurse(lot.basePrice || 2.0)}.`
      });
      if (!session.unsoldList.some(p => p.key === lot.key)) session.unsoldList.push(lot);
      playSound("gavel");
      save();
      updateAuctionRoomDOM();
      scheduleAutoAdvance();
    } else {
      finalizeSale(lot, session.leadingTeam, session.currentBid);
      updateAuctionRoomDOM();
    }
  }

  function updateChatDOM(chat) {
    const chatContainer = document.getElementById("mp-room-chat-list") || document.getElementById("mp-lobby-chat-list");
    if (!chatContainer || !chat) return;
    const isAtBottom = (chatContainer.scrollHeight - chatContainer.scrollTop - chatContainer.clientHeight) < 80;
    const recent = chat.slice(-200);
    const signature=JSON.stringify(recent);
    if(chatContainer.dataset.messages===signature)return;
    chatContainer.dataset.messages=signature;
    chatContainer.innerHTML = recent.map(m => `
      <div class="feed-item chat-bubble" style="display:flex;flex-direction:column;align-items:flex-start;gap:2px;padding:4px 8px;font-size:12px;">
        <div class="row between" style="width:100%;font-size:11px;">
          <span style="font-weight:700;color:${m.team ? "var(--gold)" : "var(--dim)"}">${m.team ? `[${m.team}] ` : ""}${esc(m.sender)}</span>
          <span class="muted" style="font-size:10px;">${m.time || ""}</span>
        </div>
        <span style="font-size:12px;word-break:break-word;">${esc(m.text)}</span>
      </div>
    `).join("");
    if (isAtBottom) {
      chatContainer.scrollTop = chatContainer.scrollHeight;
    }
  }

  function updateAuctionRoomDOM() {
    const stage = document.querySelector(".auction-stage");
    if (!stage) {
      parentRender();
      return;
    }

    const lot = currentLot();
    if (!lot) {
      parentRender();
      return;
    }

    const user = userFranchise();
    const isMp = session.multiplayer?.active;
    const mpRoom = session.multiplayer?.room;
    const curBid = isMp && mpRoom ? mpRoom.currentBid : session.currentBid;
    const leadingTeam = isMp && mpRoom ? mpRoom.leadingTeam : session.leadingTeam;
    const gavelCount = isMp && mpRoom ? mpRoom.gavelCount : session.gavelCount;
    const historyList = isMp && mpRoom ? mpRoom.history : session.history;
    const nextBid = session.multiplayer?.active ? nextRoomBid(session.multiplayer.room) : (session.leadingTeam ? getNextBid(curBid) : currentLot()?.basePrice);
    const isLeading = leadingTeam === user.code;
    const leadingF = leadingTeam ? (isMp ? mpRoom.franchises[leadingTeam] : session.franchises[leadingTeam]) : null;
    const isSold = gavelCount >= 3;
    const isUnsold = gavelCount === -1;

    // 1. Current bid amount
    const bidAmtEl = stage.querySelector(".current-bid-amount");
    if (bidAmtEl) bidAmtEl.textContent = formatPurse(curBid);

    // 2. Current bid leading team
    const bidTeamEl = stage.querySelector(".current-bid-team");
    if (bidTeamEl) {
      if (leadingF) {
        bidTeamEl.innerHTML = `
          <div class="bid-team-crest" style="background:rgba(255,255,255,0.06);padding:4px"><img src="/app/icons/teams/${esc(leadingF.code || leadingF.ab)}.svg" alt="${esc(leadingF.ab)}" style="width:100%;height:100%;object-fit:contain"></div>
          <div>
            <div class="row" style="gap:6px;align-items:center;">
              <b style="font-size:16px;color:#fff">${esc(leadingF.name)}</b>
              ${leadingF.code === user.code ? `<span class="badge ok" style="font-size:10px;">You</span>` :
                (isMp && mpRoom?.players?.find(p => p.team === leadingTeam)) ? `<span class="badge star" style="font-size:10px;">${esc(mpRoom.players.find(p => p.team === leadingTeam).name)}</span>` :
                (isMp ? `<span class="badge" style="font-size:10px;background:#334155;color:#cbd5e1;">🤖 AI Bot</span>` : "")}
            </div>
            <div class="muted" style="font-size:12px">${leadingF.code === user.code ? "🌟 You are leading the bid" : (isMp && mpRoom?.players?.find(p => p.team === leadingTeam) ? `👤 Human bidder is in the lead` : (isMp ? `🤖 Counter-bid by AI bot` : `In the lead`))}</div>
          </div>
        `;
      } else {
        bidTeamEl.innerHTML = `<span class="muted" style="font-size:14px">Opening at base price</span>`;
      }
    }

    // 3. Gavel icon and status ticker
    const gavelWrap = stage.querySelector(".gavel-icon-wrap");
    if (gavelWrap) gavelWrap.classList.toggle("strike", gavelCount > 0);

    const callTicker = stage.querySelector(".bid-call-ticker");
    if (callTicker) {
      callTicker.innerHTML = `
        <span>
          ${mpRoom?.paused ? '<b>Auction paused · waiting for the host to resume.</b>' : isSold ? `🔨 <b style="color:var(--win)">SOLD to ${leadingF?.name || leadingTeam} for ${formatPurse(curBid)}!</b>` :
            isUnsold ? `❌ <b style="color:var(--warn)">UNSOLD at ${formatPurse(lot.basePrice || 2.0)}</b>` :
            gavelCount === 2 ? `⚠️ Going twice at ${formatPurse(curBid)}...` :
            gavelCount === 1 ? `⏳ Going once at ${formatPurse(curBid)}...` :
            `🎯 Bidding is active. Next minimum bid: <b>${formatPurse(nextBid)}</b>`}
        </span>
        <span class="muted" style="font-size:12px">Purse left: <b style="color:var(--gold)">${formatPurse(user.purse)}</b></span>
      `;
    }

    // 4. Bidding controls
    const controlsBox = stage.querySelector(".bidding-controls");
    if (controlsBox) {
      if (isSold || isUnsold) {
        controlsBox.innerHTML = `
          <div class="row" style="justify-content:center;gap:12px;align-items:center;">
            ${!isMp || mpRoom?.players?.find(p=>p.id===session.multiplayer.playerId)?.isHost ? `<button class="paddle-btn-primary" data-action="auc-next-lot">${icon("skip-forward")} Next Player</button>` : ''}
            <button class="btn ghost" data-action="auc-squad-view">${icon("users-three")} View Squad</button>
            <span class="muted" style="font-size:12px;">⏱️ Auto-advancing to next player in 2s...</span>
          </div>
        `;
      } else {
        const paddleBtn = controlsBox.querySelector(".paddle-btn-primary");
        const reason=controlsBox.querySelector('#auc-bid-reason');
        if(reason){reason.textContent=bidPending?'':bidBlockReason(auctionState(),user,lot,nextBid);reason.hidden=!reason.textContent;}
        if (paddleBtn) {
          paddleBtn.disabled = gavelCount !== 0 || !!mpRoom?.paused || isLeading || user.squad.length>=25 || (lot.overseas && user.squad.filter(p=>p.overseas).length>=(mpRoom?.maxOverseas||8)) || user.purse-nextBid<Math.max(0,18-user.squad.length-1)*.3;
          paddleBtn.innerHTML = `${icon("gavel")} RAISE PADDLE · ${formatPurse(nextBid)}`;
        }
        const incBtns = controlsBox.querySelectorAll(".quick-inc-btn[data-inc]");
        incBtns.forEach(btn => {
          const inc = +btn.dataset.inc;
          const amount=getQuickBid(curBid,lot.basePrice,!!leadingTeam,inc);
          btn.textContent=`Bid ${formatPurse(amount)}`;
          btn.disabled = gavelCount!==0 || !!mpRoom?.paused || isLeading || user.squad.length>=25 || (lot.overseas && user.squad.filter(p=>p.overseas).length>=(mpRoom?.maxOverseas||8)) || user.purse-amount<Math.max(0,18-user.squad.length-1)*.3;
          btn.title=bidBlockReason(auctionState(),user,lot,amount);
        });
        if(reason && !bidPending && !reason.textContent && [...incBtns].some(btn=>btn.disabled)){reason.textContent='Higher bids need more available purse.';reason.hidden=false;}

        // Update auto-bid panel
        const autoPanel = controlsBox.querySelector("#auc-autobid-panel");
        const activeInput = document.getElementById("auc-autobid-input");
        const isTyping = activeInput && document.activeElement === activeInput;
        if (autoPanel && !isTyping) {
          if (session.autoBidMax != null) {
            autoPanel.innerHTML = `
              <div class="row between" style="align-items:center;">
                <span class="autobid-active-pill">
                  🤖 Auto-Bid Active: Up to ₹${session.autoBidMax.toFixed(2)} Cr
                </span>
                <button type="button" class="btn ghost small" data-action="auc-cancel-autobid" style="color:var(--hot2);font-size:11px;padding:3px 8px;">✕ Cancel</button>
              </div>
            `;
          } else {
            autoPanel.innerHTML = `
              <div class="row between" style="align-items:center;flex-wrap:wrap;gap:6px;">
                <span class="muted" style="font-size:12px;font-weight:600;">🤖 Auto-Bid Ceiling:</span>
                <div class="row" style="gap:6px;align-items:center;">
                  <input type="number" id="auc-autobid-input" step="0.5" min="${nextBid}" max="${user.purse}" placeholder="₹ Cr"
                    style="width:80px;padding:5px 8px;background:var(--panel);border:1px solid var(--line);color:#fff;border-radius:6px;font-size:12px;"
                    onkeydown="if(event.key==='Enter') document.querySelector('[data-action=auc-set-autobid-btn]').click();" />
                  <button type="button" class="btn small" data-action="auc-set-autobid-btn" style="padding:4px 8px;font-size:11px;">Set</button>
                </div>
              </div>
              <div class="autobid-presets-row" style="margin-top:2px;">
                <button type="button" class="autobid-preset-btn" data-action="auc-preset-autobid" data-val="${(curBid + 2).toFixed(2)}">+₹2 Cr</button>
                <button type="button" class="autobid-preset-btn" data-action="auc-preset-autobid" data-val="${(curBid + 5).toFixed(2)}">+₹5 Cr</button>
                <button type="button" class="autobid-preset-btn" data-action="auc-preset-autobid" data-val="10.00">Max ₹10 Cr</button>
                <button type="button" class="autobid-preset-btn" data-action="auc-preset-autobid" data-val="15.00">Max ₹15 Cr</button>
              </div>
            `;
          }
        }
      }
    }

    // 5. Update Timer Display
    updateBidTimerDOM();

    // 6. Live Feed
    const feedListEl = stage.querySelector("#auc-feed-list");
    if (feedListEl) {
      feedListEl.innerHTML = renderAuctionFeed();
    }
    const progressEl=stage.querySelector('#auc-set-progress');
    if(progressEl)progressEl.innerHTML=renderSetProgress();
    updatePoolDOM();

    // 7. Chat update
    if (isMp && mpRoom) {
      updateChatDOM(mpRoom.chat);
    }

    // 8. User purse update
    const userPurseEl = stage.querySelector("#auc-user-purse");
    if (userPurseEl) userPurseEl.textContent = formatPurse(user.purse);
  }

  const auctionState=()=>session.multiplayer?.active && session.multiplayer.room ? session.multiplayer.room : session;
  let poolQuery='',poolSet='ALL';
  function renderSetProgress() {
    const room=auctionState(),sets=setProgress(room,auctionSetCards),active=sets.find(s=>s.current);
    if(!active)return '<span>All sets complete</span>';
    const nonEmpty=sets.filter(s=>s.total);
    const ordinal=nonEmpty.findIndex(s=>s.id===active.id)+1;
    const resolved=active.sold+active.unsold;
    return `<b>Set ${ordinal}/${nonEmpty.length} · ${esc(active.name)}</b><span>${resolved}/${active.total} resolved · ${active.sold} sold · ${active.unsold} unsold · ${active.remaining} remaining</span>`;
  }
  function renderAuctionFeed() {
    const room=auctionState(),lot=room.pool?.[room.lotIndex];
    const bids=(room.history||[]).filter(e=>e.type==='bid' && (e.key===lot?.key || e.lotIndex===room.lotIndex)).slice(0,12);
    const sales=(room.soldList||[]).slice(-4).reverse();
    return `<section class="auction-feed-section"><h4>Current player · ${esc(lot?.name||'Auction complete')}</h4>${bids.length?bids.map(e=>`<div class="feed-item bid"><span>${icon('hand-pointing')}</span><span>${esc(e.text)}</span></div>`).join(''):'<p class="muted">Waiting for an opening bid.</p>'}</section>
      <section class="auction-feed-section"><h4>Recent sales</h4>${sales.length?sales.map(p=>`<div class="feed-item sold"><span>${icon('check-circle')}</span><span><b>${esc(p.name)}</b><br>Sold to ${esc(p.team)} · <b>${formatPurse(p.price)}</b></span></div>`).join(''):'<p class="muted">No players sold yet.</p>'}</section>
      ${(room.unsoldList||[]).length?`<section class="auction-feed-section"><h4>Recent unsold players</h4>${room.unsoldList.slice(-3).reverse().map(p=>`<div class="feed-item unsold">${esc(p.name)} · Unsold at ${formatPurse(p.basePrice||.3)}</div>`).join('')}</section>`:''}`;
  }
  function updatePoolDOM() {
    const root=document.getElementById('auc-pool-results');
    if(!root)return;
    const room=auctionState(),sets=setProgress(room,auctionSetCards),query=poolQuery.trim().toLowerCase();
    const nonEmptySets=sets.filter(s=>s.total>0);
    const activeSet=nonEmptySets.find(s=>s.current);
    const activeIdx=activeSet?nonEmptySets.findIndex(s=>s.id===activeSet.id):-1;
    const remainingSets=nonEmptySets.filter((s,idx)=>s.current || (s.remaining>0 && (activeIdx===-1 || idx>activeIdx)));
    const selected=poolSet==='ALL'?remainingSets:nonEmptySets.filter(s=>s.id===poolSet);
    let count=0;
    const statusLabel=(status,sale)=>{
      if(sale)return `Sold · ${esc(sale.team)} (${formatPurse(sale.price)})`;
      if(status==='active')return 'Currently in Auction';
      if(status==='unsold')return 'Unsold';
      if(status==='not-offered')return 'Not Offered';
      return 'Upcoming';
    };
    root.innerHTML=selected.map(set=>{
      const rows=set.players.filter(({player:p})=>!query||[p.name,p.role,set.name,p.set,auctionSetCards[p.key]?.full,auctionSetCards[p.key]?.name,...(p.aliases||[]),...(auctionSetCards[p.key]?.aliases||[])].join(' ').toLowerCase().includes(query));
      count+=rows.length;
      if(!rows.length)return '';
      const resolved=set.sold+set.unsold;
      const pct=set.total?Math.round((resolved/set.total)*100):0;
      const stateBadge=set.current?'<span class="badge star">Ongoing Set</span>':set.remaining===0?'<span class="badge">Completed Set</span>':'<span class="badge ok">Upcoming Set</span>';
      return `<section class="auction-pool-set ${set.current?'is-ongoing':''}">
        <h3><span>${esc(set.name)}</span> ${stateBadge} <small>${resolved}/${set.total} resolved (${pct}%) · ${set.sold} sold · ${set.unsold} unsold · ${set.remaining} remaining</small></h3>
        ${set.current?`<div class="auction-set-bar"><div class="auction-set-bar-fill" style="width:${pct}%"></div></div>`:''}
        ${rows.map(({player:p,status,sale})=>{const watched=(session.watchlist||[]).includes(p.key);const ceil=session.watchlistCeilings?.[p.key];return `<div class="auction-pool-player ${status==='active'?'is-current':''}" data-player-key="${esc(p.key)}"><div><b>${esc(p.name)}</b><small>${esc(p.role)} · ${p.overseas?'Overseas':'India'} · Base ${formatPurse(p.basePrice||.3)}</small></div><div class="auction-pool-result" style="display:flex;align-items:center;gap:6px;">${watched?`<input type="number" step="0.5" min="0.5" placeholder="Max Cr" value="${ceil??''}" data-watch-ceil="${esc(p.key)}" style="width:64px;padding:2px 5px;font-size:11px;background:var(--panel);color:#fff;border:1px solid var(--line);border-radius:4px;" title="Auto-Bid Ceiling (Cr)">`:''}<button class="chip" style="padding:2px 7px;font-size:12px;" data-action="auc-toggle-watch" data-key="${esc(p.key)}" title="Toggle Watchlist">${watched?'★':'☆'}</button><span class="pool-status ${status}">${statusLabel(status,sale)}</span></div></div>`;}).join('')}
      </section>`;
    }).join('') || '<p class="auction-pool-empty">No remaining players match this search and set. Clear the filters to see the remaining pool.</p>';
    const countEl=document.getElementById('auc-pool-count');if(countEl)countEl.textContent=count;
    const progress=document.getElementById('auc-pool-current');if(progress)progress.innerHTML=room.phase==='room'?renderSetProgress():`<b>${room.pool.length} players across ${nonEmptySets.length} sets</b><span>Sets run sequentially from Set 1 onwards. Players are drawn within each set.</span>`;
    const filterWrap=document.querySelector('.auction-set-filters');
    if(filterWrap){
      const remainingCount=remainingSets.reduce((sum,s)=>sum+s.players.length,0);
      filterWrap.innerHTML=[{id:'ALL',name:'Remaining sets'},...remainingSets].map(s=>`<button class="chip" data-action="auc-pool-set" data-set="${s.id}" aria-pressed="${s.id===poolSet}">${s.id==='ALL'?`Remaining sets (${remainingCount})`:`${esc(s.name)} (${s.remaining}/${s.total})`}</button>`).join('');
    }
  }
  document.addEventListener('input',e=>{
    if(e.target.id==='auc-pool-search'){poolQuery=e.target.value;updatePoolDOM();}
    if(e.target.dataset?.watchCeil){
      const k=e.target.dataset.watchCeil;
      const v=parseFloat(e.target.value);
      session.watchlistCeilings=session.watchlistCeilings||{};
      if(Number.isFinite(v)&&v>0&&v<=userFranchise().purse)session.watchlistCeilings[k]=v;
      else delete session.watchlistCeilings[k];
      save();
    }
  });

  function renderRatingBadge(ovr) {
    if(['lobby','room'].includes(session.multiplayer?.active?session.multiplayer.room?.phase:session.phase))return '<span class="rating-badge">Rating hidden</span>';
    if (ovr == null) return `<span class="rating-badge">Unrated</span>`;
    const val = ovr;
    let cls = "badge-tier-blue";
    if (val >= 90) cls = "badge-tier-gold";
    else if (val >= 85) cls = "badge-tier-purple";
    else if (val >= 80) cls = "badge-tier-green";
    return `<span class="rating-badge ${cls}">${val} <small>OVR</small></span>`;
  }

  // Calculate valuation for AI franchises
  function calculateValuation(teamCode, lot) {
    const f = session.franchises[teamCode];
    if (!f || f.purse <= 0) return 0;
    if (f.squad.length >= 25) return 0;
    if (lot.overseas && f.squad.filter(p => p.overseas).length >= 8) return 0;

    const slotsNeeded = Math.max(0, 18 - f.squad.length - 1);
    const minReserve = slotsNeeded * 0.30;
    const maxAvailable = f.purse - Math.max(minReserve,aiCompletionReserve(session,f,lot,data.cards));
    if (maxAvailable <= 0.20) return 0;

    const ovr = data.cards[lot.key]?.overall ?? lot.overall ?? 75;
    let baseVal = 2.0;

    if (ovr >= 92) baseVal = 18.0 + (ovr - 92) * 1.8;
    else if (ovr >= 88) baseVal = 12.0 + (ovr - 88) * 1.3;
    else if (ovr >= 84) baseVal = 8.0 + (ovr - 84) * 0.9;
    else if (ovr >= 80) baseVal = 5.0 + (ovr - 80) * 0.7;
    else if (ovr >= 75) baseVal = 2.8 + (ovr - 75) * 0.45;
    else if (ovr >= 70) baseVal = 1.2 + (ovr - 70) * 0.3;
    else baseVal = 0.3 + (ovr / 70) * 0.6;

    const bowlers = f.squad.filter(p => p.role === "bowler" || p.role === "all-rounder").length;
    const keepers = f.squad.filter(p => p.role === "batter" && p.name && (p.name.includes("Dhoni") || p.name.includes("Samson") || p.name.includes("Pooran") || p.name.includes("Pant") || p.name.includes("Rahul") || p.name.includes("Klaasen") || p.isWK)).length;

    let cat=String(lot.category||'').replace(/^U/,'').replace(/1$/,'');
    if(!['WK','AL','BA','FA','SP'].includes(cat))cat=(lot.isWK||data.cards[lot.key]?.wk)?'WK':lot.role==='all-rounder'?'AL':lot.role==='batter'?'BA':auctionSetCards[lot.key]?.kind==='spin'?'SP':'FA';
    let needMul = 1.0;
    if (cat === "WK" && keepers === 0) needMul *= 1.45;
    if ((cat === "FA" || cat === "SP") && bowlers < 5) needMul *= 1.35;
    if (cat === "AL") needMul *= 1.25;

    // Franchise Personalities
    if (teamCode === "PBKS" && f.purse > 50) needMul *= 1.25;
    if (teamCode === "CSK" && (lot.styles?.includes("Finisher") || cat === "SP")) needMul *= 1.2;
    if (teamCode === "MI" && (cat === "FA" || lot.styles?.includes("Hard Hitter"))) needMul *= 1.2;
    if (teamCode === "SRH" && (lot.styles?.includes("Aggressive") || lot.bat >= 85)) needMul *= 1.2;
    if (teamCode === "RCB" && lot.overall >= 85) needMul *= 1.2;
    if (teamCode === "KKR" && (cat === "AL" || cat === "SP")) needMul *= 1.18;
    if (teamCode === "RR" && (lot.uncapped || cat === "BA")) needMul *= 1.15;
    if (teamCode === "DC" && (cat === "WK" || cat === "FA")) needMul *= 1.15;
    if (teamCode === "GT" && (cat === "FA" || cat === "AL")) needMul *= 1.18;
    if (teamCode === "LSG" && (cat === "AL" || lot.overall >= 82)) needMul *= 1.15;

    const purseScale = Math.min(1.35, Math.max(0.65, f.purse / 50.0));
    const avgPerSlot = slotsNeeded > 0 ? f.purse / (slotsNeeded + 1) : f.purse;
    const budgetCap = slotsNeeded >= 4 && avgPerSlot < 1.8 ? avgPerSlot * 2.2 : maxAvailable;
    let finalVal = baseVal * needMul * purseScale;
    finalVal = Math.min(finalVal, maxAvailable, budgetCap);
    return Math.min(maxAvailable,Math.max(lot.basePrice || 2.0, +finalVal.toFixed(2)));
  }

  function scheduleNextTick() {
    if (session.multiplayer?.room?.serverDriven) return;
    // Single master shot-clock: AI counter-bids are driven by scheduleAiCounterBid()
    if (session.multiplayer?.active) {
      const isHost = session.multiplayer.room?.players.find(p => p.id === session.multiplayer.playerId)?.isHost;
      if (isHost && session.multiplayer.room?.phase === "room" && session.multiplayer.room?.gavelCount < 3 && session.multiplayer.room?.gavelCount !== -1) {
        if (!aiBidTimeout) {
          const duration = session.multiplayer.room.bidTimer || 10;
          aiBidTimeout = setTimeout(() => { mpAct("ai-check"); }, duration === 5 ? 1600 : 3500);
        }
      }
      return;
    }
    if (session.phase === "room" && session.gavelCount < 3 && session.gavelCount !== -1) {
      scheduleAiCounterBid();
    }
  }

  function auctionTick() {
    scheduleNextTick();
  }

  function placeBid(teamCode, amount) {
    const f=session.franchises[teamCode],lot=currentLot();
    const expected=session.leadingTeam?getNextBid(session.currentBid):lot?.basePrice;
    if(!lot||session.phase!=='room'||session.gavelCount!==0||session.leadingTeam===teamCode||!Number.isFinite(amount)||amount<expected||!f||f.squad.length>=25||amount>f.purse-Math.max(0,18-f.squad.length-1)*.3+.001||(lot.overseas&&f.squad.filter(p=>p.overseas).length>=8))return false;
    session.currentBid = amount;
    session.leadingTeam = teamCode;
    session.gavelCount = 0;
    session.history.unshift({
      type: "bid",
      key: lot.key,
      team: teamCode,
      amount,
      text: `${lot.name}: ${session.franchises[teamCode].name} bids ${formatPurse(amount)}!`
    });
    playSound("bid");
    resetBidTimer();
    save();
  }

  function completeSale(lot, winningTeam, price) {
    if(session.soldList.some(p=>p.key===lot.key))return;
    stopTimer();
    session.gavelCount = 3;
    session.leadingTeam = winningTeam;
    const f = session.franchises[winningTeam];
    f.purse = +(f.purse - price).toFixed(2);
    const boughtItem = {
      ...lot,
      key: lot.key,
      name: lot.name,
      price,
      role: lot.role,
      category: lot.category,
      overseas: lot.overseas,
      overall: data.cards[lot.key]?.overall ?? lot.overall,
      team: winningTeam,
      retention: false
    };
    f.squad.push(boughtItem);
    session.soldList.push(boughtItem);
    session.history.unshift({
      type: "sold",
      key: lot.key, team:winningTeam, amount:price,
      text: `🔨 SOLD! ${lot.name} is acquired by ${f.name} for ${formatPurse(price)}!`
    });
    playSound("sold");
    launchConfetti();
    save();
    updatePoolDOM();
    const after=session.afterLotAction;session.afterLotAction=null;
    if(after){afterCurrentLot(after);return;}
    scheduleAutoAdvance();
  }

  function resumeSoloClock() {
    if([3,-1].includes(session.gavelCount))scheduleAutoAdvance();
    else if(session.gavelCount===2 && session.leadingTeam)finalizeSale(currentLot(),session.leadingTeam,session.currentBid);
    else resetBidTimer();
  }

  function skipSoloSet(group) {
    stopTimer();
    const lot=currentLot();
    if(lot && ![3,-1].includes(session.gavelCount)) {
      if(!session.unsoldList.some(p=>p.key===lot.key))session.unsoldList.push(lot);
      session.history.unshift({type:'unsold',key:lot.key,text:`${lot.name} · Unsold (${group===null?"player skipped":"set skipped"})`});
    }
    const rest=session.pool.slice(session.lotIndex+1),skipped=rest.filter(p=>group!==null && p.set===group),pending=rest.filter(p=>group===null || p.set!==group);
    for(const p of skipped) {
      if(!session.unsoldList.some(u=>u.key===p.key))session.unsoldList.push(p);
      session.history.unshift({type:'unsold',key:p.key,text:`${p.name} · Unsold (set skipped)`});
    }
    session.pool=[...session.pool.slice(0,session.lotIndex+1),...skipped,...pending];
    session.lotIndex+=skipped.length;session.gavelCount=-1;
    save();nextLot();
  }
  function finishSoloAuction() {
    stopTimer();
    const lot=currentLot();
    if(lot && !session.leadingTeam && ![3,-1].includes(session.gavelCount) && !session.unsoldList.some(p=>p.key===lot.key))session.unsoldList.push(lot);
    const purchases=completeSquads(session.franchises,[...session.pool.slice(session.lotIndex),...session.unsoldList],data.cards);
    session.soldList.push(...purchases);
    const owned=new Set(session.soldList.map(p=>p.key));session.unsoldList=session.unsoldList.filter(p=>!owned.has(p.key));
    for(const p of purchases)session.history.unshift({type:'sold',key:p.key,text:`Squad completion: ${p.name} to ${p.team} at ${formatPurse(p.price)}`,amount:p.price,team:p.team});
    session.auctionEnded=true;session.phase='squad';session.playingXI=buildPlayingXI(session.userTeam);save();parentRender();updatePoolDOM();
  }
  function afterCurrentLot(action) {
    const lot=currentLot();
    if(lot && session.gavelCount===0 && session.leadingTeam){session.afterLotAction=action;finalizeSale(lot,session.leadingTeam,session.currentBid);return;}
    if(action.type==='skip-player')skipSoloSet(null);
    else if(action.type==='skip')skipSoloSet(action.set);
    else finishSoloAuction();
  }

  function finalizeSale(lot, winningTeam, price) {
    completeSale(lot, winningTeam, price);
  }

  function randomizeNextLot() {
    if (!session.pool || session.lotIndex >= session.pool.length - 1) return;
    const curLot = session.pool[session.lotIndex];
    const curSet = setId(curLot, auctionSetCards[curLot.key], session.mode);
    const remainingInSet = [];
    for (let i = session.lotIndex + 1; i < session.pool.length; i++) {
      const s = setId(session.pool[i], auctionSetCards[session.pool[i].key], session.mode);
      if (s === curSet) remainingInSet.push(i);
    }
    const nextIdx = session.lotIndex + 1;
    if (remainingInSet.length > 0) {
      const pick = remainingInSet[Math.floor(Math.random() * remainingInSet.length)];
      if (pick !== nextIdx) {
        const tmp = session.pool[nextIdx];
        session.pool[nextIdx] = session.pool[pick];
        session.pool[pick] = tmp;
      }
    } else if (nextIdx < session.pool.length) {
      const nextSet = setId(session.pool[nextIdx], auctionSetCards[session.pool[nextIdx].key], session.mode);
      const remainingInNextSet = [];
      for (let i = nextIdx; i < session.pool.length; i++) {
        const s = setId(session.pool[i], auctionSetCards[session.pool[i].key], session.mode);
        if (s === nextSet) remainingInNextSet.push(i);
      }
      if (remainingInNextSet.length > 0) {
        const pick = remainingInNextSet[Math.floor(Math.random() * remainingInNextSet.length)];
        if (pick !== nextIdx) {
          const tmp = session.pool[nextIdx];
          session.pool[nextIdx] = session.pool[pick];
          session.pool[pick] = tmp;
        }
      }
    }
  }

  function randomizeFirstLot() {
    if (!session.pool || session.pool.length <= 1) return;
    const firstSet = setId(session.pool[0], auctionSetCards[session.pool[0].key], session.mode);
    const inFirstSet = [];
    for (let i = 0; i < session.pool.length; i++) {
      const s = setId(session.pool[i], auctionSetCards[session.pool[i].key], session.mode);
      if (s === firstSet) inFirstSet.push(i);
    }
    if (inFirstSet.length > 1) {
      const pick = inFirstSet[Math.floor(Math.random() * inFirstSet.length)];
      if (pick !== 0) {
        const tmp = session.pool[0];
        session.pool[0] = session.pool[pick];
        session.pool[pick] = tmp;
      }
    }
  }

  function nextLot() {
    if (![3,-1].includes(session.gavelCount)) return;
    stopTimer();
    randomizeNextLot();
    session.lotIndex++;
    if (session.lotIndex >= session.pool.length) {
      session.phase = "summary";
      save();
      parentRender();
      updatePoolDOM();
      return;
    }
    const lot = currentLot();
    session.currentBid = lot.basePrice || 2.0;
    session.leadingTeam = null;
    session.gavelCount = 0;
    const presetCeil = session.watchlistCeilings?.[lot.key];
    session.autoBidMax = presetCeil != null ? Math.min(presetCeil, userFranchise()?.purse ?? presetCeil) : null;
    session.userPassed = false;
    session.phase = "room";
    bidTimeRemaining = session.bidTimer || 10;
    save();
    parentRender();
    updatePoolDOM();
    resetBidTimer();
    scheduleNextTick();
  }

  function buildPlayingXI(teamCode) {
    return bestLineup(session.franchises[teamCode]?.squad || [], data.cards);
  }
  const authHeaders = () => ({ Authorization: `Bearer ${session.multiplayer?.sessionToken || ''}` });
  const nextRoomBid = r => r.leadingTeam ? getNextBid(r.currentBid) : r.pool[r.lotIndex]?.basePrice;

  // --- MULTIPLAYER API & SYNCHRONIZATION ENGINE ---
  let bidPending=false,mpSync=null;
  async function mpAct(action, payload = {}) {
    if (!session.multiplayer?.active || bidPending || (session.connectionStatus && session.connectionStatus !== 'Connected')) return false;
    const mp=session.multiplayer, code=mp.code, requestId=crypto.randomUUID?.() ?? Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join('');
    const body={code,playerId:mp.playerId,action,...payload,requestId,expectedVersion:mp.room?.version,
      lotKey:['bid','next-lot','skip-player','skip-set','end-auction'].includes(action)?currentLot()?.key:undefined};
    const current=()=>session.multiplayer===mp && mp.active;
    bidPending=true;parentRender();
    const send=async()=>{
      const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),20000);
      try {
        const res=await fetch('/api/auction/act',{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${mp.sessionToken}`},body:JSON.stringify(body),signal:controller.signal});
        const result=await res.json();
        if(!res.ok)throw new Error((result.error||'The auction action was rejected.')+(res.status>=500&&result.reference?` (Ref ${result.reference})`:''));
        return result;
      } finally {clearTimeout(timer);}
    };
    try {
      const data=await send().catch(error=>{if(error.name==='AbortError'||error instanceof TypeError)return send();throw error;});
      if(!current())return false;
      if (data.ok && data.room) {
        onRoomUpdated(data.room);
        broadcastChannel?.postMessage({ code, room: data.room });
      }
      return true;
    } catch (error) {
      if(current()) {session.connectionStatus='Reconnecting…';showToast(error.name==='AbortError'||error instanceof TypeError?'Connection lost. Checking your saved auction before another action.':error.message);startMpLongPoll(code);}
      return false;
    } finally {bidPending=false;if(current()){if(mp.room && session.connectionStatus==='Connected')onRoomUpdated(mp.room,true);parentRender();}}
  }

  function onRoomUpdated(room, resync=false) {
    if (!room || !session.multiplayer?.active || room.code!==session.multiplayer.code) return;
    if (session.multiplayer.room && (room.version < session.multiplayer.room.version || (!resync && room.version === session.multiplayer.room.version))) return;
    refreshRatings(room);
    const oldPaused=session.multiplayer.room?.paused,oldHost=session.multiplayer.room?.hostId,oldPhase=session.multiplayer.room?.phase;
    const previousRoom=session.multiplayer.room;
    const oldVersion = session.multiplayer.room?.version || 0;
    const oldBid = session.multiplayer.room?.currentBid || 0;
    const oldGavel = session.multiplayer.room?.gavelCount ?? 0;
    const oldLot = session.multiplayer.room?.lotIndex ?? -1;

    if(oldLot!==room.lotIndex){session.autoBidMax=null;session.userPassed=false;}
    session.multiplayer.room = room;
    session.connectionStatus = 'Connected';
    session.clockOffset = Date.now() - room.serverNow * 1000;
    session.franchises = room.franchises;
    session.pool = room.pool;
    session.soldList = room.soldList;
    session.unsoldList = room.unsoldList;
    session.mode = room.mode;
    const team=room.players.find(p=>p.id===session.multiplayer.playerId)?.team || session.userTeam;
    if(team!==session.userTeam)session.playingXI=null;
    session.userTeam=team;
    if(session.playingXI?.some(k=>!session.franchises[team].squad.some(p=>p.key===k)))session.playingXI=null;
    save();

    // Reset bid timer on bid change or lot change
    if (room.lotIndex !== oldLot) {
      const lotKey = room.pool?.[room.lotIndex]?.key;
      const presetCeil = lotKey ? session.watchlistCeilings?.[lotKey] : null;
      session.autoBidMax = presetCeil != null ? Math.min(presetCeil, userFranchise()?.purse ?? presetCeil) : null;
    }
    if (room.serverDriven || room.currentBid > oldBid || room.lotIndex !== oldLot) {
      resetBidTimer();
    }

    // Sound effects on incoming events
    if (room.currentBid > oldBid) {
      playSound("bid");
    }
    if (room.gavelCount >= 3 && oldGavel < 3) {
      playSound("sold");
      launchConfetti();
    } else if (room.gavelCount > 0 && room.gavelCount !== oldGavel) {
      playSound("gavel");
    }

    // Auto-advance UI phase based on multiplayer room phase
    let phaseChanged = oldPaused !== room.paused || oldHost !== room.hostId;
    if (room.phase === "room" && session.phase !== "room" && (oldPhase!==room.phase || ["mp-hub","mp-lobby"].includes(session.phase))) {
      session.phase = "room";
      phaseChanged = true;
    } else if (room.phase === "summary" && session.phase !== "summary" && (oldPhase!==room.phase || ["room","mp-lobby","mp-hub"].includes(session.phase))) {
      session.phase = "summary"; phaseChanged = true;
    } else if (room.phase === "squad" && session.phase !== "squad") {
      session.phase = "squad";
      phaseChanged = true;
    }

    if(room.phase==="lobby" && ["mp-hub","hub"].includes(session.phase)){session.phase="mp-lobby";phaseChanged=true;}

    // MULTIPLAYER AUTO-BID EVALUATION
    if (!room.paused && room.phase === "room" && room.gavelCount === 0) {
      const myTeam = userFranchise().code;
      const nextBid = nextRoomBid(room);
      if (session.autoBidMax != null && session.autoBidMax >= nextBid && room.leadingTeam !== myTeam && !session.userPassed) {
        const myF = userFranchise();
        if (myF.purse >= nextBid) {
          const targetKey=room.pool[room.lotIndex]?.key;
          const source=session.multiplayer;
          setTimeout(() => {
            const current=session.multiplayer?.room;
            if (session.multiplayer===source && session.multiplayer?.active && userFranchise().code===myTeam && current?.code===room.code && currentLot()?.key===targetKey && !current.paused && current.phase==='room' && current.gavelCount===0 && !session.userPassed && current.leadingTeam!==myTeam && session.autoBidMax>=nextRoomBid(current)) {
              mpAct("bid", { amount: nextRoomBid(session.multiplayer.room) });
            }
          }, 350);
        }
      }
    }

    // MULTIPLAYER AUTO-ADVANCE AFTER SALE / UNSOLD (Host triggers next lot after 2.5s)
    const isHost = room.players.find(p => p.id === session.multiplayer.playerId)?.isHost;
    if (!room.serverDriven && isHost && (room.gavelCount >= 3 || room.gavelCount === -1) && !autoAdvanceTimer) {
      scheduleAutoAdvance();
    }

    // In-place DOM update during live bidding rounds, full render only on phase/lot transition
    const stage = document.querySelector(".auction-stage");
    const lotChanged = oldLot !== room.lotIndex;

    if (stage && !phaseChanged && !lotChanged && session.phase === "room") {
      updateAuctionRoomDOM();
    } else if (room.phase==='lobby' && oldPhase==='lobby' && JSON.stringify(previousRoom.players)===JSON.stringify(room.players) && JSON.stringify(previousRoom.franchises)===JSON.stringify(room.franchises) && previousRoom.bidTimer===room.bidTimer) {
      updateChatDOM(room.chat);
    } else if (oldVersion !== room.version || phaseChanged || lotChanged) {
      parentRender();
      updatePoolDOM();
      if (session.phase === "room") {
        resetBidTimer();
      }
    }

    // Host schedules AI or next tick
    if (!room.serverDriven && isHost && room.phase === "room" && room.gavelCount < 3 && room.gavelCount !== -1) {
      scheduleNextTick();
    }
  }

  async function startMpLongPoll(code) {
    pollAbortController?.abort();
    const controller = new AbortController();
    pollAbortController = controller;
    while (!controller.signal.aborted && session.multiplayer?.active && session.multiplayer.code === code) {
      try {
        const res = await fetch(`/api/auction/poll?code=${encodeURIComponent(code)}&version=${session.multiplayer.room?.version || 0}`, {signal:AbortSignal.any([controller.signal,AbortSignal.timeout(25000)]),headers:authHeaders()});
        const body = await res.json();
        if (!res.ok) {
          if(res.status === 401) {stopTimer();session.autoBidMax=null;session.connectionStatus='Session expired or removed by host';showToast('Your room session ended. You may have been removed by the host.');parentRender();break;}
          throw new Error(body.error);
        }
        if (!controller.signal.aborted && body.room) onRoomUpdated(body.room,session.connectionStatus!=='Connected');
      } catch (error) {
        if(controller.signal.aborted)break;
        session.connectionStatus='Reconnecting…';
        parentRender();
        await new Promise(resolve=>setTimeout(resolve,2000));
      }
    }
  }

  // Check URL hash for direct invite link (e.g. #auction-room=ABCD)
  let inviteTimer = null;
  function checkUrlInvite() {
    const hash = window.location.hash || "";
    const m = hash.match(/#auction-room=([A-Za-z0-9]{4,6})/i) || hash.match(/#auction=([A-Za-z0-9]{4,6})/i);
    if (m && m[1]) {
      const code = m[1].toUpperCase();
      if(session.multiplayer?.active && session.multiplayer.code===code)return;
      if(document.getElementById("mp-join-code")?.value===code)return;
      clearTimeout(inviteTimer);
      inviteTimer = setTimeout(() => {
        inviteTimer = null;
        if(document.getElementById("mp-join-code")?.value===code)return;
        if(roomSessions()[code])actions["auc-load-room"]({dataset:{code}});
        else actions["auc-join-prompt"]({ code });
      }, 200);
    }
  }

  // --- ACTIONS ---
  const actions = {
    auction() {
      session.phase = session.multiplayer?.active ? ({lobby:"mp-lobby",room:"room",summary:"summary"}[session.multiplayer.room?.phase] || "mp-hub") : (["room","retired","recovery"].includes(session.phase) ? session.phase : "hub");
      appState().screen = "auction";
      parentRender();
      checkUrlInvite();
      if(!session.multiplayer?.active && session.phase==='room' && !bidCountdownInterval && !autoAdvanceTimer)resumeSoloClock();
    },

    "auc-mode-screen"() {
      stopTimer();
      session.phase = "mode";
      save();
      parentRender();
    },

    "auc-select-mode"(el) {
      if(session.multiplayer?.active) {showToast("Leave the current room before switching formats.");return false;}
      const modeKey = el.dataset.mode;
      if (!AUCTION_MODES[modeKey]) return;
      stopTimer();
      session = initSession(modeKey);
      normalizePool(session);
      session.phase = "hub";
      save();
      parentRender();
    },

    "auc-select-team"(el) {
      const code=el.dataset.code;
      if(!session.franchises[code])return false;
      if(session.multiplayer?.active){mpAct('switch-team',{team:code});return false;}
      session.userTeam=code;session.playingXI=null;applyTeamTheme(code);save();parentRender();
    },

    "auc-join-pick-team"(el) {
      const code = el.dataset.code;
      window._joinSelectedTeam = code;
      const input = document.getElementById("mp-join-team");
      if (input) input.value = code;
      document.querySelectorAll(".mp-team-pick-btn").forEach(btn => {
        const isMatch = btn.dataset.code === code;
        btn.classList.toggle("selected", isMatch);
        let check = btn.querySelector(".mp-pick-check");
        if (isMatch && !check) {
          const span = document.createElement("span");
          span.className = "mp-pick-check";
          span.textContent = "✓";
          btn.appendChild(span);
        } else if (!isMatch && check) {
          check.remove();
        }
      });
      applyTeamTheme(code);
    },

    // INTERACTIVE RETENTION CHOOSER MODAL (BCCI IPL Regulations)
    "auc-release-player"(el) {
      const f = userFranchise();
      if (session.mode !== "retentions_2026" || !["hub", "mp-lobby", "mp-hub"].includes(session.phase)) return false;
      const p = f.squad.find(p => p.key === el.dataset.key);
      if (!p) return false;
      const ovr = session.multiplayer?.active ? null : (p.overall ?? data?.cards?.[p.key]?.overall);
      const nextPurse = +(f.purse + p.price).toFixed(2);
      openSheet(`<div class="row between"><div><span class="eyebrow">Confirm release</span><h2>Release ${esc(p.name)}?</h2></div><button class="btn ghost" data-action="auc-choose-retentions">Back</button></div>
        <p>You have selected to release <b>${esc(p.name)}</b> from <b>${esc(f.name)}</b>. Their full contract will be refunded and they will enter the auction pool.</p>
        <div class="release-list"><div class="release-row"><span><b>${esc(p.name)}</b><small>${esc(p.role)} · ${p.overseas ? "Overseas" : "India"} · ${ovr != null ? `OVR ${ovr}` : "Unrated"}</small></span><strong>${formatPurse(p.price)}</strong></div></div>
        <div class="kpis"><div class="kpi"><b>+${formatPurse(p.price)}</b><span>Contract refund</span></div><div class="kpi"><b>${formatPurse(nextPurse)}</b><span>New purse</span></div></div>
        <div class="row between" style="margin-top:16px"><button class="btn ghost" data-action="auc-choose-retentions">Cancel</button><button class="btn primary" data-action="auc-confirm-release" data-key="${esc(p.key)}">Confirm release</button></div>`, "Confirm release");
      return false;
    },
    "auc-confirm-release"(el) {
      const f = userFranchise();
      if (session.mode !== "retentions_2026" || !["hub", "mp-lobby", "mp-hub"].includes(session.phase)) return false;
      const p = f.squad.find(p => p.key === el.dataset.key);
      if (!p) return false;
      if (session.multiplayer?.active) {
        mpAct("release-player", { key: p.key }).then(() => actions["auc-choose-retentions"]());
      } else {
        f.squad = f.squad.filter(x => x.key !== p.key);
        f.retentions = f.retentions.filter(x => x.key !== p.key);
        f.purse = +(f.purse + p.price).toFixed(2);
        session.playingXI=null;
        if (!session.pool.some(x => x.key === p.key)) session.pool.push({ ...p, basePrice: p.basePrice || .3 });
        normalizePool(session);
        save(); parentRender(); actions["auc-choose-retentions"]();
      }
      return false;
    },
    "auc-choose-retentions"() {
      if (session.career?.preseason || !AUCTION_MODES[session.mode]?.allowCustomRetentions) return false;
      const f = userFranchise();
      if (session.mode === "retentions_2026") {
        openSheet(`<div class="row between"><div><span class="eyebrow">2026 auction preparation</span><h2>${esc(f.name)}</h2></div><button class="btn ghost" data-action="close-sheet">Close</button></div>
          <p>Keep your contracted squad or release players to refund their full contract price. Released players enter the auction pool.</p>
          <div class="kpis"><div class="kpi"><b>${formatPurse(f.purse)}</b><span>Available purse</span></div><div class="kpi"><b>${f.squad.length}</b><span>Players retained</span></div></div>
          <p class="muted" style="font-size:12px">Ratings are calculated from your Cricsheet archive. Players with no recorded deliveries are shown as unrated.</p><div class="release-list">${f.squad.map(p => { const ovr = session.multiplayer?.active ? null : (p.overall ?? data?.cards?.[p.key]?.overall); return `<div class="release-row"><span><b>${esc(p.name)}</b><small>${esc(p.role)} · ${p.overseas ? "Overseas" : "India"} · ${ovr != null ? `OVR ${ovr}` : "Unrated"}</small></span><strong>${formatPurse(p.price)}</strong><button class="btn ghost small" data-action="auc-release-player" data-key="${esc(p.key)}">Release</button></div>`; }).join("") || "<p>No players retained. All released contracts are in your purse.</p>"}</div>`, "Manage retained squad");
        return false;
      }
      const roster = f.eligibleRoster || [];
      const currentKeys = new Set(f.retentions.map(r => r.key));

      window._activeRetKeys = new Set(currentKeys);

      window._toggleRetentionPlayer = function(key) {
        const player = roster.find(p => p.key === key);
        if (!player) return;

        if (window._activeRetKeys.has(key)) {
          window._activeRetKeys.delete(key);
        } else {
          if (window._activeRetKeys.size >= 6) {
            alert("Maximum 6 retentions allowed under BCCI regulations!");
            return;
          }
          let uncappedCount = 0;
          let cappedCount = 0;
          roster.forEach(p => {
            if (window._activeRetKeys.has(p.key)) {
              if (p.uncapped) uncappedCount++;
              else cappedCount++;
            }
          });
          if (player.uncapped && uncappedCount >= 2) {
            alert("Maximum 2 uncapped player retentions allowed under BCCI rules (at ₹4 Cr each)!");
            return;
          }
          if (!player.uncapped && cappedCount >= 5) {
            alert("Maximum 5 capped player retentions allowed under BCCI rules!");
            return;
          }
          window._activeRetKeys.add(key);
        }
        window._renderRetentionUI();
      };

      window._clearAllRetentions = function() {
        window._activeRetKeys.clear();
        window._renderRetentionUI();
      };

      window._selectTopRetentions = function() {
        window._activeRetKeys.clear();
        const capped = roster.filter(p => !p.uncapped).sort((a, b) => (b.overall || 75) - (a.overall || 75));
        const uncapped = roster.filter(p => p.uncapped).sort((a, b) => (b.overall || 75) - (a.overall || 75));
        capped.slice(0, 4).forEach(p => window._activeRetKeys.add(p.key));
        uncapped.slice(0, 1).forEach(p => window._activeRetKeys.add(p.key));
        window._renderRetentionUI();
      };

      window._renderRetentionUI = function() {
        const count = window._activeRetKeys.size;
        let spent = 0;

        const selectedCapped = [];
        const selectedUncapped = [];
        roster.forEach(p => {
          if (window._activeRetKeys.has(p.key)) {
            if (p.uncapped) selectedUncapped.push(p);
            else selectedCapped.push(p);
          }
        });

        selectedCapped.sort((a, b) => (b.overall || 75) - (a.overall || 75));
        selectedCapped.forEach((p, idx) => {
          const cost = MEGA_RETENTION_COSTS[idx] || 11.0;
          spent += cost;
        });
        selectedUncapped.forEach(() => {
          spent += MEGA_UNCAPPED_COST; // 4.0 Cr
        });

        const remainingPurse = +((session.multiplayer?.room?.purseCap||120) - spent).toFixed(2);

        // Update header banner elements
        const countEl = document.getElementById("auc-ret-count-val");
        const spentEl = document.getElementById("auc-ret-spent-val");
        const purseEl = document.getElementById("auc-ret-purse-val");

        if (countEl) countEl.innerHTML = `${count} / 6 <small style="font-size:11px;color:var(--dim)">(${selectedCapped.length} Capped + ${selectedUncapped.length} Uncapped)</small>`;
        if (spentEl) spentEl.textContent = formatPurse(spent);
        if (purseEl) purseEl.textContent = formatPurse(remainingPurse);

        // Update card classes
        document.querySelectorAll(".ret-candidate-card").forEach(c => {
          const k = c.dataset.key;
          if (window._activeRetKeys.has(k)) {
            c.classList.add("selected");
            const chk = c.querySelector(".ret-check-circle");
            if (chk) chk.innerHTML = "✓";
          } else {
            c.classList.remove("selected");
            const chk = c.querySelector(".ret-check-circle");
            if (chk) chk.innerHTML = "";
          }
        });
      };

      openSheet(`
        <div class="row between" style="align-items:flex-start;">
          <div>
            <h2>${esc(f.name)} Retentions</h2>
            <p class="muted">BCCI Rules: Max 6 total (Max 5 Capped + Max 2 Uncapped @ ₹4 Cr). Unselected players enter the auction pool.</p>
          </div>
          <button class="btn icon ghost" data-action="close-sheet">${icon("x")}</button>
        </div>

        <!-- Live BCCI Deduction Calculation Banner -->
        <div class="ret-calculation-bar">
          <div class="ret-calc-item">
            <span class="muted">Retained</span>
            <b id="auc-ret-count-val" style="color:var(--gold)">${f.retentions.length} / 6</b>
          </div>
          <div class="ret-calc-item">
            <span class="muted">Total Cost</span>
            <b id="auc-ret-spent-val">${formatPurse((session.multiplayer?.room?.purseCap||120) - f.purse)}</b>
          </div>
          <div class="ret-calc-item">
            <span class="muted">Purse Left</span>
            <b id="auc-ret-purse-val" style="color:var(--win)">${formatPurse(f.purse)}</b>
          </div>
        </div>

        <!-- Quick Preset Controls -->
        <div class="row between" style="margin-top:10px;align-items:center;">
          <span class="muted" style="font-size:12px;">Click players to toggle retentions or use presets:</span>
          <div class="row" style="gap:8px;">
            <button type="button" class="btn ghost small" onclick="window._clearAllRetentions()" style="font-size:11px;padding:4px 8px;">
              🗑️ Clear All (0 Retained, ₹${session.multiplayer?.room?.purseCap||120} Cr)
            </button>
            <button type="button" class="btn ghost small" onclick="window._selectTopRetentions()" style="font-size:11px;padding:4px 8px;color:var(--gold);">
              ⭐ Retain Core Stars
            </button>
          </div>
        </div>

        <!-- Candidate Player Grid -->
        <div class="ret-candidate-grid" style="margin-top:14px;max-height:55vh;overflow-y:auto;display:grid;grid-template-columns:repeat(auto-fill, minmax(260px, 1fr));gap:10px;padding-right:4px;">
          ${roster.map(p => {
            const isRetained = currentKeys.has(p.key);
            return `
              <div class="ret-candidate-card ${isRetained ? "selected" : ""}" data-key="${p.key}"
                onclick="window._toggleRetentionPlayer('${p.key}')">
                <div class="ret-check-circle">${isRetained ? "✓" : ""}</div>
                <div class="stack" style="gap:2px;flex:1;">
                  <div class="row" style="gap:6px;align-items:center;">
                    <b>${esc(p.name)}</b>
                    ${p.uncapped ? `<span class="badge" style="background:rgba(255,165,0,0.2);color:#ffa500;font-size:10px;padding:1px 6px;border-radius:4px;">Uncapped · ₹4 Cr</span>` : `<span class="badge" style="background:rgba(80,140,255,0.2);color:#82b1ff;font-size:10px;padding:1px 6px;border-radius:4px;">Capped</span>`}
                  </div>
                  <span class="muted" style="font-size:12px;">${p.role} · ${p.overseas ? "✈️ Overseas" : "🇮🇳 India"}</span>
                </div>
                ${renderRatingBadge(p.overall)}
              </div>
            `;
          }).join("")}
        </div>

        <div class="row" style="margin-top:18px;justify-content:space-between;align-items:center;">
          <span class="muted" style="font-size:12px;">Capped slabs: ₹18Cr, ₹14Cr, ₹11Cr, ₹18Cr, ₹14Cr · Uncapped: ₹4Cr flat (max 2)</span>
          <button class="btn primary" data-action="auc-save-retentions">Confirm & Lock Retentions</button>
        </div>
      `, `${f.name} Retentions`);

      return false;
    },

    "auc-save-retentions"() {
      if (session.career?.preseason || !AUCTION_MODES[session.mode]?.allowCustomRetentions) return false;
      const f = userFranchise();
      const roster = f.eligibleRoster || [];
      const chosenKeys = window._activeRetKeys || new Set();

      const selectedCapped = [];
      const selectedUncapped = [];
      roster.forEach(p => {
        if (chosenKeys.has(p.key)) {
          if (p.uncapped) selectedUncapped.push(p);
          else selectedCapped.push(p);
        }
      });
      selectedCapped.sort((a, b) => (b.overall || 75) - (a.overall || 75));

      const newRetentions = [];
      let spent = 0;

      selectedCapped.forEach((p, idx) => {
        const cost = MEGA_RETENTION_COSTS[idx] || 11.0;
        spent += cost;
        newRetentions.push({
          name: p.name,
          key: p.key,
          price: cost,
          overseas: p.overseas,
          role: p.role,
          uncapped: false,
          overall: p.overall
        });
      });

      selectedUncapped.slice(0, 2).forEach(p => {
        spent += MEGA_UNCAPPED_COST; // 4.0 Cr
        newRetentions.push({
          name: p.name,
          key: p.key,
          price: MEGA_UNCAPPED_COST,
          overseas: p.overseas,
          role: p.role,
          uncapped: true,
          overall: p.overall
        });
      });

      const remainingPurse = +((session.multiplayer?.room?.purseCap||120) - spent).toFixed(2);

      if(session.multiplayer?.active){mpAct('set-retentions',{team:f.code,retentions:newRetentions});closeSheet();return false;}
      f.retentions = newRetentions;
      f.purse = remainingPurse;
      f.squad = newRetentions.map(r => ({ ...r, retention: true }));

      // Update pool: all non-retained modern players enter the auction pool
      const allRetainedKeys = new Set();
      for (const code in session.franchises) {
        session.franchises[code].retentions.forEach(r => allRetainedKeys.add(r.key));
      }
      session.pool = [...new Map([...Object.values(SEASON_2026.finalSquads).flat(), ...SEASON_2026.pool].map(p => [p.key,p])).values()].filter(p => !allRetainedKeys.has(p.key));
      normalizePool(session);

      // Sync to multiplayer server if in multiplayer
      if (session.multiplayer?.active) {
        mpAct("set-retentions", {
          team: f.code,
          retentions: newRetentions,
          purse: remainingPurse
        });
      }

      closeSheet();
      save();
      parentRender();
    },

    // --- MULTIPLAYER ROOM ACTIONS ---
    "auc-multiplayer-hub"() {
      session.phase = "mp-hub";
      save();
      parentRender();
    },

    "auc-saved-rooms"(){
      openSheet(`<h2>Saved private rooms</h2><p>Resume on this browser using your saved private room session. Room codes alone cannot recover a manager's seat.</p>${Object.values(roomSessions()).map(r=>`<p><button class="btn" data-action="auc-load-room" data-code="${esc(r.code)}">${esc(r.code)} · ${esc(r.team)}</button></p>`).join('')||'<p>No saved rooms on this browser.</p>'}<button class="btn ghost" data-action="close-sheet">Close</button>`, 'Saved rooms');return false;
    },
    "auc-load-room"(el){
      const saved=roomSessions()[el.dataset.code];if(!saved)return false;
      pollAbortController?.abort();session.watchlist=saved.watchlist||[];session.watchlistCeilings=saved.watchlistCeilings||{};session.autoBidMax=null;session.multiplayer={...saved,active:true,room:null};session.phase='mp-hub';closeSheet();actions['auc-resume-room']();return false;
    },
    "auc-pause-room"(){mpAct(session.multiplayer?.room?.paused?"resume-clock":"pause");return false;},
    async "auc-resume-room"() {
      if(!session.multiplayer?.sessionToken) {showToast('This saved room predates private sessions. Please create or join a new room.');return false;}
      const mp=session.multiplayer;
      if(mpSync===mp)return false;
      mpSync=mp;session.connectionStatus='Syncing room…';parentRender();
      try {
        const res=await fetch(`/api/auction/room?code=${encodeURIComponent(mp.code)}`,{headers:authHeaders(),signal:AbortSignal.timeout(20000)});
        if(session.multiplayer!==mp || !mp.active)return false;
        const body=await res.json();if(!res.ok){if(res.status===410){session.phase='retired';session.multiplayer.active=false;parentRender();}throw Error(body.error);}
        onRoomUpdated(body.room,true);startMpLongPoll(session.multiplayer.code);
      }catch(e){if(session.multiplayer===mp && mp.active){session.connectionStatus='Reconnecting…';showToast('Checking your saved room. Please wait for the connection to return.');startMpLongPoll(mp.code);}}
      finally {if(mpSync===mp)mpSync=null;if(session.multiplayer===mp)parentRender();}
      return false;
    },
    "auc-create-room"() {
      const playerName = (document.getElementById("mp-host-name")?.value || "").trim();
      const errEl = document.getElementById("mp-host-error");
      const showErr = msg => { if (errEl) { errEl.textContent = msg; errEl.hidden = false; } else showToast(msg); };
      if (!playerName || playerName.length > 40) {
        showErr("Please enter your display name (1–40 characters) before creating a room.");
        document.getElementById("mp-host-name")?.focus();
        return;
      }
      if (errEl) errEl.hidden = true;
      const mode = document.getElementById("mp-host-mode")?.value || session.mode;
      const team = document.getElementById("mp-host-team")?.value || session.userTeam;
      const maxOverseas = +(document.getElementById("mp-host-overseas")?.value || 8);
      const purseCap = +(document.getElementById("mp-host-purse")?.value || 120);
      const aiEnabled = document.getElementById("mp-host-ai")?.checked ?? true;
      saveDisplayName(playerName);

      fetch("/api/auction/create", {
        signal: AbortSignal.timeout(20000),
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          playerName,
          team,
          mode,
          franchises: session.franchises,
          pool: session.pool,
          bidTimer: session.bidTimer || 10,
          maxOverseas,
          purseCap,
          aiEnabled
        })
      })
      .then(r => r.json())
      .then(data => {
        if(data.error){showErr(data.error);return;}
        if (data.code && data.room) {
          session.watchlist=[];session.watchlistCeilings={};session.autoBidMax=null;
          session.multiplayer = {
            active: true,
            code: data.code,
            playerId: data.playerId,
            sessionToken: data.sessionToken,
            room: data.room,
            chatOpen: false
          };
          session.userTeam = team;
          session.franchises = data.room.franchises;
          session.pool = data.room.pool;
          session.mode = data.room.mode;
          session.phase = "mp-lobby";
          save();
          parentRender();
          startMpLongPoll(data.code);
        }
      })
      .catch(() => alert("Failed to connect to multiplayer server."));
    },

    "auc-join-prompt"(opts = {}) {
      const code = opts.code || "";
      const remembered = savedDisplayName();
      openSheet(`
        <div class="row between">
          <h2>Join Multiplayer Auction</h2>
          <button class="btn icon ghost" data-action="close-sheet">${icon("x")}</button>
        </div>
        <div class="stack" style="gap:14px;margin-top:16px;">
          <div class="stack" style="gap:6px;">
            <label for="mp-join-name" style="font-size:13px;font-weight:700;color:var(--gold);">Your Display Name (Required):</label>
            <input type="text" id="mp-join-name" value="${esc(remembered)}" maxlength="40" placeholder="Enter your name (e.g. Rahul)"
              style="padding:10px 14px;background:var(--panel);border:1px solid var(--line);color:#fff;border-radius:10px;font-size:15px;" />
          </div>
          <div class="stack" style="gap:6px;">
            <label for="mp-join-code" style="font-size:13px;color:var(--dim);">Room Code (6 characters):</label>
            <input type="text" id="mp-join-code" value="${esc(code)}" placeholder="e.g. ZSSF42" maxlength="6"
              style="text-transform:uppercase;font-family:var(--display);font-size:24px;font-weight:800;letter-spacing:2px;padding:10px 14px;background:var(--panel);border:1px solid var(--line);color:var(--gold);border-radius:10px;" />
          </div>
          <div class="stack" style="gap:6px;">
            <label style="font-size:13px;color:var(--dim);">Choose Preferred Franchise:</label>
            <div class="mp-team-picker-grid">
              ${Object.values(session.franchises).map(f => {
                const isSel = f.code === (window._joinSelectedTeam || session.userTeam || "CSK");
                return `
                  <button type="button" class="mp-team-pick-btn ${isSel ? "selected" : ""}"
                    data-action="auc-join-pick-team" data-code="${f.code}"
                    style="--team-c:${f.a};">
                    <img class="team-logo" src="icons/teams/${f.code}.svg" alt="${esc(f.name)} logo" width="52" height="52">
                    <span class="mp-pick-name">${f.name}</span>
                    ${isSel ? `<span class="mp-pick-check">✓</span>` : ""}
                  </button>
                `;
              }).join("")}
            </div>
            <input type="hidden" id="mp-join-team" value="${window._joinSelectedTeam || session.userTeam || "CSK"}" />
          </div>
          <p id="mp-join-error" style="color:var(--hot2);font-size:12px;margin:0;" hidden></p>
          <div class="row" style="gap:8px;margin-top:10px;flex-wrap:wrap;">
            <button class="btn primary big" style="flex:1;" data-action="auc-join-submit">
              ${icon("sign-in")} Join Auction Room
            </button>
            <button class="btn ghost" data-action="auc-join-spectate">
              👁️ Watch as Spectator
            </button>
          </div>
        </div>
      `, "Join Room");
    },

    "auc-join-spectate"() {
      return actions["auc-join-submit"]({ spectate: true });
    },

    "auc-join-submit"(opts = {}) {
      const code = document.getElementById("mp-join-code")?.value.trim().toUpperCase();
      const playerName = (document.getElementById("mp-join-name")?.value || "").trim();
      const team = document.getElementById("mp-join-team")?.value || "MI";
      const errEl = document.getElementById("mp-join-error");
      const showErr = msg => { if (errEl) { errEl.textContent = msg; errEl.hidden = false; } else showToast(msg); };

      if (!playerName || playerName.length > 40) {
        showErr("Please enter your display name (1–40 characters) before joining.");
        document.getElementById("mp-join-name")?.focus();
        return;
      }
      if (!code) {
        showErr("Please enter a valid 6-character room code.");
        document.getElementById("mp-join-code")?.focus();
        return;
      }
      if (errEl) errEl.hidden = true;
      saveDisplayName(playerName);

      fetch("/api/auction/join", {
        signal: AbortSignal.timeout(20000),
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code, playerName, team, spectate: !!opts?.spectate })
      })
      .then(r => r.json())
      .then(data => {
        if (data.error) {
          showErr(data.error);
          return;
        }
        if (data.room && data.playerId) {
          session.watchlist=[];session.watchlistCeilings={};session.autoBidMax=null;
          session.multiplayer = {
            active: true,
            code,
            playerId: data.playerId,
            sessionToken: data.sessionToken,
            room: data.room,
            chatOpen: false
          };
          const myTeam = data.room.players.find(p => p.id === data.playerId)?.team || team;
          session.userTeam = myTeam;
          session.franchises = data.room.franchises;
          session.pool = data.room.pool;
          session.mode = data.room.mode;
          session.phase = "mp-lobby";
          closeSheet();
          save();
          parentRender();
          startMpLongPoll(code);
        }
      })
      .catch(() => alert("Failed to connect to room. Check code and try again."));
    },

    "auc-copy-link"() {
      const code = session.multiplayer?.code;
      if (!code) return;
      const url = `${window.location.origin}/app/#auction-room=${code}`;
      const shareData = {
        title: "Join my IPL Mega Auction on Powerplay!",
        text: `Join Room ${code} for our live 2026 IPL Mega Auction!`,
        url: url
      };
      if (typeof navigator !== "undefined" && navigator.share && /mobile|android|iphone|ipad/i.test(navigator.userAgent || "")) {
        navigator.share(shareData).catch(() => {});
      } else if (typeof navigator !== "undefined" && navigator.clipboard?.writeText) {
        navigator.clipboard.writeText(url).then(() => {
          showToast(`📋 Invite link for Room ${code} copied!`);
        }).catch(() => {
          prompt("Copy this shareable link to send to friends:", url);
        });
      } else {
        prompt("Copy this shareable link to send to friends:", url);
      }
    },

    "auc-send-chat"() {
      const inp = document.getElementById("mp-chat-input");
      const text = inp?.value.trim();
      if (!text) return;
      mpAct("chat", { text });
      if (inp) inp.value = "";
      return false;
    },

    "auc-mp-rename"() {
      const inp = document.getElementById("mp-lobby-rename-input");
      const name = (inp?.value || "").trim();
      if (!name || name.length > 40) { showToast("Enter a display name (1–40 characters)."); return false; }
      saveDisplayName(name);
      mpAct("rename", { name });
      return false;
    },

    "auc-mp-kick"(el) {
      const targetId = el.dataset.pid;
      if (!targetId) return false;
      if(!confirm('Remove this manager? Their contracts and any leading bid remain valid. Their franchise will stop bidding and cannot be reassigned during this auction.'))return false;
      mpAct("kick", { targetId });
      return false;
    },

    "auc-mp-toggle-ready"() {
      const curReady = session.multiplayer.room?.players.find(p => p.id === session.multiplayer.playerId)?.ready;
      mpAct("ready", { ready: !curReady });
    },

    "auc-mp-start-auction"() {
      const mp = session.multiplayer;
      const players = mp?.room?.players || [];
      const notReady = players.filter(p => !p.ready);
      if (notReady.length === 0) {
        mpAct("start");
        return false;
      }
      const listHtml = notReady.map(p => `<li><b>${esc(p.name)}</b> · ${esc(mp.room.franchises[p.team]?.name || p.team)}</li>`).join("");
      openSheet(`<div class="row between"><div><span class="eyebrow">Host control</span><h2>Start Auction Anyway?</h2></div><button class="btn ghost" data-action="close-sheet">Continue Waiting</button></div>
        <p>Some managers are not ready yet. Starting the auction now will end the waiting period and lock all team configurations. Managers who have not completed their preparations may be affected.</p>
        <ul style="margin:10px 0 14px;padding-left:20px;font-size:13px;color:var(--dim);">${listHtml}</ul>
        <div class="row between" style="margin-top:16px"><button class="btn ghost" data-action="close-sheet">Continue Waiting</button><button class="btn primary" data-action="auc-mp-start-confirm">Start Auction Anyway</button></div>`, "Start Auction Anyway?");
      return false;
    },
    "auc-mp-start-confirm"() {
      closeSheet();
      mpAct("start", { force: true });
      return false;
    },

    "auc-leave-room"() {
      openSheet(`<div class="row between"><div><span class="eyebrow">Multiplayer room</span><h2>Leave this room?</h2></div><button class="btn ghost" data-action="close-sheet">Stay</button></div>
        <p>You will return to the auction hub. You can rejoin later from Saved Rooms if you keep your local session.</p>
        <div class="row between" style="margin-top:16px"><button class="btn ghost" data-action="close-sheet">Stay in room</button><button class="btn primary" data-action="auc-leave-room-confirm">Leave room</button></div>`, "Leave room");
      return false;
    },
    "auc-leave-room-confirm"() {
      closeSheet();
      if (pollAbortController) pollAbortController.abort();
      rememberRoom();
      session.multiplayer = { active: false, code: "", playerId: "", room: null, chatOpen: false };
      session.phase = "hub";
      save();
      parentRender();
      return false;
    },

    // --- LIVE ROOM BIDDING & TIMER CONTROLS ---
    "auc-start-room"() {
      if(session.multiplayer?.active){actions["auc-resume-room"]();return false;}
      const issue=auctionConfigurationIssue(session.franchises,session.pool,data.cards);
      if(issue){alert(issue);return false;}
      if (session.lotIndex === 0 && session.leadingTeam == null && session.gavelCount===0) {
        normalizePool(session);
        randomizeFirstLot();
      }
      session.phase = "room";
      if(session.career)session.career.preseason=false;
      const lot = currentLot();
      if (lot && session.leadingTeam == null && session.gavelCount===0) {
        session.currentBid = lot.basePrice || 2.0;
        session.gavelCount = 0;
      }
      bidTimeRemaining = session.bidTimer || 10;
      save();
      parentRender();
      resumeSoloClock();
    },

    "auc-set-bid-timer"(el) {
      const val = +el.dataset.timer || (session.bidTimer === 10 ? 5 : 10);
      session.bidTimer = val;
      if (session.multiplayer?.active) {
        mpAct("set-bid-timer", { timer: val });
      }
      save();
      if(!session.multiplayer?.active && session.phase==='room')resumeSoloClock();
      parentRender();
    },

    "auc-toggle-bid-timer"() {
      const nextVal = (session.bidTimer || 10) === 10 ? 5 : 10;
      session.bidTimer = nextVal;
      if (session.multiplayer?.active) {
        mpAct("set-bid-timer", { timer: nextVal });
      }
      resetBidTimer();
      updateAuctionRoomDOM();
    },

    "auc-select-create-timer"(el) {
      const val = +el.dataset.timer || 10;
      session.bidTimer = val;
      parentRender();
    },

    "auc-bid"() {
      const lot = currentLot();
      if (!lot) return;
      const curBid = (session.multiplayer?.active && session.multiplayer.room) ? session.multiplayer.room.currentBid : session.currentBid;
      const nextBid = session.multiplayer?.active ? nextRoomBid(session.multiplayer.room) : (session.leadingTeam ? getNextBid(curBid) : currentLot()?.basePrice);
      const user = userFranchise();
      if (user.purse < nextBid) return;

      if (session.multiplayer?.active) {
        mpAct("bid", { amount: nextBid });
        return;
      }

      placeBid(session.userTeam, nextBid);
      session.userPassed = false;
      updateAuctionRoomDOM();
      scheduleNextTick();
    },

    "auc-quick-bid"(el) {
      const inc = +el.dataset.inc;
      const lot = currentLot();
      if (!lot) return;
      const curBid = (session.multiplayer?.active && session.multiplayer.room) ? session.multiplayer.room.currentBid : session.currentBid;
      const newBid = getQuickBid(curBid,lot.basePrice,!!(session.multiplayer?.active?session.multiplayer.room?.leadingTeam:session.leadingTeam),inc);
      const user = userFranchise();
      if (user.purse < newBid) return;

      if (session.multiplayer?.active) {
        mpAct("bid", { amount: newBid });
        return;
      }

      placeBid(session.userTeam, newBid);
      session.userPassed = false;
      updateAuctionRoomDOM();
      scheduleNextTick();
    },

    "auc-pass"() {
      session.userPassed = true;
      session.autoBidMax = null;
      save();
      updateAuctionRoomDOM();
      scheduleNextTick();
    },

    "auc-set-autobid-btn"() {
      const inp = document.getElementById("auc-autobid-input");
      const val = parseFloat(inp?.value);
      const user = userFranchise();
      const curBid = (session.multiplayer?.active && session.multiplayer.room) ? session.multiplayer.room.currentBid : session.currentBid;
      const nextBid = session.multiplayer?.active ? nextRoomBid(session.multiplayer.room) : (session.leadingTeam ? getNextBid(curBid) : currentLot()?.basePrice);
      if (Number.isFinite(val) && val >= nextBid) {
        session.autoBidMax = Math.min(val, user.purse);
        session.userPassed = false;
        const leading = (session.multiplayer?.active && session.multiplayer.room) ? session.multiplayer.room.leadingTeam : session.leadingTeam;
        if (leading !== user.code && session.autoBidMax >= nextBid && (!session.multiplayer?.active || (!session.multiplayer.room.paused && session.multiplayer.room.gavelCount===0))) {
          if (session.multiplayer?.active) {
            mpAct("bid", { amount: nextBid });
          } else {
            placeBid(session.userTeam, nextBid);
            scheduleNextTick();
          }
        }
        save();updateAuctionRoomDOM();
      }
    },

    "auc-preset-autobid"(el) {
      const val = parseFloat(el.dataset.val);
      const user = userFranchise();
      const curBid = (session.multiplayer?.active && session.multiplayer.room) ? session.multiplayer.room.currentBid : session.currentBid;
      const nextBid = session.multiplayer?.active ? nextRoomBid(session.multiplayer.room) : (session.leadingTeam ? getNextBid(curBid) : currentLot()?.basePrice);
      if (Number.isFinite(val) && val >= nextBid) {
        session.autoBidMax = Math.min(val, user.purse);
        session.userPassed = false;
        const leading = (session.multiplayer?.active && session.multiplayer.room) ? session.multiplayer.room.leadingTeam : session.leadingTeam;
        if (leading !== user.code && session.autoBidMax >= nextBid && (!session.multiplayer?.active || (!session.multiplayer.room.paused && session.multiplayer.room.gavelCount===0))) {
          if (session.multiplayer?.active) {
            mpAct("bid", { amount: nextBid });
          } else {
            placeBid(session.userTeam, nextBid);
            scheduleNextTick();
          }
        }
        save();updateAuctionRoomDOM();
      }
    },

    "auc-cancel-autobid"() {
      session.autoBidMax = null;
      save();
      updateAuctionRoomDOM();
    },

    "auc-auto-bid"(el) {
      const val = parseFloat(el.value);
      session.autoBidMax = Number.isFinite(val)&&val>0&&val<=userFranchise().purse ? val : null;
      save();
      if (session.autoBidMax != null) {
        session.userPassed = false;
        scheduleNextTick();
      }
    },

    "auc-sim-lot"() {
      session.speed = "instant";
      scheduleNextTick();
    },

    "auc-next-lot"() {
      if (session.multiplayer?.active) {
        mpAct("next-lot");
        return;
      }
      nextLot();
    },

    "auc-skip-player"() {
      if(!currentLot() || auctionState().phase!=='room')return false;
      if(session.multiplayer?.active)mpAct('skip-player');
      else afterCurrentLot({type:'skip-player'});
      return false;
    },

    "auc-skip-set"() {
      const lot = currentLot();
      const setName = lot?.set || "current set";
      openSheet(`<div class="row between"><div><span class="eyebrow">Host control</span><h2>Skip ${esc(setName)}?</h2></div><button class="btn ghost" data-action="close-sheet">Cancel</button></div>
        <p>The current winning bid will be honoured. Remaining players in <b>${esc(setName)}</b> will be marked unsold and the auction will advance to the next set.</p>
        <div class="row between" style="margin-top:16px"><button class="btn ghost" data-action="close-sheet">Cancel</button><button class="btn primary" data-action="auc-skip-set-confirm">Skip set</button></div>`, "Skip set");
      return false;
    },
    "auc-skip-set-confirm"() {
      closeSheet();
      if(session.multiplayer?.active){mpAct('skip-set');return false;}
      if(currentLot())afterCurrentLot({type:'skip',set:currentLot().set});
      return false;
    },

    "auc-accelerated-round"() {
      if (session.multiplayer?.active) {
        mpAct("accelerated-round");
        return false;
      }
      if (!session.unsoldList?.length) return false;
      const acc = session.unsoldList.map(p => ({ ...p, set: "ACC", category: "ACC" }));
      session.unsoldList = [];
      session.pool.push(...acc);
      session.lotIndex = session.pool.length - acc.length - 1;
      session.gavelCount = -1;
      nextLot();
      return false;
    },

    "auc-end-auction"() {
      openSheet(`<div class="row between"><div><span class="eyebrow">Host control</span><h2>End the auction now?</h2></div><button class="btn ghost" data-action="close-sheet">Cancel</button></div>
        <p>Any current winning bid will be resolved before rosters are finalized. Incomplete playing squads will buy available players at base price where their purse allows a legal XII.</p>
        <div class="row between" style="margin-top:16px"><button class="btn ghost" data-action="close-sheet">Continue auction</button><button class="btn primary" data-action="auc-end-auction-confirm">End auction</button></div>`, "End auction");
      return false;
    },
    "auc-end-auction-confirm"() {
      closeSheet();
      if(session.multiplayer?.active){mpAct('end-auction');return false;}
      afterCurrentLot({type:'end'});return false;
    },

    "auc-hub"() {
      stopTimer();
      session.phase = "hub";
      save();
      parentRender();
    },

    "auc-squad-view"() {
      stopTimer();
      session.phase = "squad";
      const xi = buildPlayingXI(session.userTeam);
      session.playingXI = session.playingXI && !lineupIssues(session.playingXI,userFranchise().squad,data.cards).length ? session.playingXI : xi;
      save();
      parentRender();
    },

    "auc-start-new"() {
      stopTimer();
      session = initSession(session.mode);
      normalizePool(session);
      session.phase = "hub";
      save();
      parentRender();
    },

    "auc-discard-saved"() {
      openSheet(`<div class="row between"><div><span class="eyebrow">Confirm discard</span><h2>Discard saved auction?</h2></div><button class="btn ghost" data-action="close-sheet">Cancel</button></div>
        <p>This permanently deletes your saved solo auction progress (<b>${esc(AUCTION_MODES[session.mode]?.name || session.mode)}</b>, Lot #${session.lotIndex + 1}).</p>
        <div class="row between" style="margin-top:16px"><button class="btn ghost" data-action="close-sheet">Keep saved auction</button><button class="btn primary" data-action="auc-discard-saved-confirm">Discard Auction</button></div>`, "Discard saved auction");
      return false;
    },

    "auc-discard-saved-confirm"() {
      closeSheet();
      stopTimer();
      try { localStorage.removeItem(SAVE_KEY); } catch {}
      session = initSession(session.mode);
      normalizePool(session);
      session.phase = "hub";
      save();
      parentRender();
      return false;
    },

    "auc-forget-room"(el) {
      const code = el.dataset.code;
      try {
        const rooms = roomSessions();
        delete rooms[code];
        localStorage.setItem('powerplay-private-rooms-v1', JSON.stringify(rooms));
      } catch {}
      parentRender();
      return false;
    },

    "auc-reset"() {
      if (!confirm("Reset auction? All bids and acquired squads will be restored.")) return;
      stopTimer();
      session = initSession(session.mode);
      normalizePool(session);
      save();
      parentRender();
    },

    "auc-toggle-sound"() {
      session.sound = !session.sound;
      save();
      parentRender();
    },

    "auc-speed"(el) {
      session.speed = el.dataset.speed;
      save();
      parentRender();
    },

    "auc-quick-react"(el) {
      const text = el.dataset.react;
      if (!text || !session.multiplayer?.active) return;
      mpAct("chat", { text }).catch(() => {});
      return false;
    },

    async "auc-launch-mp-league"() {
      try {
        await ctx.launchAuctionLeague(session.multiplayer);
      } catch (err) {
        alert(err.message || "Failed to launch multiplayer league.");
      }
    },

    "auc-trade-window"() {
      if(session.multiplayer?.active){actions['auc-launch-mp-league']();return false;}
      if(!['summary','squad'].includes(session.phase))return false;
      const user = userFranchise();
      if (!user || !user.squad.length) return alert("Your squad has no players to trade.");
      const others = Object.entries(session.franchises).filter(([c, f]) => c !== session.userTeam && f.squad.length);
      openSheet(`
        <div class="row between"><div><h2>Pre-Tournament Trade Window</h2><p class="muted">Swap a player from ${esc(user.name)} (${formatPurse(user.purse)} purse) with another franchise.</p></div><button class="btn icon ghost" data-action="close-sheet">${icon("x")}</button></div>
        <div class="stack" style="gap:12px;margin-top:14px;">
          <label>Your Player Out<select id="trade-out" style="width:100%;padding:8px;background:var(--panel);color:#fff;border:1px solid var(--line);border-radius:6px;">
            ${user.squad.map(p => `<option value="${esc(p.key)}">${esc(p.name)} (${formatPurse(p.price)} · ${p.overall || "-"} OVR)</option>`).join("")}
          </select></label>
          <label>Target Player In<select id="trade-in" style="width:100%;padding:8px;background:var(--panel);color:#fff;border:1px solid var(--line);border-radius:6px;">
            ${others.flatMap(([c, f]) => f.squad.map(p => `<option value="${esc(c)}::${esc(p.key)}">[${c}] ${esc(p.name)} (${formatPurse(p.price)} · ${p.overall || "-"} OVR)</option>`)).join("")}
          </select></label>
          <button class="btn primary" data-action="auc-execute-trade">Confirm Player Swap</button>
        </div>
      `);
    },

    "auc-execute-trade"() {
      if(session.multiplayer?.active||!['summary','squad'].includes(session.phase))return false;
      const outKey = document.getElementById("trade-out")?.value;
      const inVal = document.getElementById("trade-in")?.value || "";
      const [targetCode, inKey] = inVal.split("::");
      const user = userFranchise();
      const target = session.franchises[targetCode];
      if (!user || !target || !outKey || !inKey) return;
      const pOut = user.squad.find(p => p.key === outKey);
      const pIn = target.squad.find(p => p.key === inKey);
      if (!pOut || !pIn) return;
      const nextUser=user.squad.filter(p=>p.key!==outKey).concat(pIn),nextTarget=target.squad.filter(p=>p.key!==inKey).concat(pOut);
      if([nextUser,nextTarget].some(s=>s.filter(p=>p.overseas).length>8||!bestLineup(s,data.cards).length))return alert('This trade would leave an illegal squad or playing XII.');
      const diff = (pIn.price || 0) - (pOut.price || 0);
      if (user.purse < diff) return alert(`Insufficient purse for this trade (need ${formatPurse(diff)} more).`);
      if (target.purse < -diff) return alert(`${target.name} has insufficient purse for this trade.`);
      user.squad = user.squad.filter(p => p.key !== outKey).concat({ ...pIn, team: session.userTeam });
      target.squad = target.squad.filter(p => p.key !== inKey).concat({ ...pOut, team: targetCode });
      user.purse = +(user.purse - diff).toFixed(2);
      target.purse = +(target.purse + diff).toFixed(2);
      user.retentions=structuredClone(user.squad.filter(p=>p.retention));target.retentions=structuredClone(target.squad.filter(p=>p.retention));session.playingXI=null;
      save();
      closeSheet();
      parentRender();
    },

    "auc-view-pool"() {
      poolQuery='';poolSet='ALL';
      const room=auctionState(),sets=setProgress(room,auctionSetCards);
      const nonEmpty=sets.filter(s=>s.total>0);
      const activeIdx=nonEmpty.findIndex(s=>s.current);
      const remainingSets=nonEmpty.filter((s,idx)=>s.current||(s.remaining>0&&(activeIdx===-1||idx>activeIdx)));
      const remainingCount=remainingSets.reduce((sum,s)=>sum+s.players.length,0);
      openSheet(`<div class="row between"><div><h2>Auction Player Pool</h2><p>Showing <b id="auc-pool-count">${remainingCount}</b> remaining players</p></div><button class="btn icon ghost" data-action="close-sheet" aria-label="Close player pool">${icon('x')}</button></div>
        <div id="auc-pool-current" class="auction-set-progress"></div>
        <label class="auction-pool-search">Search players or roles<input type="search" id="auc-pool-search" placeholder="Search name, role or set" autocomplete="off"></label>
        <button class="btn ghost" data-action="auc-clear-pool">Clear filters</button><div class="auction-set-filters">${[{id:'ALL',name:'Remaining sets'},...remainingSets].map(s=>`<button class="chip" data-action="auc-pool-set" data-set="${s.id}" aria-pressed="${s.id==='ALL'}">${esc(s.name)}</button>`).join('')}</div>
        <div id="auc-pool-results" aria-live="polite"></div>`, 'Auction pool and sets');
      updatePoolDOM();
      return false;
    },
    "auc-pool-set"(el) {poolSet=el.dataset.set;updatePoolDOM();return false;},
    "auc-toggle-watch"(el) {
      const k = el.dataset.key;
      if (!k) return false;
      session.watchlist = session.watchlist || [];
      const idx = session.watchlist.indexOf(k);
      if (idx >= 0) {session.watchlist.splice(idx, 1);delete session.watchlistCeilings?.[k];if(currentLot()?.key===k)session.autoBidMax=null;}
      else session.watchlist.push(k);
      save();
      updatePoolDOM();
      return false;
    },
    "auc-clear-pool"() {poolSet='ALL';poolQuery='';const input=document.getElementById('auc-pool-search');if(input)input.value='';updatePoolDOM();return false;},

    "auc-view-franchises"() {
      openSheet(`
        <div class="row between">
          <h2>IPL Franchises Live Dashboard</h2>
          <button class="btn icon ghost" data-action="close-sheet">${icon("x")}</button>
        </div>
        <div style="overflow-x:auto;margin-top:14px;">
          <table class="franchise-leaderboard-table">
            <thead>
              <tr>
                <th>Team</th>
                <th>Purse Left</th>
                <th>Squad</th>
                <th>Overseas</th>
              </tr>
            </thead>
            <tbody>
              ${Object.values(session.franchises).map(f => {
                const mpPlayer = session.multiplayer?.active ? session.multiplayer.room?.players?.find(p => p.team === f.code && !p.spectator) : null;
                const amHost = session.multiplayer?.active && session.multiplayer.room?.players?.find(p => p.id === session.multiplayer.playerId)?.isHost;
                return `
                <tr class="${f.code === session.userTeam ? "active-user" : ""}">
                  <td>
                    <span class="row" style="gap:8px;align-items:center;">
                      <span class="retention-pill star" style="background:${f.a};color:#fff">${f.ab}</span>
                      <b>${esc(f.name)}</b>
                      ${mpPlayer ? `<span class="badge ok" style="font-size:10px;">${esc(mpPlayer.name)}</span>` : ""}
                      ${amHost && mpPlayer && !mpPlayer.isHost ? `<button type="button" class="btn ghost small" data-action="auc-mp-kick" data-pid="${esc(mpPlayer.id)}" style="color:var(--hot2);padding:2px 6px;font-size:10px;">Kick</button>` : ""}
                    </span>
                  </td>
                  <td><b style="color:var(--gold)">${formatPurse(f.purse)}</b></td>
                  <td>${f.squad.length} / 25</td>
                  <td>${f.squad.filter(p => p.overseas).length} / ${session.multiplayer?.room?.maxOverseas||8}</td>
                </tr>
              `; }).join("")}
            </tbody>
          </table>
        </div>
        <div class="row" style="margin-top:20px;justify-content:center">
          <button class="btn ghost" data-action="close-sheet">Close</button>
        </div>
      `, "Franchises Status");
      return false;
    },

    "auc-play-tournament"() {
      const user = userFranchise();
      const xiCandidates = buildPlayingXI(session.userTeam);
      const xi = session.playingXI || xiCandidates || [];
      const problems=lineupIssues(xi,user.squad,data.cards);
      if(problems.length){alert(problems.join("\n"));return false;}

      if (xi.length < 12) {
        alert("Please assemble at least 12 players in your squad before starting the tournament!");
        return false;
      }

      const overseasCount = xi.map(k => card(k)).filter(c => c && c.overseas).length;
      if (overseasCount > 4) {
        alert(`Your Playing XI has ${overseasCount} overseas players! Official IPL limit is maximum 4.`);
        return false;
      }

      const userVenue = user.venue || "Wankhede, Mumbai";
      const userObj = {
        name: user.name,
        players: xi,
        venue: userVenue,
        chem: chemistry(xi.map(k => card(k))),
        shift: shifts(xi.map(k => card(k))),
        away: { players: xi, shift: shifts(xi.map(k => card(k))) }
      };

      const opponents = Object.values(session.franchises)
        .filter(f => f.code !== session.userTeam)
        .map(f => {
          let oppXI = buildPlayingXI(f.code);

          return {
            name: f.name,
            players: oppXI,
            venue: f.venue || "Motera, Ahmedabad"
          };
        });

      const incomplete=opponents.filter(t=>t.players.length!==12);
      if(incomplete.length){alert(`Finish squad building before the tournament: ${incomplete.map(t=>t.name).join(", ")} need a legal XII.`);return false;}
      if(session.career)session.career.preseason=false;
      save();
      const ast = appState();
      ast.screen = "season";
      ast.name = user.name;
      ast.franchise = user.code;
      ast.venue = userVenue;
      ast.order = xi;
      ast.opponents = opponents.map(o => o.name);
      ast.seasonSeed = Math.floor(Math.random() * 1000000);
      ast.engineVersion = SIMULATION_VERSION;
      ast.matchInputs = null;
      ast.played = 0;
      ast.tab = "table";
      ast.statisticsExpanded={};

      ast.auctionTeams = [userObj, ...opponents];
      window._auctionTournamentTeams = ast.auctionTeams;
      ast.logged=false;ast.last=null;ast.watch=null;
      session.lastTournamentSeed=ast.seasonSeed;save();
      ctx.startSeason?.();
      parentRender();
    }
  };

  // --- SCREENS ---
  const screens = {
    // 0. Auction Mode Selector Screen
    mode() {
      return `
        <div class="auction-hub" style="max-width:960px;">
          <div class="auction-hero" style="text-align:center;">
            <span class="auction-badge">${icon("gavel")} IPL Auction 2026</span>
            <h1>Select Your <em>Auction Format</em></h1>
            <p>Customize retentions under official BCCI regulations, start a fresh draft, or play with all-time cricket legends.</p>
          </div>

          <div class="mode-selection-grid">
            <!-- Mode 1: 2026 Official Retentions -->
            <div class="mode-card ${session.mode === "retentions_2026" ? "selected" : ""}" data-action="auc-select-mode" data-mode="retentions_2026">
              <div class="mode-card-header">
                <div class="mode-icon-circle gold">${icon("shield-check")}</div>
                <div class="mode-title-block">
                  <span class="badge star">Customizable 2026</span>
                  <h3>IPL 2026 Retentions</h3>
                </div>
              </div>
              <p class="mode-desc">Start with the real retained contracts and opening purse. Release unwanted players for a full contract refund before the auction.</p>
              <div class="mode-stats-row">
                <div class="mode-stat-pill"><b>Custom</b> Retentions</div>
                <div class="mode-stat-pill"><b>Expanded</b> Player Pool</div>
                <div class="mode-stat-pill"><b>2026</b> Stars</div>
              </div>
              <button class="btn ${session.mode === "retentions_2026" ? "primary" : "ghost"} full" data-action="auc-select-mode" data-mode="retentions_2026">
                ${session.mode === "retentions_2026" ? "Selected (Continue)" : "Select 2026 Retentions"}
              </button>
            </div>

            <!-- Mode 2: 2026 Mega Auction -->
            <div class="mode-card ${session.mode === "mega_2026" ? "selected" : ""}" data-action="auc-select-mode" data-mode="mega_2026">
              <div class="mode-card-header">
                <div class="mode-icon-circle purple">${icon("crown")}</div>
                <div class="mode-title-block">
                  <span class="badge">BCCI Regulation</span>
                  <h3>2026 Mega Auction (Max 6)</h3>
                </div>
              </div>
              <p class="mode-desc">Classic IPL mega auction structure. Each franchise retains up to 6 players from 2026 squads under BCCI salary slabs (18/14/11/18/14/4). Non-retained enter the pool.</p>
              <div class="mode-stats-row">
                <div class="mode-stat-pill"><b>Max 6</b> Retentions</div>
                <div class="mode-stat-pill"><b>BCCI</b> Slabs</div>
                <div class="mode-stat-pill"><b>₹120 Cr</b> Purse</div>
              </div>
              <button class="btn ${session.mode === "mega_2026" ? "primary" : "ghost"} full" data-action="auc-select-mode" data-mode="mega_2026">
                ${session.mode === "mega_2026" ? "Selected (Continue)" : "Select 2026 Mega"}
              </button>
            </div>

            <!-- Mode 3: 2026 Full Auction -->
            <div class="mode-card ${session.mode === "full_2026" ? "selected" : ""}" data-action="auc-select-mode" data-mode="full_2026">
              <div class="mode-card-header">
                <div class="mode-icon-circle blue">${icon("lightning")}</div>
                <div class="mode-title-block">
                  <span class="badge ok">Clean Slate</span>
                  <h3>2026 Full Auction (No Retentions)</h3>
                </div>
              </div>
              <p class="mode-desc">Zero retentions! Every single 2026 IPL player — Virat Kohli, Jasprit Bumrah, Heinrich Klaasen, Kagiso Rabada, Shubman Gill — enters the pool with full ₹120.00 Cr purses.</p>
              <div class="mode-stats-row">
                <div class="mode-stat-pill"><b>0</b> Retentions</div>
                <div class="mode-stat-pill"><b>${buildModeSetup('full_2026').pool.length}</b> 2026 Players</div>
                <div class="mode-stat-pill"><b>₹120 Cr</b> All Teams</div>
              </div>
              <button class="btn ${session.mode === "full_2026" ? "primary" : "ghost"} full" data-action="auc-select-mode" data-mode="full_2026">
                ${session.mode === "full_2026" ? "Selected (Continue)" : "Select 2026 Full"}
              </button>
            </div>

          </div>

          <div class="row" style="justify-content:center;margin-top:12px;">
            <button class="btn ghost" data-action="auc-hub">${icon("arrow-left")} Back to Hub</button>
          </div>
        </div>
      `;
    },

    // 1. Hub Screen
    hub() {
      const user = userFranchise();
      const modeInfo = AUCTION_MODES[session.mode] || AUCTION_MODES.retentions_2026;
      const hasSavedSolo = !session.multiplayer?.active && (session.lotIndex > 0 || (session.soldList?.length || 0) > 0 || (session.unsoldList?.length || 0) > 0);
      const savedMpRooms = Object.values(roomSessions());
      const curSet = currentLot() ? (AUCTION_SET_DEFINITIONS.find(s => s.id === setId(currentLot(), auctionSetCards[currentLot().key], session.mode))?.name || currentLot().set) : 'Completed';

      return `
        <div class="auction-hub">
          ${hasSavedSolo ? `
            <div class="podium-box" style="padding:18px;border:1px solid rgba(255,215,106,0.45);background:rgba(255,215,106,0.06);">
              <div class="row between" style="flex-wrap:wrap;gap:12px;align-items:center;">
                <div>
                  <span class="badge star">Unfinished Solo Auction</span>
                  <h3 style="margin:6px 0 4px;">${esc(modeInfo.name)} · ${esc(user.name)}</h3>
                  <p class="muted" style="font-size:12px;margin:0;">
                    Set: <b>${esc(curSet)}</b> · Progress: <b>Lot #${session.lotIndex + 1} of ${session.pool.length}</b> · Purse: <b style="color:var(--gold)">${formatPurse(user.purse)}</b>
                  </p>
                </div>
                <div class="row" style="gap:8px;flex-wrap:wrap;">
                  <button class="btn primary small" data-action="auc-start-room">${icon("play")} Resume Auction</button>
                  <button class="btn ghost small" data-action="auc-start-new">Start New Auction</button>
                  <button class="btn ghost small" data-action="auc-discard-saved" style="color:var(--hot2);">Discard</button>
                </div>
              </div>
            </div>
          ` : ''}
          ${savedMpRooms.length ? `
            <div class="podium-box" style="padding:16px;">
              <div class="row between" style="align-items:center;flex-wrap:wrap;gap:10px;">
                <div>
                  <span class="badge ok">Saved Multiplayer Rooms</span>
                  <p class="muted" style="font-size:12px;margin:4px 0 0;">Resume an active multiplayer room or remove old sessions.</p>
                </div>
                <div class="row" style="gap:8px;flex-wrap:wrap;">
                  ${savedMpRooms.map(r => `
                    <span class="row" style="gap:4px;align-items:center;">
                      <button class="btn primary small" data-action="auc-load-room" data-code="${esc(r.code)}">Resume ${esc(r.code)} (${esc(r.team)})</button>
                      <button class="btn ghost small" data-action="auc-forget-room" data-code="${esc(r.code)}" title="Forget room">✕</button>
                    </span>
                  `).join('')}
                </div>
              </div>
            </div>
          ` : ''}
          <div class="auction-hero">
            <div class="row between" style="align-items:flex-start;">
              <span class="auction-badge">${icon("gavel")} IPL Auction · <b style="color:#fff">${modeInfo.name}</b></span>
              <div class="row" style="gap:8px;">
                <button class="btn ghost small" data-action="auc-multiplayer-hub" style="font-size:13px;padding:6px 14px;border-radius:999px;">
                  ${icon("users-three")} Play with Friends
                </button>
                <button class="btn ghost small" data-action="auc-mode-screen" style="font-size:12px;padding:6px 12px;border-radius:999px;">
                  ${icon("arrows-clockwise")} Switch Mode
                </button>
              </div>
            </div>
            <h1>Your franchise.<br><em>Your next chapter.</em></h1>
            <p>${session.mode === "retentions_2026" ? "Start with real 2026 retained contracts and opening purses, release players, then bid from an expanded recent-IPL player pool." : modeInfo.desc}</p>
            <details class="auction-pool-note"><summary>About the player pool</summary><p>Auction modes use the expanded 2026 player pool. Ratings use the supplied Cricsheet archive; players without deliveries remain unrated.</p></details>
            <div class="row auction-hub-actions" style="gap:12px;flex-wrap:wrap">
              <button class="btn primary big" data-action="auc-start-room">${icon("play")} Enter Auction Room</button>
              <button class="btn ghost" ${(!AUCTION_MODES[session.mode]?.allowCustomRetentions || session.career?.preseason)?"hidden":""} data-action="auc-choose-retentions" style="color:var(--gold);border-color:rgba(255,215,106,0.4)">
                ${icon("sparkle")} ${session.mode === "retentions_2026" ? "Manage retained squad" : "Choose Retentions"} (${user.retentions.length})
              </button>
              <button class="btn ghost" data-action="auc-view-pool">${icon("magnifying-glass")} Player Pool (${session.pool.length})</button>
              <button class="btn ghost" data-action="auc-squad-view">${icon("users-three")} View Squad (${user.squad.length})</button>
              <button class="btn ghost" data-action="auc-reset" style="color:var(--hot2)">${icon("arrow-counter-clockwise")} Reset</button>
            </div>
            <div class="row" style="gap:8px;align-items:center;margin-top:10px;">
              <span class="muted" style="font-size:12px;font-weight:600;">⏱️ Bid Clock:</span>
              <button type="button" class="btn small ${(session.bidTimer || 10) === 10 ? 'primary' : 'ghost'}" data-action="auc-set-bid-timer" data-timer="10">10 Seconds (Standard)</button>
              <button type="button" class="btn small ${(session.bidTimer || 10) === 5 ? 'primary' : 'ghost'}" data-action="auc-set-bid-timer" data-timer="5">5 Seconds (Blitz)</button>
            </div>
          </div>

          <div class="stack" style="gap:12px">
            <div class="row between">
              <div>
                <h2>Choose Your Franchise</h2>
                <p class="muted" style="font-size:13px">Managing: <b style="color:var(--gold)">${esc(user.name)}</b> · Purse: <b>${formatPurse(user.purse)}</b></p>
              </div>
              <button class="btn ghost" data-action="auc-view-franchises">${icon("table")} All 10 Teams</button>
            </div>

            <div class="franchise-grid">
              ${Object.values(session.franchises).map(f => `
                <div class="franchise-card ${f.code === session.userTeam ? "selected" : ""}" data-action="auc-select-team" data-code="${f.code}">
                  <div class="franchise-card-header">
                    <img class="team-logo" src="icons/teams/${f.code}.svg" alt="${esc(f.name)} logo" width="52" height="52">
                    <div class="franchise-name-block">
                      <h3>${esc(f.name)}</h3>
                      <span>${esc(f.venue.split(",")[0])}</span>
                    </div>
                  </div>
                  <div class="franchise-stats">
                    <div class="franchise-stat-item">
                      <b>${formatPurse(f.purse)}</b>
                      <span>Purse Left</span>
                    </div>
                    <div class="franchise-stat-item">
                      <b>${f.retentions.length}</b>
                      <span>Retained</span>
                    </div>
                  </div>
                  <div class="franchise-retentions-summary">
                    ${f.retentions.length === 0 ? `<span class="muted" style="font-size:11px;">0 retentions (Full 120 Cr purse)</span>` :
                      f.retentions.slice(0, 3).map(r => `
                        <span class="retention-pill ${r.price >= 15 ? "star" : ""}">
                          ${esc(r.name.split(" ").slice(-1)[0])} · ${r.role === "bowler" ? "Bowler" : r.role === "all-rounder" ? "All-Rounder" : "Batter"}
                        </span>
                      `).join("")}
                    ${f.retentions.length > 3 ? `<span class="retention-pill">+${f.retentions.length - 3} more</span>` : ""}
                  </div>
                </div>
              `).join("")}
            </div>
          </div>
        </div>
      `;
    },

    // 2. Multiplayer Hub Screen (Create or Join)
    "mp-hub"() {
      return `
        <div class="auction-hub" style="max-width:800px;">
          <div class="auction-hero" style="text-align:center;">
            <span class="auction-badge">${icon("users-three")} Real-Time Multiplayer Auction</span>
            <h1>Play With <em>Your Friends</em></h1>
            <p>Host an auction room or join your friends' room. Pick your franchise, choose your retentions, chat, and battle in real-time live bidding wars!</p>
          </div>

          <div class="mode-selection-grid" style="grid-template-columns:1fr 1fr;">
            <!-- Create Room -->
            <div class="mode-card selected">
              <div class="mode-card-header">
                <div class="mode-icon-circle gold">${icon("plus-circle")}</div>
                <div class="mode-title-block">
                  <span class="badge star">Host</span>
                  <h3>Create Auction Room</h3>
                </div>
              </div>
              <p class="mode-desc">Create a room, choose format, and share the six-character code or invite link with friends.</p>
              <div class="stack" style="gap:10px;margin-top:6px;">
                <label for="mp-host-name" style="font-size:12px;font-weight:700;color:var(--gold);">Your Display Name (Required):</label>
                <input type="text" id="mp-host-name" value="${esc(savedDisplayName())}" maxlength="40" placeholder="Enter your name (e.g. Rahul)"
                  style="padding:10px 12px;background:var(--panel);border:1px solid var(--line);color:#fff;border-radius:8px;font-size:14px;" />
                <label for="mp-host-mode" style="font-size:12px;color:var(--dim);margin-top:2px;">Auction Format:</label>
                <select id="mp-host-mode" style="padding:9px 12px;background:var(--panel);border:1px solid var(--line);color:#fff;border-radius:8px;font-size:13px;">
                  ${Object.entries(AUCTION_MODES).map(([k, m]) => `<option value="${k}" ${k === session.mode ? 'selected' : ''}>${esc(m.name)}</option>`).join('')}
                </select>
                <label style="font-size:12px;color:var(--dim);margin-top:2px;">Select Your Franchise:</label>
                <div class="mp-team-picker-grid">
                  ${Object.values(session.franchises).map(f => {
                    const isSel = f.code === session.userTeam;
                    return `
                      <button type="button" class="mp-team-pick-btn ${isSel ? "selected" : ""}"
                        data-action="auc-select-team" data-code="${f.code}"
                        style="--team-c:${f.a};">
                        <img class="team-logo" src="icons/teams/${f.code}.svg" alt="${esc(f.name)} logo" width="52" height="52">
                        <span class="mp-pick-name">${f.name}</span>
                        ${isSel ? `<span class="mp-pick-check">✓</span>` : ""}
                      </button>
                    `;
                  }).join("")}
                </div>
                <input type="hidden" id="mp-host-team" value="${session.userTeam}" />
                <label style="font-size:12px;color:var(--dim);margin-top:4px;">Bid Clock Timer:</label>
                <div class="row" style="gap:8px;">
                  <button type="button" class="btn small ${(session.bidTimer || 10) === 10 ? 'primary' : 'ghost'}" data-action="auc-select-create-timer" data-timer="10">⏱️ 10s (Standard)</button>
                  <button type="button" class="btn small ${(session.bidTimer || 10) === 5 ? 'primary' : 'ghost'}" data-action="auc-select-create-timer" data-timer="5">⚡ 5s (Blitz)</button>
                </div>
                <p class="muted" style="font-size:12px;">Standard 2026 Retentions preserves official remaining purses. Other presets must cover existing contracts. Overseas squad limits are separate from the four-player playing XII limit.</p>
                <div class="row" style="gap:8px;align-items:center;flex-wrap:wrap;">
                  <label class="muted" style="font-size:12px;">Purse Cap:
                    <select id="mp-host-purse" style="margin-left:4px;padding:4px 8px;background:var(--panel);border:1px solid var(--line);color:#fff;border-radius:6px;font-size:12px;">
                      <option value="120" selected>₹120 Cr (Standard)</option>
                      <option value="150">₹150 Cr (High-Roller)</option>
                      <option value="80">₹80 Cr (Budget)</option>
                      <option value="45">₹45 Cr (Mini)</option>
                    </select>
                  </label>
                  <label class="muted" style="font-size:12px;">Max Overseas:
                    <select id="mp-host-overseas" style="margin-left:4px;padding:4px 8px;background:var(--panel);border:1px solid var(--line);color:#fff;border-radius:6px;font-size:12px;">
                      <option value="8" selected>8 (IPL Standard)</option>
                      <option value="6">6</option>
                      <option value="10">10</option>
                    </select>
                  </label>
                  <label class="muted" style="font-size:12px;display:flex;align-items:center;gap:4px;">
                    <input type="checkbox" id="mp-host-ai" ${(session.aiEnabled ?? true) ? "checked" : ""} onchange="window._aucSetAiEnabled && window._aucSetAiEnabled(this.checked)" /> AI Bots for empty teams
                  </label>
                </div>
                <p id="mp-host-error" style="color:var(--hot2);font-size:12px;margin:0;" hidden></p>
                <button class="btn primary full" data-action="auc-create-room" style="margin-top:6px;">
                  ${icon("play")} Create Room
                </button>
              </div>
            </div>

            <!-- Join Room -->
            <div class="mode-card">
              <div class="mode-card-header">
                <div class="mode-icon-circle blue">${icon("sign-in")}</div>
                <div class="mode-title-block">
                  <span class="badge ok">Join</span>
                  <h3>Join Friend's Room</h3>
                </div>
              </div>
              <p class="mode-desc">Enter the room code shared by your friend, or click their invite link to jump in directly.</p>
              <div class="stack" style="gap:10px;margin-top:6px;">
                <button class="btn ghost full big" data-action="auc-join-prompt" style="padding:14px;font-size:16px;">
                  ${icon("key")} Enter Room Code
                </button>
              </div>
            </div>
          </div>

          <div class="row" style="justify-content:center;margin-top:12px;">
            <button class="btn ghost" data-action="auc-hub">${icon("arrow-left")} Back to Single Player</button>
          </div>
        </div>
      `;
    },

    // 3. Multiplayer Lobby Screen
    "mp-lobby"() {
      const room = session.multiplayer.room;
      if (!room) return screens.hub();

      const myId = session.multiplayer.playerId;
      const me = room.players.find(p => p.id === myId) || { name: "You", team: session.userTeam, isHost: false, ready: false };
      const isHost = me.isHost;
      const myFranchise = room.franchises[me.team] || {name:'Spectator',purse:0,retentions:[]};
      const managers=room.players.filter(p=>!p.spectator),aiCount=room.aiEnabled===false?0:Object.keys(room.franchises).length-managers.length;
      const takenTeams = new Map(room.players.map(p => [p.team, p]));

      return `
        <div class="auction-hub" style="max-width:960px;">
          <!-- Room Header Bar -->
          <div class="auction-hero" style="padding:20px 24px;">
            <div class="row between" style="flex-wrap:wrap;gap:12px;align-items:center;">
              <div>
                <span class="auction-badge">${icon("users-three")} Multiplayer Room · <b style="color:#fff">${room.code}</b> · <span style="color:var(--win)">${esc(session.connectionStatus || 'Connected')}</span></span>
                ${room.aiEnabled === false ? `<span class="badge warn" style="margin-left:6px;">🚫 No AI Bots (Human-only teams)</span>` : `<span class="badge ok" style="margin-left:6px;">🤖 AI Bots Enabled</span>`}
                <h1 style="font-size:28px;margin:4px 0 0;">Lobby · <em>${AUCTION_MODES[room.mode]?.name || "IPL Auction"}</em></h1>
              </div>
              <div class="row" style="gap:8px;flex-wrap:wrap;">
                <button class="btn primary small" data-action="auc-copy-link" style="border-radius:999px;">
                  ${icon("copy")} Copy Invite Link
                </button>
                <button class="btn ghost small" data-action="auc-leave-room" style="color:var(--hot2);border-radius:999px;">
                  Leave Room
                </button>
              </div>
            </div>
            ${room.lobbyDeadline ? (() => {
              const s = Math.max(0, Math.ceil((room.lobbyDeadline * 1000 + (session.clockOffset || 0) - Date.now()) / 1000));
              const urgent = s < 60;
              return `
                <div id="mp-lobby-countdown-box" class="stack" style="margin-top:14px;padding:12px 14px;border-radius:10px;background:${urgent ? 'rgba(239,68,68,0.12)' : 'rgba(255,215,106,0.08)'};border:1px solid ${urgent ? 'rgba(239,68,68,0.55)' : 'rgba(255,215,106,0.35)'};gap:4px;">
                  <div class="row between" style="align-items:center;flex-wrap:wrap;gap:8px;">
                    <span style="font-size:13px;">⏱️ <b>Lobby Auto-Launch Countdown:</b> <b id="mp-lobby-countdown" style="color:${urgent ? 'var(--hot2)' : 'var(--gold)'};font-size:16px;">${Math.floor(s/60)}:${String(s%60).padStart(2,'0')}</b></span>
                    <span class="badge ${urgent ? 'warn' : 'star'}" style="font-size:11px;">${urgent ? 'Launching Soon' : 'Auto-Start Timer'}</span>
                  </div>
                  <span class="muted" style="font-size:12px;">The auction will automatically begin when the countdown ends, even if some managers are not ready. Please complete your team setup before the timer expires.</span>
                </div>
              `;
            })() : ''}
            <div class="row" style="margin-top:12px;gap:8px;align-items:center;flex-wrap:wrap;">
              <label for="mp-lobby-rename-input" class="muted" style="font-size:12px;">Your Name:</label>
              <input type="text" id="mp-lobby-rename-input" value="${esc(me.name)}" maxlength="40" style="padding:6px 10px;background:var(--panel);border:1px solid var(--line);color:#fff;border-radius:8px;font-size:13px;max-width:200px;" />
              <button type="button" class="btn ghost small" data-action="auc-mp-rename">Update Name</button>
            </div>
          </div>

          <div class="mp-lobby-grid">
            <!-- Left: Players & Franchise Selection -->
            <div class="stack" style="gap:16px;">
              <!-- Room Lineup Breakdown Banner -->
              <div class="row between" style="background:rgba(255,255,255,0.03);border:1px solid var(--line);border-radius:12px;padding:12px 16px;align-items:center;">
                <div class="row" style="gap:8px;align-items:center;">
                  <span class="badge star" style="font-size:12px;">👥 ${managers.length} Human Players</span>
                  <span class="badge ok" style="font-size:12px;">🤖 ${aiCount} AI Teams</span>
                </div>
                <span class="muted" style="font-size:12px;">${room.aiEnabled===false?managers.length+' participating teams':'10 participating teams'} · ${room.maxOverseas||8} overseas contracts, 4 in XII</span>
              </div>

              <!-- Connected Human Players -->
              <div class="podium-box" style="padding:18px;">
                <div class="row between" style="align-items:center;border-bottom:1px solid var(--line);padding-bottom:10px;flex-wrap:wrap;gap:8px;">
                  <h3>Human Managers (${managers.length})</h3>
                  <div class="row" style="gap:6px;align-items:center;">
                    <span class="badge ok" style="font-size:11px;">${managers.filter(p => p.ready).length} Ready</span>
                    <span class="badge ${room.players.some(p => !p.ready) ? 'warn' : ''}" style="font-size:11px;">${managers.filter(p => !p.ready).length} Not Ready</span>
                  </div>
                </div>

                <div class="stack" style="gap:8px;margin-top:12px;">
                  ${room.players.map(p => {
                    const f = room.franchises[p.team];
                    return `
                      <div class="result-row auction-member" style="padding:10px 14px;border-radius:10px;align-items:center;">
                        <span class="row" style="gap:10px;align-items:center;">
                          <span class="retention-pill star" style="background:${f?.a || "#123f92"};color:#fff">${f?.ab || p.team}</span>
                          <b title="${esc(p.name)}">${esc(p.name)}</b>
                          ${p.isHost ? `<span class="badge star" style="font-size:10px;">Host</span>` : ""}
                          ${p.id === myId ? `<span class="badge ok" style="font-size:10px;">You</span>` : ""}
                        </span>
                        <span class="row" style="gap:8px;align-items:center;">
                          <span class="muted" style="font-size:12px">${f?.retentions?.length || 0} Retained</span>
                          <span class="badge ${p.online === false ? "warn" : p.ready ? "ok" : ""}">${p.online === false ? "Disconnected" : p.ready ? "✓ Ready" : "Not Ready"}</span>
                          <span class="muted" style="font-size:12px">${formatPurse(f?.purse || 120)}</span>
                          ${isHost && !p.isHost ? `<button type="button" class="btn ghost small" data-action="auc-mp-kick" data-pid="${esc(p.id)}" style="color:var(--hot2);padding:2px 8px;font-size:11px;">Kick</button>` : ""}
                        </span>
                      </div>
                    `;
                  }).join("")}
                </div>
              </div>

              <!-- Franchise Selection & Status -->
              <div class="podium-box" style="padding:18px;">
                <div class="row between" style="align-items:center;border-bottom:1px solid var(--line);padding-bottom:10px;">
                  <div>
                    <h3>${room.aiEnabled===false?'Choose a franchise · unclaimed teams sit out':'10 IPL Franchises (Human vs AI)'}</h3>
                    <span class="muted" style="font-size:12px;">Click any unclaimed franchise to manage it</span>
                  </div>
                </div>

                <div class="mp-lobby-teams-grid">
                  ${Object.values(room.franchises).map(f => {
                    const claimed = takenTeams.get(f.code);
                    const isMine = me.team === f.code;
                    return `
                      <button type="button" class="mp-lobby-team-card ${isMine ? "selected" : ""} ${claimed && !isMine ? "claimed" : ""}"
                        ${me.spectator || (claimed && !isMine) ? "disabled" : ""}
                        data-action="auc-select-team" data-code="${f.code}"
                        style="--t-color:${f.a};">
                        <span class="mp-card-crest" style="background:${f.a};color:#fff">${f.ab}</span>
                        <div class="mp-card-info">
                          <b class="mp-card-name">${f.name}</b>
                          <span class="mp-card-sub">${formatPurse(f.purse)} · ${f.retentions?.length || 0} Retained</span>
                        </div>
                        <div class="mp-card-badge-wrap">
                          ${isMine ? `<span class="badge ok" style="font-weight:700">✓ You</span>` :
                            claimed ? `<span class="badge star" style="font-size:11px;">👤 ${esc(claimed.name)}</span>` :
                            `<span class="badge" style="background:rgba(255,255,255,0.08);color:var(--dim);font-size:11px;">${room.aiEnabled===false?'Unclaimed':'🤖 AI'}</span>`}
                        </div>
                      </button>
                    `;
                  }).join("")}
                </div>
              </div>

              <!-- Retentions & Ready Bar -->
              <div class="podium-box" style="padding:18px;">
                <div class="row between" style="align-items:flex-start;flex-wrap:wrap;gap:12px;">
                  <div>
                    <span class="muted" style="font-size:12px">Your Team: <b style="color:#fff">${myFranchise.name}</b></span>
                    <div style="font-size:15px;margin-top:2px;">Purse: <b style="color:var(--gold)">${formatPurse(myFranchise.purse)}</b> · Retained: <b>${myFranchise.retentions?.length || 0}${session.mode === "retentions_2026" ? "" : " / 6"}</b></div>
                    <p class="muted" style="font-size:11px;margin:4px 0 0;max-width:380px;">
                      ${session.mode === "retentions_2026" ? "Keep your 2026 contracts or release players for a full refund. AI teams keep their original retained squads." : `Choose up to 6 retentions. Default retentions are already included for participating franchises.`}
                    </p>
                  </div>
                  <div class="row" style="gap:10px;align-items:center;">
                    <button class="btn ghost" ${(me.spectator || !AUCTION_MODES[session.mode]?.allowCustomRetentions || session.career?.preseason)?"hidden":""} data-action="auc-choose-retentions" style="color:var(--gold);border-color:rgba(255,215,106,0.4);">
                      ${icon("sparkle")} ${session.mode === "retentions_2026" ? "Manage retained squad" : "Choose Retentions"} (${myFranchise.retentions?.length || 0})
                    </button>
                    <button class="btn ${me.ready ? "ghost" : "primary"}" data-action="auc-mp-toggle-ready" ${me.spectator?"disabled":""}>
                      ${me.ready ? "✓ Ready" : "Set Ready"}
                    </button>
                  </div>
                </div>

                ${isHost ? `
                  <div class="row between" style="margin-top:14px;border-top:1px solid var(--line);padding-top:12px;align-items:center;flex-wrap:wrap;gap:8px;">
                    <div class="row" style="gap:8px;align-items:center;">
                      <span class="muted" style="font-size:12px;font-weight:600;">⏱️ Bid Clock:</span>
                      <button type="button" class="btn small ${(room.bidTimer || 10) === 10 ? 'primary' : 'ghost'}" data-action="auc-set-bid-timer" data-timer="10">10 Seconds (Standard)</button>
                      <button type="button" class="btn small ${(room.bidTimer || 10) === 5 ? 'primary' : 'ghost'}" data-action="auc-set-bid-timer" data-timer="5">5 Seconds (Blitz)</button>
                    </div>
                    <span class="muted" style="font-size:11px;">Current: <b>${room.bidTimer || 10}s per bid</b></span>
                  </div>
                  <div class="row" style="margin-top:14px;border-top:1px solid var(--line);padding-top:14px;justify-content:space-between;align-items:center;">
                    <span class="muted" style="font-size:12px;">${managers.length} human player(s) · AI plays remaining ${aiCount} team(s)</span>
                    <button class="btn primary big" data-action="auc-mp-start-auction" style="font-size:16px;padding:12px 24px;">
                      ${icon("play")} Launch Live Auction
                    </button>
                  </div>
                ` : `
                  <p class="muted" style="text-align:center;font-size:13px;margin:12px 0 0;">Waiting for Host (${esc(room.players.find(p => p.isHost)?.name || "Host")}) to start the auction... (Bid Timer: <b>${room.bidTimer || 10}s</b>)</p>
                `}
              </div>
            </div>

            <!-- Right: Real-Time In-Room Chat -->
            <div class="feed-box" style="height:auto;max-height:560px;">
              <div class="feed-header">
                <span>Room Live Chat</span>
                <span class="badge ok">${room.code}</span>
              </div>
              <div class="feed-list" id="mp-lobby-chat-list" style="flex:1;min-height:300px;max-height:420px;overflow-y:auto;display:flex;flex-direction:column;gap:6px;">
                ${room.chat.map(m => `
                  <div class="feed-item" style="display:flex;flex-direction:column;align-items:flex-start;gap:2px;padding:6px 10px;">
                    <div class="row between" style="width:100%;font-size:11px;">
                      <span style="font-weight:700;color:${m.team ? "var(--gold)" : "var(--dim)"}">${m.team ? `[${m.team}] ` : ""}${esc(m.sender)}</span>
                      <span class="muted">${m.time}</span>
                    </div>
                    <span style="font-size:13px;word-break:break-word;">${esc(m.text)}</span>
                  </div>
                `).join("")}
              </div>
              <div class="row" style="gap:8px;margin-top:10px;">
                <input type="text" id="mp-chat-input" placeholder="Chat with room..."
                  style="flex:1;padding:8px 12px;background:var(--panel);border:1px solid var(--line);color:#fff;border-radius:8px;font-size:13px;"
                  onkeydown="if(event.key==='Enter') document.querySelector('[data-action=auc-send-chat]').click();" />
                <button class="btn primary small" data-action="auc-send-chat">Send</button>
              </div>
            </div>
          </div>
        </div>
      `;
    },

    // 4. Live Auction Room (Supports both Single Player & Multiplayer!)
    room() {
      const lot = currentLot();
      if (!lot) return screens.summary();

      const user = userFranchise();
      const isMp = session.multiplayer?.active;
      const mpRoom = session.multiplayer?.room;
      const curBid = isMp && mpRoom ? mpRoom.currentBid : session.currentBid;
      const leadingTeam = isMp && mpRoom ? mpRoom.leadingTeam : session.leadingTeam;
      const gavelCount = isMp && mpRoom ? mpRoom.gavelCount : session.gavelCount;
      const historyList = isMp && mpRoom ? mpRoom.history : session.history;
      const nextBid = session.multiplayer?.active ? nextRoomBid(session.multiplayer.room) : (session.leadingTeam ? getNextBid(curBid) : currentLot()?.basePrice);
      const isLeading = leadingTeam === user.code;
      const leadingF = leadingTeam ? (isMp ? mpRoom.franchises[leadingTeam] : session.franchises[leadingTeam]) : null;
      const isSold = gavelCount >= 3;
      const isUnsold = gavelCount === -1;
      const isHost = !isMp || (isMp && mpRoom?.players?.find(p => p.id === session.multiplayer.playerId)?.isHost);
      const c = card(lot.key);

      // Squad limits and overseas safety checks
      const userSquad = user?.squad || [];
      const overseasCount = userSquad.filter(p => p.overseas).length;
      const maxOverseas = (isMp && mpRoom?.maxOverseas) ? mpRoom.maxOverseas : 8;
      const isOverseasCapped = lot.overseas && overseasCount >= maxOverseas;
      const isSpectator = isMp && mpRoom?.players?.find(p => p.id === session.multiplayer.playerId)?.spectator;
      const isSquadCapped = userSquad.length >= 25;
      const neededSlots = Math.max(0, 18 - userSquad.length - 1);
      const minReserve = +(neededSlots * 0.30).toFixed(2);
      const isPurseShort = (user.purse - nextBid) < minReserve;
      const cannotBid = gavelCount !== 0 || !!mpRoom?.paused || isLeading || isPurseShort || user.purse < nextBid || isOverseasCapped || isSquadCapped;
      const bidHint=bidPending?'':bidBlockReason(auctionState(),user,lot,nextBid)||([.2,.5,1].some(inc=>user.purse-getQuickBid(curBid,lot.basePrice,!!leadingTeam,inc)<minReserve)?'Higher bids need more available purse.':'');

      return `
        <div class="auction-stage">
          <div class="stage-main">
            <!-- Podium Header with Timer & Controls -->
            <div class="podium-box">
              <div id="auc-set-progress" class="auction-set-progress">${renderSetProgress()}</div>
              <div class="podium-header">
                <div class="auctioneer-info">
                  <div class="gavel-icon-wrap ${gavelCount > 0 ? "strike" : ""}">${icon("gavel")}</div>
                  <div class="auctioneer-status">
                    <h4>Mallika Sagar · Auctioneer</h4>
                    <span>Lot #${(isMp ? mpRoom.lotIndex : session.lotIndex) + 1} of ${(isMp ? mpRoom.pool : session.pool).length} · <b style="color:var(--gold)">${esc(AUCTION_SET_DEFINITIONS.find(s=>s.id===setId(lot,auctionSetCards[lot.key],isMp?mpRoom.mode:session.mode))?.name||lot.set)}</b>${(session.watchlist||[]).includes(lot.key)?` <span class="badge star" style="margin-left:6px;">★ Watchlisted</span>`:""}</span>
                  </div>
                </div>
                <div class="row" style="gap:8px;flex-wrap:wrap;align-items:center;">
                  <div class="bid-timer-pill ${bidTimeRemaining <= 3 ? "urgent" : ""}" id="auc-bid-timer-pill">
                    ⏱️ <b id="auc-bid-timer-val">${bidTimeRemaining}s</b>
                  </div>
                  ${isHost ? `
                    <button class="host-ctrl-btn" data-action="auc-toggle-bid-timer" title="Toggle between 10s and 5s timer">⏱️ ${session.bidTimer || 10}s</button>
                  ` : ""}
                  ${isHost?`<button class="host-ctrl-btn" data-action="auc-skip-player">Skip Player</button>
                  <button class="host-ctrl-btn" data-action="auc-skip-set" title="Skip remaining players in this set">⏩ Skip Set</button>
                  <button class="host-ctrl-btn danger" data-action="auc-end-auction" title="End auction & proceed to squad">🏁 End Auction</button>`:""}
                  <button class="btn icon ghost" data-action="auc-view-pool" title="View Player Pool">${icon("list")}</button>
                  <button class="btn icon ghost" data-action="auc-toggle-sound" title="Toggle Sound">${icon(session.sound ? "speaker-high" : "speaker-slash")}</button>
                  <button class="btn icon ghost" data-action="auc-view-franchises" title="Franchises Status">${icon("chart-bar")}</button>
                  <button class="btn icon ghost" data-action="${isMp ? "auc-leave-room" : "auc-hub"}" title="Exit">${icon("x")}</button>
                </div>
              </div>

              <!-- Live Countdown Progress Bar & Shot Clock -->
              <div class="bid-timer-container">
                <div class="bid-timer-row">
                  <span class="bid-clock-label">⏱️ BID SHOT CLOCK</span>
                  <span class="bid-clock-countdown" id="auc-bid-clock-text">${bidTimeRemaining}s</span>
                </div>
                <div class="bid-timer-bar">
                  <div class="bid-timer-bar-fill ${bidTimeRemaining <= 3 ? "urgent" : bidTimeRemaining <= 5 ? "warning" : ""}" id="auc-bid-timer-bar"
                    style="width:${((bidTimeRemaining / (isMp && mpRoom?.bidTimer ? mpRoom.bidTimer : (session.bidTimer || 10))) * 100).toFixed(1)}%"></div>
                </div>
              </div>

              <!-- Live Bid Display -->
              <div class="bid-spotlight">
                <div>
                  <span class="muted" style="font-size:12px;text-transform:uppercase;letter-spacing:0.5px">Current High Bid</span>
                  <div class="current-bid-amount">${formatPurse(curBid)}</div>
                </div>
                <div class="current-bid-team">
                  ${leadingF ? `
                    <div class="bid-team-crest" style="background:rgba(255,255,255,0.06);padding:4px"><img src="/app/icons/teams/${esc(leadingF.code || leadingF.ab)}.svg" alt="${esc(leadingF.ab)}" style="width:100%;height:100%;object-fit:contain"></div>
                    <div>
                      <div class="row" style="gap:6px;align-items:center;">
                        <b style="font-size:16px;color:#fff">${esc(leadingF.name)}</b>
                        ${leadingF.code === user.code ? `<span class="badge ok" style="font-size:10px;">You</span>` :
                          (isMp && mpRoom?.players?.find(p => p.team === leadingTeam)) ? `<span class="badge star" style="font-size:10px;">${esc(mpRoom.players.find(p => p.team === leadingTeam).name)}</span>` :
                          (isMp ? `<span class="badge" style="font-size:10px;background:#334155;color:#cbd5e1;">🤖 AI Bot</span>` : "")}
                      </div>
                      <div class="muted" style="font-size:12px">${leadingF.code === user.code ? "🌟 You are leading the bid" : (isMp && mpRoom?.players?.find(p => p.team === leadingTeam) ? `👤 Human bidder is in the lead` : (isMp ? `🤖 Counter-bid by AI bot` : `In the lead`))}</div>
                    </div>
                  ` : `
                    <span class="muted" style="font-size:14px">Opening at base price</span>
                  `}
                </div>
              </div>

              <!-- Gavel Status Bar -->
              <div class="bid-call-ticker">
                <span>
                  ${mpRoom?.paused ? '<b>Auction paused · waiting for the host to resume.</b>' : isSold ? `🔨 <b style="color:var(--win)">SOLD to ${leadingF?.name || leadingTeam} for ${formatPurse(curBid)}!</b>` :
                    isUnsold ? `❌ <b style="color:var(--warn)">UNSOLD at ${formatPurse(lot.basePrice || 2.0)}</b>` :
                    gavelCount === 2 ? `⚠️ Going twice at ${formatPurse(curBid)}...` :
                    gavelCount === 1 ? `⏳ Going once at ${formatPurse(curBid)}...` :
                    `🎯 Bidding is active. Next minimum bid: <b>${formatPurse(nextBid)}</b>`}
                </span>
                <span class="muted" style="font-size:12px">Purse left: <b style="color:var(--gold)">${formatPurse(user.purse)}</b></span>
              </div>
            </div>

            <!-- Player Spotlight Card with Hidden Scores (Scouted Profile) -->
            <div class="player-spotlight-card">
              <div class="spotlight-card-left">
                ${c ? playerCard(c, { hideRating: true }) : `
                  <div class="fc gold">
                    <span class="fc-ovr">?</span>
                    <b>${esc(lot.name)}</b>
                  </div>
                `}
              </div>
              <div class="spotlight-details">
                <span class="spotlight-set-tag">${icon("tag")} ${lot.category} · ${lot.overseas ? "✈️ Overseas" : "🇮🇳 India"} · 2026 IPL Player</span>
                <div class="row between" style="align-items:center;">
                  <h2>${esc(lot.name)}</h2>
                  <span class="spotlight-confidential-badge">${icon("shield-star")} Scouted Talent · Rating Hidden</span>
                </div>
                <div class="row" style="gap:8px;flex-wrap:wrap">
                  <span class="spotlight-prev-team">
                    ${lot.prevTeam ? `Ex-${esc(lot.prevTeam)}` : "Open Pool"}
                  </span>
                  <span class="spotlight-prev-team">Base Price: <b>${formatPurse(lot.basePrice || 2.0)}</b></span>
                </div>
                <div class="spotlight-stats-row">
                  <div class="spotlight-stat">
                    <b style="color:var(--team-primary, var(--gold))">${lot.set}</b>
                    <span>Auction Set</span>
                  </div>
                  <div class="spotlight-stat">
                    <b style="color:#fff">${lot.role?.toUpperCase()}</b>
                    <span>Role</span>
                  </div>
                  <div class="spotlight-stat">
                    <b style="color:var(--win)">${lot.styles?.[0] || (lot.category === "WK" ? "Wicketkeeper" : "Match Winner")}</b>
                    <span>Playstyle</span>
                  </div>
                  <div class="spotlight-stat">
                    <b style="color:var(--team-accent, #fff)">${lot.overseas ? "Overseas" : "Indian National"}</b>
                    <span>Category</span>
                  </div>
                </div>
              </div>
            </div>

            <!-- User Bidding Controls -->
            <div class="bidding-controls">
              ${isSpectator ? `<p class="muted" style="text-align:center;font-size:13px;">👁️ You are watching this auction as a spectator.</p>` : isSold || isUnsold ? `
                <div class="row" style="justify-content:center;gap:12px;align-items:center;">
                  ${!isMp || isHost ? `<button class="paddle-btn-primary" data-action="auc-next-lot">${icon("skip-forward")} Next Player</button>` : ''}
                  <button class="btn ghost" data-action="auc-squad-view">${icon("users-three")} View Squad</button>
                  <span class="muted" style="font-size:12px;">⏱️ Auto-advancing to next player in 2s...</span>
                </div>
              ` : `
                ${!cannotBid && lot.overseas && overseasCount===maxOverseas-1 ? '<p class="muted" style="font-size:12px">This is your final overseas slot.</p>' : ''}

                <button class="paddle-btn-primary" data-action="auc-bid" aria-describedby="auc-bid-reason" ${cannotBid ? "disabled" : ""}>
                  ${icon("gavel")} RAISE PADDLE · ${formatPurse(nextBid)}
                </button>
                <p class="muted" id="auc-bid-reason" role="status" style="font-size:12px;margin:4px 0" ${bidHint?'':'hidden'}>${esc(bidHint)}</p>

                <div class="quick-increments-row">
                  ${[.2,.5,1].map(inc=>{const amount=getQuickBid(curBid,lot.basePrice,!!leadingTeam,inc);return `<button class="quick-inc-btn" data-action="auc-quick-bid" data-inc="${inc}" ${cannotBid||user.purse-amount<minReserve?'disabled':''}>Bid ${formatPurse(amount)}</button>`;}).join('')}
                  <button class="quick-inc-btn" data-action="auc-pass" style="color:var(--hot2)">Pass</button>
                </div>

                <!-- Rich Interactive Auto-Bid Controls -->
                <div class="autobid-container" id="auc-autobid-panel">
                  ${session.autoBidMax != null ? `
                    <div class="row between" style="align-items:center;">
                      <span class="autobid-active-pill">
                        🤖 Auto-Bid Active: Up to ₹${session.autoBidMax.toFixed(2)} Cr
                      </span>
                      <button type="button" class="btn ghost small" data-action="auc-cancel-autobid" style="color:var(--hot2);font-size:11px;padding:3px 8px;">✕ Cancel</button>
                    </div>
                  ` : `
                    <div class="row between" style="align-items:center;flex-wrap:wrap;gap:6px;">
                      <span class="muted" style="font-size:12px;font-weight:600;">🤖 Auto-Bid Ceiling:</span>
                      <div class="row" style="gap:6px;align-items:center;">
                        <input type="number" id="auc-autobid-input" step="0.5" min="${nextBid}" max="${user.purse}" placeholder="₹ Cr"
                          style="width:80px;padding:5px 8px;background:var(--panel);border:1px solid var(--line);color:#fff;border-radius:6px;font-size:12px;"
                          onkeydown="if(event.key==='Enter') document.querySelector('[data-action=auc-set-autobid-btn]').click();" />
                        <button type="button" class="btn small" data-action="auc-set-autobid-btn" style="padding:4px 8px;font-size:11px;">Set</button>
                      </div>
                    </div>
                    <div class="autobid-presets-row" style="margin-top:2px;">
                      <button type="button" class="autobid-preset-btn" data-action="auc-preset-autobid" data-val="${(curBid + 2).toFixed(2)}">+₹2 Cr</button>
                      <button type="button" class="autobid-preset-btn" data-action="auc-preset-autobid" data-val="${(curBid + 5).toFixed(2)}">+₹5 Cr</button>
                      <button type="button" class="autobid-preset-btn" data-action="auc-preset-autobid" data-val="10.00">Max ₹10 Cr</button>
                      <button type="button" class="autobid-preset-btn" data-action="auc-preset-autobid" data-val="15.00">Max ₹15 Cr</button>
                    </div>
                  `}
                </div>
              `}
            </div>
          </div>

          <!-- Bidding History & Live Chat Sidebar -->
          <div class="stage-sidebar">
            <!-- Feed Box -->
            <div class="feed-box">
              <div class="feed-header">
                <span>Auction Live Feed</span>
                <span class="badge ok">${isMp ? `ROOM ${mpRoom.code}` : session.speed.toUpperCase()}</span>
              </div>
              <div class="feed-list" id="auc-feed-list">
                ${renderAuctionFeed()}
              </div>
            </div>

            ${isMp ? `
              <!-- Multiplayer In-Auction Chat -->
              <div class="feed-box" style="padding:12px;">
                <div class="row between" style="align-items:center;border-bottom:1px solid var(--line);padding-bottom:6px;">
                  <span style="font-size:13px;font-weight:700;">Room Chat</span>
                  <span class="badge star" style="font-size:10px;">${mpRoom.players.length} online</span>
                </div>
                <div id="mp-room-chat-list" style="max-height:150px;overflow-y:auto;display:flex;flex-direction:column;gap:4px;margin-top:6px;">
                  ${mpRoom.chat.slice(-12).map(m => `
                    <div class="feed-item chat-bubble" style="display:flex;flex-direction:column;align-items:flex-start;gap:2px;padding:4px 8px;font-size:12px;">
                      <div class="row between" style="width:100%;font-size:11px;">
                        <span style="font-weight:700;color:${m.team ? "var(--gold)" : "var(--dim)"}">${m.team ? `[${m.team}] ` : ""}${esc(m.sender)}</span>
                        <span class="muted" style="font-size:10px;">${m.time || ""}</span>
                      </div>
                      <span style="font-size:12px;word-break:break-word;">${esc(m.text)}</span>
                    </div>
                  `).join("")}
                </div>
                <div class="row" style="gap:4px;margin-top:6px;flex-wrap:wrap;">
                  ${["🔥 Steal!", "💸 Overpaid!", "⚡ All-In", "👏"].map(r => `<button class="chip" style="font-size:11px;padding:3px 7px;" data-action="auc-quick-react" data-react="${esc(r)}">${r}</button>`).join("")}
                </div>
                <div class="row" style="gap:6px;margin-top:6px;">
                  <input type="text" id="mp-chat-input" placeholder="Chat..."
                    style="flex:1;padding:6px 8px;background:var(--panel);border:1px solid var(--line);color:#fff;border-radius:6px;font-size:12px;"
                    onkeydown="if(event.key==='Enter') document.querySelector('[data-action=auc-send-chat]').click();" />
                  <button class="btn primary small" data-action="auc-send-chat">Send</button>
                </div>
              </div>
            ` : ""}

            <!-- Mini User Status Card -->
            <div class="podium-box" style="padding:16px;">
              <div class="row between">
                <span class="muted" style="font-size:13px">${user.name}</span>
                <span class="badge star">${user.ab}</span>
              </div>
              <div class="row between" style="margin-top:8px">
                <span>Purse Remaining:</span>
                <b id="auc-user-purse" style="color:var(--gold);font-size:16px">${formatPurse(user.purse)}</b>
              </div>
              <div class="row between" style="margin-top:4px">
                <span>Squad Count:</span>
                <b>${user.squad.length} / 25 players</b>
              </div>
              <div class="row between" style="margin-top:4px">
                <span>Overseas Count:</span>
                <b>${user.squad.filter(p => p.overseas).length} / ${maxOverseas} squad max · 4 in XII</b>
              </div>
            </div>
          </div>
        </div>
      `;
    },

    // 5. Squad & Playing XI Assembly
    squad() {
      const user = userFranchise();
      const xiCandidates = buildPlayingXI(session.userTeam);
      const xi = session.playingXI || xiCandidates || [];
      const problems=lineupIssues(xi,user.squad,data.cards);

      const overseasXI = xi.map(k => card(k)).filter(c => c && c.overseas).length;

      return `
        <div class="auction-hub">
          <div class="row between">
            <div>
              <h1>${esc(user.name)} Assembled Squad</h1>
              ${problems.length?`<p role="status">${problems.map(esc).join(" ")} <button class="btn ghost" data-action="tools-planner">Open squad planner</button></p>`:""}
              <p class="muted">Total Players: <b>${user.squad.length}</b> · Remaining Purse: <b style="color:var(--gold)">${formatPurse(user.purse)}</b> · Overseas in XI: <b style="color:${overseasXI > 4 ? "var(--hot2)" : "var(--win)"}">${overseasXI} / 4</b></p>
            </div>
            <div class="row" style="gap:10px">
              <button class="btn primary big" data-action="auc-play-tournament">${icon("trophy")} Play IPL Tournament</button>
              <button class="btn ghost" data-action="auc-start-room">${icon("gavel")} Auction Room</button>
              <button class="btn ghost" data-action="auc-hub">Hub</button>
            </div>
          </div>

          <!-- Playing XI Banner -->
          <div class="podium-box">
            <div class="row between">
              <h3>Matchday Playing XI & Impact Player (12 Players)</h3>
              <span class="badge ${overseasXI <= 4 ? "ok" : "uncapped"}">${overseasXI} / 4 Overseas</span>
            </div>
            <div class="stack" style="gap:8px;margin-top:10px">
              ${xi.map((key, i) => {
                const c = card(key);
                if (!c) return "";
                return `
                  <div class="result-row" style="padding:10px 14px;">
                    <span class="row" style="gap:12px;align-items:center;">
                      <b style="color:var(--gold);width:24px">${i + 1}</b>
                      <b>${esc(c.name)}</b>
                      <span class="muted">${c.role} · ${c.overseas ? "✈️ Overseas" : "🇮🇳 India"}</span>
                    </span>
                    <span class="row" style="gap:12px;align-items:center;">
                      ${renderRatingBadge(c.overall)}
                    </span>
                  </div>
                `;
              }).join("")}
            </div>
          </div>

          <!-- Complete Auction Purchases Table -->
          <div class="stack" style="gap:12px">
            <h2>Complete Squad Roster (${user.squad.length} Players)</h2>
            <div style="overflow-x:auto">
              <table class="franchise-leaderboard-table">
                <thead>
                  <tr>
                    <th>Player</th>
                    <th>Role</th>
                    <th>Type</th>
                    <th>Acquisition</th>
                    <th>Cost</th>
                    <th>Rating</th>
                  </tr>
                </thead>
                <tbody>
                  ${user.squad.map(p => `
                    <tr>
                      <td><b>${esc(p.name)}</b></td>
                      <td>${p.role}</td>
                      <td>${p.overseas ? "✈️ Overseas" : "🇮🇳 India"}</td>
                      <td><span class="retention-pill ${p.retention ? "star" : ""}">${p.retention ? "Retention" : "Auction Buy"}</span></td>
                      <td><b style="color:var(--gold)">${formatPurse(p.price)}</b></td>
                      <td>${renderRatingBadge(p.overall)}</td>
                    </tr>
                  `).join("")}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      `;
    },

    // 6. Post-Auction Summary & Records
    summary() {
      const topBuys = [...session.soldList].sort((a, b) => b.price - a.price).slice(0, 10);
      const {bestValue,topSquad,efficiency}=auctionAnalytics(session.franchises,data.cards,session.soldList);
      const isMp = session.multiplayer?.active;
      const isHost = !isMp || session.multiplayer.room?.players?.find(p => p.id === session.multiplayer.playerId)?.isHost;
      const hasUnsold = (session.unsoldList?.length || 0) > 0;
      return `
        <div class="auction-hub">
          <div class="auction-hero">
            <span class="auction-badge">${icon("trophy")} Auction Complete</span>
            <h1>The Hammer Has Fallen!</h1>
            <p>The auction has concluded with ${Object.keys(session.franchises).length} franchises. Review squads and select a legal playing XII before the tournament.</p>
            <div class="row" style="gap:12px;flex-wrap:wrap;">
              <button class="btn primary big" data-action="auc-squad-view">${icon("users-three")} Manage Squad & Play Season</button>
              <button class="btn ghost" data-action="auc-trade-window">🔄 Trade Window</button>
              ${isMp ? `<button class="btn ghost" data-action="auc-launch-mp-league">${icon("trophy")} Launch Multiplayer League</button>` : ""}
              ${hasUnsold && isHost ? `<button class="btn ghost" data-action="auc-accelerated-round">⚡ Accelerated Round (${session.unsoldList.length} Unsold)</button>` : ""}
              <button class="btn ghost" data-action="auc-hub">${icon("house")} Auction Hub</button>
            </div>
          </div>
          ${topBuys.length ? `
            <div class="kpis">
              <div class="kpi"><b>${esc(topBuys[0].name)}</b><span>Most Expensive (${formatPurse(topBuys[0].price)})</span></div>
              ${bestValue ? `<div class="kpi"><b>${esc(bestValue.name)}</b><span>Biggest Steal (${formatPurse(bestValue.peerAverage-bestValue.price)} below comparable buys)</span></div>` : ""}
              ${topSquad ? `<div class="kpi"><b>${esc(topSquad.name)}</b><span>Strongest Legal XII (${topSquad.avg.toFixed(1)} Avg OVR)</span></div>` : ""}
              ${efficiency ? `<div class="kpi"><b>${esc(efficiency.name)}</b><span>Purse Efficiency (${efficiency.score.toFixed(1)} pts/Cr)</span></div>` : ''}
            </div>
          ` : ""}

          <p class="muted">Steal: savings against at least three same-role buys within three rating points. Strongest XII: highest average rated legal lineup. Efficiency: total squad rating points per Cr of actual contracts, including retentions; unrated squads are excluded.</p>
          <div class="stack" style="gap:14px">
            <h2>Top Buys of the Auction</h2>
            <div class="stack" style="gap:8px">
              ${topBuys.map((b, i) => `
                <div class="result-row" style="padding:12px 16px;">
                  <span class="row" style="gap:12px;align-items:center;">
                    <span class="badge ${i < 3 ? "star" : ""}">${i + 1}</span>
                    <b>${esc(b.name)}</b>
                    <span class="muted">${session.franchises[b.team]?.name || b.team}</span>
                  </span>
                  <span class="row" style="gap:14px;align-items:center;">
                    ${renderRatingBadge(b.overall)}
                    <b style="color:var(--gold);font-size:18px">${formatPurse(b.price)}</b>
                  </span>
                </div>
              `).join("")}
            </div>
          </div>
        </div>
      `;
    }
  };

  if (typeof window !== "undefined") {
    window._aucSetAiEnabled = val => { session.aiEnabled = !!val; save(); };
  }
  if (typeof document !== "undefined") {
    document.addEventListener("auc-autobid-input", e => {
      actions["auc-auto-bid"]({ value: e.detail });
    });

    // Mobile App Switch & Sleep Resilience: Auto-reconnect on visibility and focus
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "visible" && session.multiplayer?.active && session.multiplayer?.code) {
        actions['auc-resume-room']();
      }
    });

    if (typeof window !== "undefined") {
      window.addEventListener("focus", () => {
        if (session.multiplayer?.active && session.multiplayer?.code) {
          actions['auc-resume-room']();
        }
      });
    }
  }

  const features=createAuctionFeatures({getSession:()=>session,userFranchise,data,esc,openSheet,closeSheet,save,render:parentRender,appState,notify:showToast,seasonResult:ctx.seasonResult});
  Object.assign(actions,features.actions);
  if(session.multiplayer?.active && session.multiplayer.sessionToken) setTimeout(()=>actions['auc-resume-room'](),0);

  // Watch URL hash for direct invite link on startup
  checkUrlInvite();

  return {
    get teamCode() { return userFranchise()?.code || session.userTeam; },
    screen() {
      if(session.phase==='recovery')return `<section class="stack"><h1>Saved auction needs recovery</h1><p>Your original save is preserved. It is damaged or uses an incompatible catalog. Download it for recovery, or choose a format to start a new auction.</p><a class="btn" download="powerplay-auction-recovery.json" href="data:application/json;charset=utf-8,${encodeURIComponent(auctionSaveRecovery)}">Download saved auction</a><button class="btn primary" data-action="auc-mode-screen">Choose 2026 auction format</button></section>`;
      if(session.phase==='retired')return `<section class="stack"><h1>This auction format has been retired</h1><p>Your saved auction is preserved on this browser. Choose a supported 2026 format to start a new auction.</p><button class="btn primary" data-action="auc-mode-screen">Choose 2026 auction format</button></section>`;
      applyTeamTheme(userFranchise()?.code || session.userTeam);
      if (typeof window !== "undefined") {
    window._aucSetAiEnabled = val => { session.aiEnabled = !!val; save(); };
  }
  if (typeof document !== "undefined") {
        document.body.classList.add("in-auction");
        const dockEl = document.querySelector(".dock");
        if (dockEl) {
          dockEl.style.setProperty("display", "none", "important");
          dockEl.classList.add("auction-hidden");
        }
      }
      if (session.multiplayer?.active && session.phase === 'mp-lobby' && session.multiplayer.room?.lobbyDeadline) {
        if (!window._mpLobbyTick) {
          window._mpLobbyTick = setInterval(() => {
            const el = document.getElementById('mp-lobby-countdown');
            const rm = session.multiplayer?.room;
            if (!el || !rm || session.phase !== 'mp-lobby' || !rm.lobbyDeadline) {
              clearInterval(window._mpLobbyTick); window._mpLobbyTick = null; return;
            }
            const s = Math.max(0, Math.ceil((rm.lobbyDeadline * 1000 + (session.clockOffset || 0) - Date.now()) / 1000));
            el.textContent = `${Math.floor(s/60)}:${String(s%60).padStart(2,'0')}`;
            const box = document.getElementById('mp-lobby-countdown-box');
            if (box) {
              const urgent = s < 60;
              box.style.background = urgent ? 'rgba(239,68,68,0.12)' : 'rgba(255,215,106,0.08)';
              box.style.borderColor = urgent ? 'rgba(239,68,68,0.55)' : 'rgba(255,215,106,0.35)';
              el.style.color = urgent ? 'var(--hot2)' : 'var(--gold)';
            }
          }, 1000);
        }
      }
      if(!session.multiplayer?.active && session.phase==='room' && !bidCountdownInterval && !autoAdvanceTimer && currentLot()) {
        setTimeout(()=>{if(!session.multiplayer?.active && session.phase==='room' && !bidCountdownInterval && !autoAdvanceTimer && currentLot())resumeSoloClock();},0);
      }
      const view=(bidPending?'<p class="muted" role="status">Checking your last action…</p>':'')+(auctionStorageWarning?'<p class="chip warn" role="alert" style="white-space:normal">Browser storage is unavailable. Keep this tab open; your private session or solo auction may not survive closing it.</p>':'') + features.toolbar() + (screens[session.phase] ? screens[session.phase]() : screens.hub());
      return session.multiplayer?.active && session.multiplayer.room ? `<fieldset style="border:0;padding:0;margin:0;min-width:0" ${bidPending || (session.connectionStatus && session.connectionStatus!=='Connected') ? 'disabled aria-busy="true"' : ''}>${view}</fieldset>` : view;
    },
    actions,
    get where() {
      return session.phase === "room" ? "IPL Auction · Live Room" :
             session.phase === "mp-lobby" ? `IPL Auction · Room ${session.multiplayer?.code || ""}` :
             session.phase === "mp-hub" ? "IPL Auction · Multiplayer" :
             session.phase === "squad" ? "IPL Auction · Squad" :
             session.phase === "mode" ? "IPL Auction · Select Mode" :
             session.phase === "summary" ? "IPL Auction · Records" :
             "IPL Auction 2026";
    }
  };
}
