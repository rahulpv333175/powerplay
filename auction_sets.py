"""Canonical set classification and ordering shared with the browser definition."""
import json,re
from pathlib import Path

text=(Path(__file__).parent/'app/auction-sets.mjs').read_text(encoding='utf8')
SETS=json.JSONDecoder().raw_decode(text.split('export const AUCTION_SET_DEFINITIONS = ',1)[1])[0]
ORDER={s['id']:i for i,s in enumerate(SETS)}

def set_id(player,card=None,mode=""):
 card=card or {};supplied=str(player.get('set') or player.get('category') or '').strip()
 if supplied.lower() in ('acc','accelerated'):return 'ACC'
 if supplied.upper() in ('M1','M2'):return supplied.upper()
 if mode in ('mega_2026','full_2026','mega','full') and card.get('marqueeSet'):return card['marqueeSet']
 role=player.get('role') or card.get('role')
 if player.get('isWK') or card.get('wk'):base='WK1'
 elif role=='all-rounder':base='AL1'
 elif role=='batter':base='BA1'
 elif role=='bowler':base='SP1' if card.get('kind')=='spin' or re.search('spin|orthodox|break',card.get('type') or card.get('style') or '',re.I) or supplied.upper() in ('SP1','USP1') else 'FA1'
 else:return supplied if supplied in ORDER else 'OTHER'
 uncapped=player.get('uncapped')
 if uncapped is None:uncapped=card.get('uncapped')
 if uncapped is None:uncapped=supplied.startswith('U')
 return ('U' if uncapped else '')+base

def set_cards(cards,seeds=()):
 by_id={}
 for c in cards.values():
  if c.get('kind') and (c['id'] not in by_id or (c.get('bowl_balls') or 0)>(by_id[c['id']].get('bowl_balls') or 0)):by_id[c['id']]=c
 marquees={(cards.get(p['key']) or {'id':p['key'].split(':')[0]})['id']:p['category'] for p in seeds if p.get('category') in ('M1','M2')}
 return {k:c|{'marqueeSet':marquees.get(c['id']),'kind':by_id.get(c['id'],c).get('kind'),'type':by_id.get(c['id'],c).get('type')} for k,c in cards.items()}

def prepare_pool(pool,cards,start=0,mode=""):
 pending=[p|{'set':set_id(p,cards.get(p['key']),mode),'category':set_id(p,cards.get(p['key']),mode)} for p in pool[start:]]
 return pool[:start]+sorted(pending,key=lambda p:ORDER[p['set']])
