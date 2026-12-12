"""Persistent 12-player Draft & League Multiplayer Service (backing app/online.js)."""
import copy
import zlib
import json
import random
import secrets
import shutil
import sqlite3
import subprocess
import threading
import time
from pathlib import Path
from db_store import open_online_store, DB_ERRORS, catalog_compatible
from online_rules import open_slots,legal_lineup,positions,is_bowler,auction_lineup,preferred_slot

ROOT = Path(__file__).resolve().parent
DRAFT_SECONDS = 120
MODES = {
    "h2h": {"name": "Head to head", "min": 2, "max": 2},
    "mini": {"name": "Mini league", "min": 2, "max": 4},
    "league": {"name": "Full league", "min": 2, "max": 10},
}


class OnlineError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


class OnlineService:
    def __init__(self, db_path):
        self.db_path = str(db_path)
        self.lock = threading.RLock()
        self.store, self.storage_backend = open_online_store(db_path)

        sim_data = json.loads((ROOT / "sim" / "data.json").read_text(encoding="utf-8"))
        self.cards = sim_data["cards"]
        self.match_context = {key: sim_data[key] for key in ('base','venues','levels','simulation','h2h')}
        self.venues = list(sim_data["venues"].keys())
        self.ai_teams = sim_data.get("teams", {})
        self.packs = self._build_packs()

        self.sessions, loaded_rooms = self.store.load_all()
        self._saved_sessions = {token: json.dumps(s, allow_nan=False) for token, s in self.sessions.items()}
        self.rooms = {}
        self._saved_rooms = {}
        self.conds = {}
        for r in loaded_rooms:
            if not catalog_compatible(r,self.cards):self.store.recovery_rooms.add(r['code']);continue
            self.rooms[r["code"]] = r
            self._saved_rooms[r["code"]] = json.dumps(r, allow_nan=False)
            self.conds[r["code"]] = threading.Condition(threading.RLock())

    def start(self):
        self.stop = threading.Event()
        def loop():
            while not self.stop.wait(1):
                for room in list(self.rooms.values()):
                    try:
                        if room['phase']=='draft':
                            self.tick(room)
                        elif room['phase'] in ('season','done') and room.get('matches'):
                            self._cool_history(room)
                    except (DB_ERRORS + (OnlineError,)):continue
        self.worker = threading.Thread(target=loop, daemon=True, name='draft-clock')
        self.worker.start()

    def close(self):
        if hasattr(self, 'stop'):
            self.stop.set()
            self.worker.join(timeout=3)
        self.store.close()

    def tick(self, r, now=None):
        with self.conds[r['code']]:
            if r.get('closed') or r['phase'] != 'draft' or r.get('draft', {}).get('error'):return
            now = time.time() if now is None else now
            if r['draft'].get('deadline') is None:
                r['draft']['deadline'] = now + DRAFT_SECONDS
                self._save_room(r)
                return
            if now < r['draft']['deadline']:return
            self.refresh_draft_offer(r)
            if r['draft'].get('error'):return
            player = next(p for p in r['players'] if p['id'] == r['draft']['turn'])
            self._ai_draft_pick(r, player)
            self._advance_draft(r)
            self._save_room(r)
            return True

    @property
    def db(self):
        return getattr(self.store, "db", None)

    def _build_packs(self):
        out = {}
        for key, c in self.cards.items():
            if not c.get("team") or not c.get("season") or c.get("overall") is None or (c.get("balls", 0) < 30 and c.get("bowl_balls", 0) < 24):
                continue
            canonical = f"{c['id']}:{c['season']}"
            if key != canonical and self.cards.get(canonical, {}).get("team") == c["team"]:continue
            pid = f"{c['team']}|{c['season']}"
            if pid not in out:
                out[pid] = {"id": pid, "team": c["team"], "season": c["season"], "cards": []}
            out[pid]["cards"].append({"key": key, **c})
        for p in out.values():
            p["cards"].sort(key=lambda c: -(c.get("overall") or 0))
        return list(out.values())

    def _save_session(self, token):
        try:
            body = json.dumps(self.sessions[token], allow_nan=False)
            self.store.save_session(token, body)
            self._saved_sessions[token] = body
        except Exception:
            if token in self._saved_sessions:
                self.sessions[token].clear();self.sessions[token].update(json.loads(self._saved_sessions[token]))
            else:
                self.sessions.pop(token, None)
            raise

    def _cool_history(self, r):
        # Keep the live room object and its condition stable for SSE listeners.
        code = r['code']
        with self.conds[code]:
            last = max((p.get('lastSeen', 0) for p in r['players']), default=0)
            saved = self._saved_rooms.get(code)
            if isinstance(saved, str) and r.get('matches') and time.time()-max(last, r.get('updatedAt',0))>900:
                self._saved_rooms[code] = zlib.compress(saved.encode(), 1)
                r.pop('matches')

    def _warm_history(self, r):
        code = r['code']
        saved = self._saved_rooms.get(code)
        if isinstance(saved, bytes):
            body = zlib.decompress(saved).decode()
            r['matches'] = json.loads(body)['matches']
            self._saved_rooms[code] = body

    def _restore_room(self, r):
        code = r["code"]
        if code in self._saved_rooms:
            self._warm_history(r)
            r.clear();r.update(json.loads(self._saved_rooms[code]))
        else:
            self.rooms.pop(code, None);self.conds.pop(code, None)

    def _save_room(self, r, extra=(), session_updates=None, private=False):
        rooms = [r, *extra]
        try:
            for room in rooms:
                self._warm_history(room)
                room.setdefault('publicVersion', room.get('version', 0))
                room['version'] = room.get('version', 0) + 1
                if not private:room['publicVersion'] = room['version']
            bodies = {room["code"]: json.dumps(room, allow_nan=False, separators=(",", ":")) for room in rooms}
            sessions = {token: json.dumps(s, allow_nan=False) for token, s in (session_updates or {}).items()}
            self.store.save_batch(bodies,sessions)
            self._saved_rooms.update(bodies);self._saved_sessions.update(sessions)
            self.sessions.update(session_updates or {})
        except Exception:
            for room in rooms:self._restore_room(room)
            raise
        for room in rooms:
            cond = self.conds.get(room["code"])
            if cond:
                with cond:cond.notify_all()

    def _session(self, token):
        s = self.sessions.get(token)
        if not s:
            raise OnlineError("Your session has ended.", 401)
        return s

    def _room(self, code):
        r = self.rooms.get(str(code).upper().strip())
        if not r and str(code).upper().strip() in getattr(self.store, 'recovery_rooms', set()):
            raise OnlineError('This saved room needs recovery. Its original data is preserved; ask the server owner to restore its backup.', 409)
        if not r:
            raise OnlineError("Room not found.", 404)
        return r

    def _player(self, r, token):
        s = self._session(token)
        p = next((x for x in r["players"] if x["id"] == s["id"]), None)
        if not p:
            raise OnlineError("You are not in this room.", 403)
        self._warm_history(r)
        p["lastSeen"] = time.time()
        return p, s

    def recover_host(self, r, pid):
        host = next((p for p in r['players'] if p['id'] == r.get('host')), None)
        player = next((p for p in r['players'] if p['id'] == pid), None)
        now = time.time()
        if (r['phase'] in ('lobby', 'draft', 'lineup') and player and host and host['id'] != pid
                and now - host.get('lastSeen', 0) >= 40 and now - player.get('lastSeen', 0) < 40):
            r['host'] = pid
            self._save_room(r)
            return True
        return False

    def create_session(self, body):
        name = str(body.get("name") or "Player").strip()[:18] or "Player"
        club = body.get("club")
        token = secrets.token_urlsafe(24)
        pid = secrets.token_hex(8)
        self.sessions[token] = {
            "id": pid,
            "name": name,
            "club": club,
            "solo": None,
            "recent": [],
            "friends": {},
        }
        self._save_session(token)
        return {"token": token, "name": name}

    def profile(self, body):
        token = body.get("token")
        s = self._session(token)
        if body.get("club"):
            s["club"] = body["club"]
        if body.get("solo"):
            s["solo"] = body["solo"]
        if body.get("club") or body.get("solo"):
            self._save_session(token)
        recent = list(s.get("recent", []))
        rooms_done = len(recent)
        titles = sum(1 for x in recent if x.get("champion"))
        won = sum(x.get("won", 0) for x in recent)
        lost = sum(x.get("lost", 0) for x in recent)
        friends = list(s.get("friends", {}).values())
        return {
            "accounts": True,
            "name": s["name"],
            "club": s.get("club"),
            "rooms": rooms_done,
            "titles": titles,
            "won": won,
            "lost": lost,
            "friends": friends,
            "recent": recent[:10],
            "solo": s.get("solo"),
        }

    def my_rooms(self, body):
        s = self._session(body.get("token"))
        pid = s["id"]
        out = []
        for r in sorted(self.rooms.values(), key=lambda x: -x.get("updatedAt", 0)):
            me = next((p for p in r["players"] if p["id"] == pid), None)
            if not me or r.get("closed"):
                continue
            others = [p["name"] for p in r["players"] if p["id"] != pid]
            steps = r.get('seasonSteps')
            season = steps[min(me.get('seasonStep',0), len(steps)-1)] if steps else r.get('season') or {}
            out.append({
                "code": r["code"],
                "mode": r["mode"],
                "modeName": MODES[r["mode"]]["name"],
                "phase": ('done' if season['done'] else 'season') if season and r['phase'] in ('season', 'done') else r['phase'],
                "with": others,
                "turn": r["phase"] == "draft" and r["draft"]["turn"] == pid,
                "ready": me.get("ready", False),
                "stage": (season.get("upcoming") or {}).get("stage"),
                "won": season.get("champion") == me.get("team"),
            })
        return {"rooms": out}

    def _new_player(self, s, idx):
        club = s.get("club") or {}
        team = (club.get("team") or f"{s['name']} XI")[:24]
        return {
            "id": s["id"],
            "name": s["name"],
            "team": team,
            "kit": {"a": club.get("a"), "b": club.get("b"), "emblem": club.get("emblem")} if club.get("a") else None,
            "venue": self.venues[idx % len(self.venues)],
            "slots": [None] * 12,
            "away": None,
            "picks": [],
            "rerolls": 3,
            "ready": False,
            "toss": {"home": None, "away": None},
            "bowl": {},
            "bowlVs": {},
            "lastSeen": time.time(),
        }

    def create_room(self, body):
        s = self._session(body.get("token"))
        mode = body.get("mode", "h2h")
        if mode not in MODES:
            raise OnlineError("Invalid game mode.")
        with self.lock:
            r = self._new_room(s, mode)
            self.conds[r["code"]] = threading.Condition(threading.RLock())
            self.rooms[r["code"]] = r
            self._save_room(r)
        return {"code": r["code"]}

    def create_room_from_auction(self, body, auctions, auction_token):
        s = self._session(body.get("token"))
        auction = auctions._room(body.get("auctionCode"))
        with auction['cond']:
            manager = auctions._member(auction, auction_token)
            if manager.get('spectator') or manager['team'] not in auction['franchises']:
                raise OnlineError('Only participating auction managers can enter the league.',403)
            r = next((r for r in self.rooms.values() if r.get('auctionCode') == auction['code']),None)
            if r is None:
                if manager['id'] != auction['hostId']:raise OnlineError('Only the auction host can launch the league.',403)
                if auction['phase'] not in ('summary','squad'):raise OnlineError('Complete the auction before launching the league.')
                managers=[p for p in auction['players'] if not p.get('spectator') and p['team'] in auction['franchises']]
                if len(managers)<2:raise OnlineError('At least two auction managers are required for a multiplayer league.')
                franchises=copy.deepcopy(auction['franchises'])
                if not auction.get('aiEnabled',True):franchises={k:f for k,f in franchises.items() if any(p['team']==k for p in managers)}
                if any(p['key'] not in auctions.catalog.cards for f in franchises.values() for p in f['squad']):raise OnlineError('Some auction player records are missing from this dataset. Restore the matching dataset before launching.')
                cards={p['key']:dict(auctions.catalog.cards[p['key']],**auction.get('ratingSnapshot',{}).get(p['key'],{}),overseas=p.get('overseas',False),wk=bool(auctions.catalog.cards[p['key']].get('wk') or p.get('isWK') or p.get('category')=='WK')) for f in franchises.values() for p in f['squad']}
                teams={k:auction_lineup(f['squad'],cards) for k,f in franchises.items()}
                missing=[k for k,line in teams.items() if not line]
                if missing:raise OnlineError('Complete a legal playing XII before launching: '+', '.join(missing))
                with self.lock:
                    r=self._new_room(s,'league')
                    r.update(auctionCode=auction['code'],auctionFranchises=franchises,auctionCards=cards,auctionTeams=teams,auctionRules={k:auction.get(k) for k in ('purseCap','maxOverseas','aiEnabled','mode')},phase='lineup',players=[])
                    for i,ap in enumerate(managers):
                        player=self._new_player(dict(id=ap['id'],name=ap['name']),i)
                        player.update(team=ap['team'],auctionId=ap['id'],slots=teams[ap['team']],picks=[p['key'] for p in franchises[ap['team']]['squad']])
                        r['players'].append(player)
                    r['host']=auction['hostId']
                    self.conds[r['code']]=threading.Condition(threading.RLock())
                    self.rooms[r['code']]=r
            with self.conds[r['code']]:
                p=next((p for p in r['players'] if p.get('auctionId')==manager['id']),None)
                if p is None:raise OnlineError('This manager is not eligible for this league.',403)
                if any(q['id']==s['id'] and q is not p for q in r['players']):raise OnlineError('This profile already owns another franchise.',403)
                if r['host']==p['id']:r['host']=s['id']
                p['id']=s['id'];p['lastSeen']=time.time()
                self._save_room(r)
                if auction.get('leagueCode')!=r['code']:
                    auction['leagueCode']=r['code'];auctions._commit(auction)
        return {"code": r["code"]}

    def _new_room(self, s, mode):
        code = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ") for _ in range(5))
        while code in self.rooms or code in getattr(self.store, 'recovery_rooms', set()):
            code = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ") for _ in range(5))
        return {
                "code": code,
                "mode": mode,
                "modeName": MODES[mode]["name"],
                "max": MODES[mode]["max"],
                "host": s["id"],
                "phase": "lobby",
                "players": [self._new_player(s, 0)],
                "chat": [],
                "trades": [],
                "draft": None,
                "season": None,
                "matches": [],
                "rematch": None,
                "closed": False,
                "by": None,
                "version": 0,
                "updatedAt": time.time(),
            }

    def join_room(self, code, body):
        s = self._session(body.get("token"))
        r = self._room(code)
        with self.conds[r["code"]]:
            if r.get("closed"):
                raise OnlineError("This room was closed.")
            existing = next((p for p in r["players"] if p["id"] == s["id"]), None)
            if existing:
                existing["lastSeen"] = time.time()
                self._save_room(r)
                return {"code": r["code"]}
            if r.get('auctionCode'):raise OnlineError('Enter this league from your completed auction using your private auction session.',403)
            if r["phase"] != "lobby":
                raise OnlineError("This draft has already started.")
            if len(r["players"]) >= r["max"]:
                raise OnlineError("This room is full.")
            p = self._new_player(s, len(r["players"]))
            # Ensure distinct default team names
            taken_teams = {q["team"] for q in r["players"]}
            if p["team"] in taken_teams:
                p["team"] = f"{p['team'][:20]} {len(r['players']) + 1}"
            r["players"].append(p)
            r["updatedAt"] = time.time()
            self._save_room(r)
        return {"code": r["code"]}

    def _deal_pack(self, r, exclude_ids=None, picker=None):
        taken={self.cards[k]['id'] for p in r['players'] for k in p['picks']}
        player=picker or next((p for p in r['players'] if p['id']==(r.get('draft') or {}).get('turn')),r['players'][0])
        def available(pack):return [c for c in pack['cards'] if c['id'] not in taken]
        def eligible(pack):return any(open_slots(c,player['slots'],self.cards) for c in available(pack))
        exclude=set(exclude_ids or [])
        large=r['mode']=='league' and len(r['players'])>=6
        current=(r.get('draft') or {}).get('pack',{}).get('id')
        candidates=[p for p in self.packs if (p['id']!=current if large else p['id'] not in exclude) and eligible(p)]
        if not candidates:candidates=[p for p in self.packs if eligible(p)]
        if not candidates:raise OnlineError('No remaining squad offers a legal pick.')
        if large:
            squad=[self.cards[k] for k in player['slots'] if k]
            late=12-len(squad)<=4
            keeper=late and not any(c.get('wk') for c in squad)
            bowlers=late and sum(is_bowler(c) for c in squad)<5
            def quality(pack):
                legal=[c for c in available(pack) if open_slots(c,player['slots'],self.cards)]
                useful=[c for c in legal if keeper and c.get('wk') or bowlers and is_bowler(c)] or legal
                top=sorted((c['overall'] for c in useful),reverse=True)[:3]
                coverage=int(keeper and any(c.get('wk') for c in legal))+int(bowlers and any(is_bowler(c) for c in legal))
                return coverage,min(3,sum(c['overall']>=75 for c in useful)),sum(top)/len(top)
            scores={p['id']:quality(p) for p in candidates}
            best=max(scores.values())[:2]
            candidates=sorted((p for p in candidates if scores[p['id']][:2]==best),key=lambda p:scores[p['id']],reverse=True)[:3]
        pack=random.choice(candidates)
        return {'id':pack['id']},[c['key'] for c in available(pack)]

    def refresh_draft_offer(self, r):
        if r['phase']!='draft':return False
        d=r['draft'];player=next(p for p in r['players'] if p['id']==d['turn'])
        if d.get('error'):return False
        taken={self.cards[k]['id'] for p in r['players'] for k in p['picks']}
        if any(k in self.cards and self.cards[k]['id'] not in taken and open_slots(self.cards[k],player['slots'],self.cards) for k in d['avail']):return False
        try:pack,avail=self._deal_pack(r,d['usedPacks'])
        except OnlineError:
            d['error']='No legal player remains for this turn. The host can close this room and start a new draft. Your existing picks are preserved.'
            self._save_room(r)
            return True
        d.update(pack=pack,avail=avail);d['usedPacks'].append(pack['id'])
        self._save_room(r)
        return True

    def _start_draft(self, r):
        ids = [p["id"] for p in r["players"]]
        random.shuffle(ids)
        pack, avail = self._deal_pack(r,picker=next(p for p in r['players'] if p['id']==ids[0]))
        r["phase"] = "draft"
        r["draft"] = {
            "round": 1,
            "rounds": 12,
            "first": ids[0],
            "order": list(ids),
            "queue": list(ids),
            "turn": ids[0],
            "pack": pack,
            "avail": avail,
            "usedPacks": [pack["id"]],
            "taken": [],
            "deadline": time.time() + DRAFT_SECONDS,
        }

    def _advance_draft(self, r):
        d = r["draft"]
        while r['phase'] == 'draft':
            d["queue"].pop(0)
            if not d["queue"]:
                if d["round"] >= d["rounds"]:
                    r["phase"] = "lineup"
                    for player in r["players"]:
                        if player.get("aiControl"):player["ready"] = True
                    return
                d["round"] += 1
                d["order"] = d["order"][1:] + d["order"][:1]
                d["queue"] = list(d["order"])
                d["taken"] = []
            d["turn"] = d["queue"][0]
            d["deadline"] = time.time() + DRAFT_SECONDS
            pack, avail = self._deal_pack(r, d["usedPacks"])
            d["pack"] = pack
            d["usedPacks"].append(pack["id"])
            d["avail"] = avail
            player = next(p for p in r['players'] if p['id'] == d['turn'])
            if not player.get('aiControl'):
                return
            self._ai_draft_pick(r, player)

    def _ai_draft_pick(self, r, player):
        d = r['draft']
        choices = [(key, open_slots(self.cards[key], player['slots'], self.cards)) for key in d['avail']]
        choices = [(key, slots) for key, slots in choices if slots]
        if not choices:
            raise OnlineError('The AI manager has no legal draft pick. The room was restored; please retry.')
        key, slots = max(choices, key=lambda item: self.cards[item[0]].get('overall') or 0)
        player['slots'][preferred_slot(self.cards[key], slots)] = key
        player['picks'].append(key)
        d['taken'].append({'key': key, 'by': player['id'], 'auto': True})

    def _sim_season(self, r, action="init", play_all=False):
        teams = []
        for p in r["players"]:
            vs_map = {}
            for opp_id, plan in (p.get("bowlVs") or {}).items():
                opp = next((q for q in r["players"] if q["id"] == opp_id), None)
                if opp:
                    vs_map[opp["team"]] = plan
            teams.append({
                "name": p["team"],
                "players": p["slots"],
                "venue": p["venue"],
                "toss": (p.get("toss") or {}).get("home"),
                "bowl": p.get("bowl") or {},
                "bowlVs": vs_map,
                "away": {
                    "players": p.get("away") or p["slots"],
                    "toss": (p.get("toss") or {}).get("away"),
                },
            })
        if r.get('auctionCode'):
            for name,players in r['auctionTeams'].items():
                if not any(t['name']==name for t in teams):teams.append(dict(name=name,players=players,venue=self.venues[len(teams)%len(self.venues)]))
        target_teams = len(teams) if r.get('auctionCode') else 2 if r["mode"] == "h2h" else (4 if r["mode"] == "mini" else max(6, len(teams) + (len(teams) % 2)))
        used_names = {t["name"] for t in teams}
        for name, players in self.ai_teams.items():
            if len(teams) >= target_teams:
                break
            if name in used_names:
                continue
            teams.append({
                "name": name,
                "players": players,
                "venue": self.venues[len(teams) % len(self.venues)],
            })
            used_names.add(name)

        payload = {
            "teams": teams,
            "seed": r.get("seasonSeed") or random.randint(1, 2**30),
            "restore": (r.get("season") or {}).get("restore"),
            "engineVersion": r.get('engineVersion',1 if r.get('season') else None),
            "action": action,
            "all": play_all,
            "cards": r.get('auctionCards',{}),
        }
        if payload['engineVersion'] in (None, 3):
            if 'seasonCards' not in r:
                catalog = self.cards | payload['cards']
                r['seasonCards'] = copy.deepcopy({key: catalog[key] for team in teams for key in team['players']})
            payload['cards'] = r['seasonCards']
            payload['context'] = self.match_context
        r["seasonSeed"] = payload["seed"]
        if shutil.which("node"):
            proc = subprocess.run(
                ["node", str(ROOT / "tools" / "online_sim.mjs")],
                input=json.dumps(payload),
                text=True,
                capture_output=True,
                check=True,
                timeout=60,
            )
            res = json.loads(proc.stdout)
            r['engineVersion'] = res['restore'].get('engineVersion',1)
        else:
            raise OnlineError('Node.js is required to simulate leagues with the full match engine.',503)
        # League totals and awards are already computed. Replays only need
        # identity/display fields, not the entire training profile per row.
        for match in res['last']:
            if match.get('engineVersion') == 3:
                for innings in match['innings']:
                    for row in innings['batting'] + innings['bowling']:
                        card = row['player']
                        row['player'] = {k:card[k] for k in ('id','key','name','full','season','kind','team') if k in card}
        if res["last"]:
            r.setdefault("matches", []).extend(res["last"])
        r["season"] = {
            "restore": res["restore"],
            "standings": res["standings"],
            "orangeCap": res["orangeCap"],
            "purpleCap": res["purpleCap"],
            "upcoming": res["upcoming"],
            "last": res["last"],
            "leagueDone": res["leagueDone"],
            "done": res["done"],
            "champion": res["champion"],
        }
        if res["done"]:
            r["phase"] = "done"
        if action == 'init':
            r['seasonSteps'] = []
            for p in r['players']:p['seasonStep'] = 0
        self._remember_season_step(r)

    def _remember_season_step(self, r):
        # Store scores once; snapshots reference the immutable match range.
        season = r['season']
        end = len(r.get('matches', []))
        snapshot = copy.deepcopy({k: v for k, v in season.items() if k not in ('restore', 'last')})
        snapshot.update(matchStart=end-len(season['last']), matchEnd=end)
        r.setdefault('seasonSteps', []).append(snapshot)

    def _player_season(self, r, p):
        steps = r.get('seasonSteps')
        if steps:
            step = min(p.get('seasonStep', 0), len(steps)-1)
            saved = steps[step]
            season = {k: v for k, v in saved.items() if k not in ('matchStart', 'matchEnd')}
            season['last'] = r.get('matches', [])[saved['matchStart']:saved['matchEnd']]
            return step, season
        # Existing rooms keep their current position; earlier scorecards stay intact.
        return 0, {k: v for k, v in r['season'].items() if k != 'restore'}

    def _next_season(self, r, p, action):
        if type(action.get('all', False)) is not bool:
            raise OnlineError('Choose whether to play one matchday or simulate results.')
        expected = action.get('expectedStep')
        if type(expected) is not int or expected < 0:
            raise OnlineError('Refresh the room before playing the next match.', 409)
        step, current = self._player_season(r, p)
        if expected > step:
            raise OnlineError('Your match progress is out of date. Reconnect to the room.', 409)
        if expected < step:
            return  # A retry or second tab must not play another matchday.
        if current['done']:
            raise OnlineError('You have finished this season.')
        if not r.get('seasonSteps'):
            self._remember_season_step(r)
        start_league_done = current['leagueDone']
        while True:
            if step + 1 == len(r['seasonSteps']):
                self._sim_season(r, action='play')
            step += 1
            p['seasonStep'] = step
            current = r['seasonSteps'][step]
            if not action.get('all') or current['done']:
                break
            if not start_league_done and current['leagueDone'] and len(current['standings']) > 2:
                break

    def _record_results(self,r,persist=True):
        if r.get("resultsRecorded"):return
        standings=r["season"]["standings"];rank={row["team"]:i+1 for i,row in enumerate(standings)}
        updates={}
        for token,session in list(self.sessions.items()):
            player=next((p for p in r["players"] if p["id"]==session["id"]),None)
            if not player:continue
            s=copy.deepcopy(session);team=player["team"];matches=[m for m in r["matches"] if team in (m["home"],m["away"])]
            won=sum(m["winner"]==team for m in matches);lost=len(matches)-won
            if any(x.get("code")==r["code"] for x in s.get("recent",[])):continue
            s.setdefault("recent",[]).insert(0,dict(code=r["code"],mode=r["mode"],when=int(time.time()*1000),team=team,won=won,lost=lost,position=rank.get(team,len(standings)),sides=len(standings),champion=r["season"]["champion"]==team,with_=[]))
            s["recent"][0]["with"]=[p["name"] for p in r["players"] if p["id"]!=player["id"]];s["recent"][0].pop("with_")
            for other in r["players"]:
                if other["id"]==player["id"]:continue
                f=s.setdefault("friends",{}).setdefault(other["id"],dict(name=other["name"],team=other["team"],won=0,lost=0,seriesWon=0,seriesLost=0,above=0,rooms=0))
                head=[m for m in matches if other["team"] in (m["home"],m["away"])];f["won"]+=sum(m["winner"]==team for m in head);f["lost"]+=sum(m["winner"]==other["team"] for m in head);f["rooms"]+=1;f["above"]+=rank.get(team,999)<rank.get(other["team"],999)
                if r["mode"]=="h2h":f["seriesWon"]+=r["season"]["champion"]==team;f["seriesLost"]+=r["season"]["champion"]==other["team"]
            updates[token]=s
        r["resultsRecorded"]=True
        if persist:self._save_room(r, session_updates=updates)
        return updates

    def _sim_season_py(self, teams, r, action, play_all):
        # Pure-Python fallback when Node is unavailable (e.g. Render Python-only container).
        state = (r.get("season") or {}).get("restore") or {
            "table": [{"team": t["name"], "played": 0, "won": 0, "lost": 0, "points": 0, "runsFor": 0, "ballsFor": 0, "runsAgainst": 0, "ballsAgainst": 0, "nrr": 0.0} for t in teams],
            "round": 0,
            "done": False,
            "champion": None,
        }
        names = [t["name"] for t in teams]
        fixtures = []
        for i in range(0, len(names), 2):
            fixtures.append({"home": names[i], "away": names[i + 1], "venue": teams[i].get("venue", self.venues[0])})
        last = []
        if action == "play" and not state["done"]:
            rounds_to_play = (5 if len(teams) == 2 else 6) - state["round"] if play_all else 1
            for _ in range(max(1, rounds_to_play)):
                state["round"] += 1
                day_matches = []
                for f in fixtures:
                    s1 = random.randint(145, 205)
                    s2 = random.randint(140, 205)
                    if s2 == s1:
                        s2 += 1
                    win = f["home"] if s1 > s2 else f["away"]
                    margin = f"{s1 - s2} runs" if win == f["home"] else f"{random.randint(2, 7)} wickets"
                    day_matches.append({
                        "stage": f"Match {state['round']}",
                        "home": f["home"],
                        "away": f["away"],
                        "venue": f["venue"],
                        "winner": win,
                        "margin": margin,
                        "innings": [
                            {"team": f["home"], "score": s1, "wickets": random.randint(3, 9), "overs": "20.0", "balls": 120, "batting": [], "bowling": []},
                            {"team": f["away"], "score": s2, "wickets": random.randint(2, 9), "overs": "19.3" if win == f["away"] else "20.0", "balls": 117 if win == f["away"] else 120, "batting": [], "bowling": []},
                        ],
                    })
                    for row in state["table"]:
                        if row["team"] == f["home"]:
                            row["played"] += 1; row["runsFor"] += s1; row["ballsFor"] += 120; row["runsAgainst"] += s2; row["ballsAgainst"] += 120
                            if win == f["home"]: row["won"] += 1; row["points"] += 2
                            else: row["lost"] += 1
                        elif row["team"] == f["away"]:
                            row["played"] += 1; row["runsFor"] += s2; row["ballsFor"] += 120; row["runsAgainst"] += s1; row["ballsAgainst"] += 120
                            if win == f["away"]: row["won"] += 1; row["points"] += 2
                            else: row["lost"] += 1
                        if row["ballsFor"] and row["ballsAgainst"]:
                            row["nrr"] = round(6 * (row["runsFor"] / row["ballsFor"] - row["runsAgainst"] / row["ballsAgainst"]), 3)
                last = day_matches
                if (len(teams) == 2 and any(row["won"] >= 3 for row in state["table"])) or state["round"] >= (5 if len(teams) == 2 else 6):
                    state["done"] = True
                    break
        standings = sorted(state["table"], key=lambda x: (-x["points"], -x["nrr"]))
        if state["done"]:
            state["champion"] = standings[0]["team"]
        return {
            "restore": state,
            "standings": standings,
            "orangeCap": [],
            "purpleCap": [],
            "upcoming": None if state["done"] else {"stage": f"Match {state['round'] + 1}", "fixtures": fixtures},
            "last": last,
            "leagueDone": state["done"],
            "done": state["done"],
            "champion": state["champion"],
        }

    def act(self, code, body, require_receipt=False):
        r = self._room(code)
        with self.conds[r["code"]]:
            try:
                request_id = body.get('requestId')
                if not isinstance(body.get('action'), dict):raise OnlineError('Choose a valid room action.')
                if require_receipt and request_id is None and (body.get('action') or {}).get('type') != 'next':
                    self._player(r, body.get('token'))
                    raise OnlineError('Reload the game before trying this action again.', 409)
                if request_id is not None:
                    if not isinstance(request_id, str) or not 1 <= len(request_id) <= 100:
                        raise OnlineError('Invalid action reference.')
                    if not isinstance(body.get('action'), dict):raise OnlineError('Choose a valid room action.')
                    try:action = json.dumps(body['action'], sort_keys=True, allow_nan=False)
                    except (TypeError, ValueError):raise OnlineError('Choose a valid room action.')
                    if body['action'].get('type') == 'leave':
                        session = self._session(body.get('token'))
                        if any(q['player'] == session['id'] and q['id'] == request_id and q['action'] == action for q in r.get('_actions', [])):
                            return {'ok': True, 'replayed': True}
                    p, _ = self._player(r, body.get('token'))
                    receipts = r.setdefault('_actions', [])
                    previous = next((q for q in receipts if q['player'] == p['id'] and q['id'] == request_id), None)
                    if previous:
                        if previous['action'] != action:raise OnlineError('Action reference already used.', 409)
                        return {'ok': True, 'replayed': True, 'room': self.view(r, p['id']), **({'code': r['rematch']} if body['action'].get('type') == 'rematch' else {})}
                    expected = body.get('expectedVersion')
                    if type(expected) is not int or not p.get('_actionVersion', 0) <= expected <= r.get('version', 0):
                        raise OnlineError('The room changed. Sync the room and try again.', 409)
                    # Old receipts can be discarded: their original version can no longer commit.
                    receipts.append({'player': p['id'], 'id': request_id, 'action': action})
                    r['_actions'] = receipts[-128:]
                    p['_actionVersion'] = r.get('version', 0) + 1
                return self._act(code, body)
            except Exception:
                self._restore_room(r)
                raise

    def _act(self, code, body):
        token = body.get("token")
        action = body.get("action") or {}
        if not isinstance(action,dict):raise OnlineError('Choose a valid room action.')
        r = self._room(code)
        cards=self.cards | r.get('auctionCards',{})
        valid_line=lambda slots:legal_lineup(slots,cards,strict_positions=not r.get('auctionCode'))
        with self.conds[r["code"]]:
            p, s = self._player(r, token)
            recovery = action.get('type') in ('close', 'leave', 'say')
            if not recovery:self.refresh_draft_offer(r)
            if not recovery and (r.get('draft') or {}).get('error'):raise OnlineError(r['draft']['error'], 409)
            timed_out = None if recovery else self.tick(r)
            if timed_out and action.get("type") in ("pick", "reroll"):
                raise OnlineError("Time expired. Your highest-rated legal player was picked automatically.")
            session_updates=None
            atype = action.get("type")
            if r.get("closed"):raise OnlineError("This room was closed.")
            if p.get("aiControl") and atype in ("pick", "reroll", "team", "venue", "toss", "swap", "bowl", "ready", "unready", "select-lineup", "propose-trade", "respond-trade"):
                raise OnlineError("Reclaim control of your team before changing it.")
            if atype == "say":
                text = str(action.get("text") or "").strip()[:200]
                if not text:
                    raise OnlineError("Empty message.")
                n = (r["chat"][-1]["n"] + 1) if r["chat"] else 1
                r["chat"].append({"n": n, "by": p["id"], "name": p["name"], "text": text})
                r["chat"] = r["chat"][-100:]
            elif atype == "close":
                if p['id']!=r['host']:raise OnlineError('Only the host can close the room.',403)
                r["closed"] = True
                r["by"] = p["name"]
            elif atype == 'takeover':
                target = next((q for q in r['players'] if q['id'] == action.get('id') and q['id'] != p['id']), None)
                if p['id'] != r['host']:
                    raise OnlineError('Only the host can authorize an AI takeover.', 403)
                if r['phase'] not in ('draft', 'lineup') or not target:
                    raise OnlineError('AI takeover is only available for another manager during the draft or lineup.')
                if time.time() - target.get('lastSeen', 0) < 40:
                    raise OnlineError('That manager is still connected. Wait until they have been away for 40 seconds.')
                if target.get("aiControl"):return {"ok": True}
                target['aiControl'] = True
                if r['phase'] == 'lineup':
                    if not valid_line(target["slots"]):raise OnlineError("Complete a legal playing XII before authorizing lineup takeover.")
                    target['ready'] = True
                    if all(q['ready'] for q in r['players']):
                        r['phase'] = 'season'
                        session_updates = self._sim_season(r, action='init')
                elif r['draft']['turn'] == target['id']:
                    self._ai_draft_pick(r, target)
                    self._advance_draft(r)
            elif atype == 'reclaim':
                if p['id'] != action.get('id') or not p.get('aiControl'):
                    raise OnlineError('Only the manager whose team is under AI control can reclaim it.', 403)
                p['aiControl'] = False
                if r["phase"] == "lineup":p["ready"] = False
            elif atype == 'kick':
                if p['id'] != r['host']:raise OnlineError('Only the host can remove a manager.',403)
                if r['phase'] != 'draft' or r.get('auctionCode'):raise OnlineError('Managers can only be removed from a player draft.')
                target = next((q for q in r['players'] if q['id'] == action.get('id') and q['id'] != p['id']), None)
                if not target:raise OnlineError('Choose another manager in this draft.')
                d = r['draft']
                current = d['turn'] == target['id']
                r['players'].remove(target)
                d['order'].remove(target['id'])
                d['taken'] = [pick for pick in d['taken'] if pick['by'] != target['id']]
                if current:self._advance_draft(r)
                elif target['id'] in d['queue']:d['queue'].remove(target['id'])
            elif atype == "leave":
                if r["phase"] != "lobby":raise OnlineError("A draft that has started must be closed rather than removing a manager.")
                if p["id"] == r["host"] and len(r["players"]) <= 1:
                    r["closed"] = True
                    r["by"] = p["name"]
                else:
                    r["players"] = [q for q in r["players"] if q["id"] != p["id"]]
                    if p["id"] == r["host"] and r["players"]:
                        r["host"] = r["players"][0]["id"]
            elif atype == "start":
                if r["phase"] != "lobby":raise OnlineError("This draft has already started.")
                if p["id"] != r["host"]:
                    raise OnlineError("Only the host can start.", 403)
                if len(r["players"]) < 2:
                    raise OnlineError("Need at least two players to start.")
                self._start_draft(r)
            elif atype == "reroll":
                if r["phase"] != "draft" or r["draft"]["turn"] != p["id"]:
                    raise OnlineError("Not your turn.")
                if p["rerolls"] <= 0:
                    raise OnlineError("No rerolls left.")
                p["rerolls"] -= 1
                pack, avail = self._deal_pack(r, r["draft"]["usedPacks"])
                r["draft"]["pack"] = pack
                r["draft"]["usedPacks"].append(pack["id"])
                r["draft"]["avail"] = avail
            elif atype == "pick":
                if r["phase"] != "draft" or r["draft"]["turn"] != p["id"]:
                    raise OnlineError("Not your turn.")
                key = action.get("key")
                try:slot = int(action.get("slot", -1))
                except (TypeError,ValueError):raise OnlineError("Choose a valid playing position.")
                if key not in r["draft"]["avail"] or not (0 <= slot < 12) or p["slots"][slot] is not None:
                    raise OnlineError("Invalid pick or slot.")
                if slot not in open_slots(self.cards[key],p['slots'],self.cards):raise OnlineError('That pick would make the playing XII illegal.')
                if any(self.cards[t]['id']==self.cards[key]['id'] for q in r['players'] for t in q['picks']):raise OnlineError('That player has already been drafted in another season.')
                p["slots"][slot] = key
                p["picks"].append(key)
                r["draft"]["taken"].append({"key": key, "by": p["id"]})
                self._advance_draft(r)
            elif atype in ("team","venue","toss","swap","bowl"):
                if r['phase']!='lineup' or p['ready']:raise OnlineError('The team sheet is locked.')
                if atype=='team':
                    if r.get('auctionCode'):raise OnlineError('Auction franchise identities are fixed.')
                    name=str(action.get('name') or '').strip()[:24]
                    if not name or any(q['id']!=p['id'] and q['team']==name for q in r['players']):raise OnlineError('Choose a distinct team name.')
                    p['team']=name
                elif atype=='venue':
                    venue=action.get('name')
                    if venue not in self.venues or any(q['id']!=p['id'] and q['venue']==venue for q in r['players']):raise OnlineError('That home ground is unavailable.')
                    p['venue']=venue
                elif atype=='toss':
                    where=action.get('where','home');call=action.get('call')
                    if where not in ('home','away') or call not in (None,'bat','bowl'):raise OnlineError('Choose a valid toss plan.')
                    p.setdefault('toss',{})[where]=call
                elif atype=='swap':
                    try:a,b=int(action.get('a',-1)),int(action.get('b',-1))
                    except (ValueError,TypeError):raise OnlineError('Choose two playing positions.')
                    away=bool(action.get('away'));arr=list((p.get('away') or p['slots']) if away else p['slots'])
                    if a==b or not(0<=a<12 and 0<=b<12) or (not r.get('auctionCode') and (b not in positions(cards[arr[a]]) or a not in positions(cards[arr[b]]))):raise OnlineError('Those players cannot exchange positions.')
                    arr[a],arr[b]=arr[b],arr[a]
                    p['away' if away else 'slots']=arr
                else:
                    key,role,vs=action.get('key'),action.get('role'),action.get('vs')
                    if vs and not any(q['id']==vs and q['id']!=p['id'] for q in r['players']):raise OnlineError('Choose an opponent in this room.')
                    if action.get('reset') and vs:p.setdefault('bowlVs',{}).pop(vs,None)
                    else:
                        if key not in p['slots'] or not is_bowler(cards[key]) or role not in (None,'off','pp','mid','death'):raise OnlineError('Choose a bowler and valid bowling phase.')
                        target=p.setdefault('bowlVs',{}).get(vs,{}) if vs else p.get('bowl',{})
                        plan=dict(target)
                        if role is None:plan.pop(key,None)
                        else:plan[key]=role
                        if sum(is_bowler(cards[k]) and plan.get(k)!='off' for k in p['slots'])<5:raise OnlineError('Keep at least five bowlers in the attack.')
                        if vs:p['bowlVs'][vs]=plan
                        else:p['bowl']=plan
            elif atype == "propose-trade":
                if r["phase"] != "lineup" or p["ready"]:
                    raise OnlineError("Unlock your team sheet before proposing a trade.")
                to_id, give_key, want_key = action.get("to"), action.get("give"), action.get("want")
                target = next((q for q in r["players"] if q["id"] == to_id and q["id"] != p["id"]), None)
                if not target:
                    raise OnlineError("Choose another manager in this room.")
                if target["ready"]:
                    raise OnlineError("That manager has already locked their team sheet.")
                if give_key not in p["slots"] or want_key not in target["slots"]:
                    raise OnlineError("Choose one player from your XI and one from theirs.")
                my_new = [want_key if k == give_key else k for k in p["slots"]]
                their_new = [give_key if k == want_key else k for k in target["slots"]]
                if not valid_line(my_new) or not valid_line(their_new):
                    raise OnlineError("That swap would make one of the playing XIIs illegal.")
                trade = {
                    "id": secrets.token_hex(4),
                    "from": p["id"],
                    "fromName": p["name"],
                    "to": target["id"],
                    "toName": target["name"],
                    "give": give_key,
                    "want": want_key,
                    "status": "pending",
                }
                duplicate = next((t for t in r.get("trades", []) if t["status"] == "pending" and all(t.get(k) == trade[k] for k in ("from", "to", "give", "want"))), None)
                if duplicate:
                    return {"ok": True}
                r.setdefault("trades", []).append(trade)
                r["trades"] = r["trades"][-20:]
            elif atype == "respond-trade":
                if r["phase"] != "lineup":
                    raise OnlineError("Trades are only allowed before the season starts.")
                trade = next((t for t in r.get("trades", []) if t["id"] == action.get("id") and t["to"] == p["id"] and t["status"] == "pending"), None)
                if not trade:
                    raise OnlineError("Trade offer not found.", 404)
                if action.get("accept"):
                    sender = next((q for q in r["players"] if q["id"] == trade["from"]), None)
                    if not sender or p["ready"] or sender["ready"]:
                        raise OnlineError("Both team sheets must be unlocked to complete the trade.")
                    if trade["give"] not in sender["slots"] or trade["want"] not in p["slots"]:
                        raise OnlineError("One of the players is no longer in the lineup.")
                    sender_new = [trade["want"] if k == trade["give"] else k for k in sender["slots"]]
                    my_new = [trade["give"] if k == trade["want"] else k for k in p["slots"]]
                    if not valid_line(sender_new) or not valid_line(my_new):
                        raise OnlineError("That swap would make one of the playing XIIs illegal.")
                    if r.get('auctionCode'):
                        a,b=r['auctionFranchises'][sender['team']],r['auctionFranchises'][p['team']]
                        give=next(x for x in a['squad'] if x['key']==trade['give']);want=next(x for x in b['squad'] if x['key']==trade['want'])
                        diff=want['price']-give['price']
                        next_a=[x for x in a['squad'] if x!=give]+[dict(want,team=a['code'])]
                        next_b=[x for x in b['squad'] if x!=want]+[dict(give,team=b['code'])]
                        if a['purse']<diff or b['purse'] < -diff or any(sum(bool(x.get('overseas')) for x in squad)>r['auctionRules'].get('maxOverseas',8) for squad in (next_a,next_b)):raise OnlineError('This trade exceeds a purse or overseas squad limit.')
                        a.update(squad=next_a,purse=round(a['purse']-diff,2));b.update(squad=next_b,purse=round(b['purse']+diff,2))
                        for f in (a,b):f['retentions']=[x for x in f['squad'] if x.get('retention')]
                    sender["slots"] = sender_new
                    p["slots"] = my_new
                    sender["picks"] = [trade["want"] if k == trade["give"] else k for k in sender["picks"]]
                    p["picks"] = [trade["give"] if k == trade["want"] else k for k in p["picks"]]
                    for q in (sender, p):
                        q.pop("away", None)
                        q['bowlVs']={}
                        q.get("bowl", {}).pop(trade["give"], None)
                        q.get("bowl", {}).pop(trade["want"], None)
                    trade["status"] = "accepted"
                    for other in r.get('trades',[]):
                        if other['id']!=trade['id'] and other['status']=='pending' and {other['give'],other['want']}&{trade['give'],trade['want']}:other['status']='expired'
                else:
                    trade["status"] = "rejected"
            elif atype == 'cancel-trade':
                trade=next((t for t in r.get('trades',[]) if t['id']==action.get('id') and t['from']==p['id'] and t['status']=='pending'),None)
                if r['phase']!='lineup' or not trade:raise OnlineError('Pending trade not found.',404)
                trade['status']='cancelled'
            elif atype == 'unready':
                if r['phase']!='lineup':raise OnlineError('The season has already started.')
                p['ready']=False
            elif atype == 'select-lineup':
                keys=action.get('keys')
                if not r.get('auctionCode') or r['phase']!='lineup' or p['ready']:raise OnlineError('Unlock your auction team sheet before selecting players.')
                if not isinstance(keys,list) or any(k not in p['picks'] for k in keys) or not valid_line(keys):raise OnlineError('Select a legal XII from your own auction squad.')
                p['slots']=keys;p['away']=None;p['bowl']={};p['bowlVs']={};r['auctionTeams'][p['team']]=keys
                for trade in r.get('trades',[]):
                    if trade['status']=='pending' and ((trade['from']==p['id'] and trade['give'] not in keys) or (trade['to']==p['id'] and trade['want'] not in keys)):trade['status']='expired'
            elif atype == "ready":
                if r["phase"]!="lineup" or not valid_line(p["slots"]):raise OnlineError("Complete a legal playing XII before becoming ready.")
                p["ready"] = True
                if all(q["ready"] for q in r["players"]):
                    for trade in r.get('trades',[]):
                        if trade['status']=='pending':trade['status']='expired'
                    r["phase"] = "season"
                    session_updates=self._sim_season(r, action="init")
            elif atype == "next":
                if r["phase"] not in ("season", "done"):
                    raise OnlineError("Season has not started.")
                self._next_season(r, p, action)
            elif atype == "rematch":
                if r["phase"] != "done":raise OnlineError("Finish this room before starting a rematch.")
                if r.get("rematch"):return {"ok": True, "code": r["rematch"]}
                new_r = self._new_room(s, r["mode"])
                new_r["players"] = [{
                            **copy.deepcopy(q),
                            "_actionVersion": 0,
                            "slots": [None] * 12,
                            "away": None,
                            "picks": [],
                            "rerolls": 3,
                            "ready": False,
                            "aiControl": False,
                            "toss": {"home": None, "away": None},
                            "bowl": {},
                            "bowlVs": {},
                        } for q in r["players"]]
                self.rooms[new_r["code"]] = new_r
                self.conds[new_r["code"]] = threading.Condition(threading.RLock())
                r["rematch"] = new_r["code"]
                self._save_room(r, extra=(new_r,))
                return {"ok": True, "code": new_r["code"]}
            else:
                raise OnlineError("Unknown action.")
            r["updatedAt"] = time.time()
            if r['phase']=='done' and not r.get('resultsRecorded'):
                with self.lock:
                    session_updates=self._record_results(r,persist=False)
                    self._save_room(r,session_updates=session_updates,private=atype=='next')
            else:self._save_room(r,session_updates=session_updates,private=atype=='next')
            return {"ok": True, "room": self.view(r, p['id'])} if atype == 'next' else {"ok": True}

    def matches(self, code, body):
        r = self._room(code)
        with self.conds[r['code']]:
            p, _ = self._player(r, body.get("token"))
            step, _ = self._player_season(r, p) if r.get('season') else (0, None)
            end = r['seasonSteps'][step]['matchEnd'] if r.get('seasonSteps') else len(r.get('matches', []))
            mine = [m for m in r.get('matches', [])[:end] if p['team'] in (m.get('home'), m.get('away'))]
            return {"matches": mine}

    def view(self, r, pid):
        self._warm_history(r)
        now = time.time()
        me = next((p for p in r["players"] if p["id"] == pid), None)
        players_view = [
            {
                "id": p["id"],
                "name": p["name"],
                "team": p["team"],
                "kit": p.get("kit"),
                "venue": p["venue"],
                "slots": p["slots"],
                "picks": p["picks"],
                "rerolls": p["rerolls"],
                "ready": p["ready"],
                "aiControl": bool(p.get('aiControl')),
                "seasonStep": p.get('seasonStep', 0),
                "online": (now - p.get("lastSeen", now)) < 40,
            }
            for p in r["players"]
        ]
        season_view = None
        season_step = 0
        if r.get("season"):
            season_step, season_view = self._player_season(r, me)
        return {
            "code": r["code"],
            "version": r.get('version',0),
            "mode": r["mode"],
            "modeName": r["modeName"],
            "max": r["max"],
            "host": r["host"],
            "you": pid,
            "phase": ('done' if season_view['done'] else 'season') if season_view and r['phase'] in ('season', 'done') else r['phase'],
            "players": players_view,
            "me": me,
            "chat": r.get("chat", []),
            "trades": r.get("trades", []),
            "draft": r.get("draft"),
            "deadline": r["draft"]["deadline"] * 1000 if r["phase"] == "draft" and r.get("draft", {}).get("deadline") else None,
            "season": season_view,
            "rematch": r.get("rematch"),
            "closed": r.get("closed", False),
            "by": r.get("by"),
            "matchday": (r['seasonSteps'][season_step]['matchEnd'] if r.get('seasonSteps') else len(r.get('matches', []))),
            "seasonStep": season_step,
            "auctionCode": r.get('auctionCode'),
            "auctionTeams": r.get('auctionTeams',{}),
            "cards": r.get('auctionCards',{}),
        }
