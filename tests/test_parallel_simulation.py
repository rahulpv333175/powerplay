"""Parallel phones consume one shared, persisted matchday at their own pace."""
import copy
import os
import sqlite3
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from online_service import OnlineService, OnlineError


class ParallelSimulation(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {'DATABASE_URL': ''})
        self.env.start()
        self.temp = tempfile.TemporaryDirectory()
        self.service = OnlineService(Path(self.temp.name) / 'online.db')

    def tearDown(self):
        self.service.store.close()
        self.temp.cleanup()
        self.env.stop()

    def room(self, count=4, mode='league', native_mode=False):
        self.ids = [self.service.create_session({'name': f'Phone {i}'}) for i in range(count)]
        self.code = self.service.create_room({'token': self.ids[0]['token'], 'mode': mode})['code']
        for identity in self.ids[1:]:
            self.service.join_room(self.code, identity)
        self.r = self.service.rooms[self.code]
        for p, (name, keys) in zip(self.r['players'], self.service.ai_teams.items()):
            p.update(team=name, slots=keys[:], picks=keys[:], ready=True)
        if not native_mode:self.r.update(auctionCode='parallel-fixture', auctionCards={}, auctionTeams={p['team']:p['slots'] for p in self.r['players']})
        self.r['seasonSeed'] = 731
        self.r['phase'] = 'season'
        self.service._sim_season(self.r)
        self.service._save_room(self.r)

    def view(self, who=0):
        return self.service.view(self.r, self.service.sessions[self.ids[who]['token']]['id'])

    def test_engine_version_survives_restart_and_preserves_cached_matches(self):
        for version in (1, 2, 3):
            with self.subTest(version=version):
                self.room()
                self.assertEqual(self.r['engineVersion'], 3, 'New seasons use the current engine')
                if version == 2:
                    self.r['engineVersion']=self.r['season']['restore']['engineVersion']=2
                if version == 1:
                    self.r.pop('engineVersion')
                    self.r['season']['restore'].pop('engineVersion', None)
                self.play()
                self.assertEqual(self.r['engineVersion'], version)
                cached = copy.deepcopy(self.r['matches'])
                self.service.store.close()
                self.service = OnlineService(Path(self.temp.name) / 'online.db')
                self.r = self.service.rooms[self.code]
                self.play()
                self.assertEqual(self.r['engineVersion'], version)
                self.assertEqual(self.r['matches'][:len(cached)], cached)
                self.assertTrue(all(m.get('engineVersion', 1) == version for m in self.r['matches']))

    def play(self, who=0, step=None, all=False):
        if step is None:
            step = self.view(who).get('seasonStep', 0)
        return self.service.act(self.code, {'token': self.ids[who]['token'], 'action': {'type': 'next', 'expectedStep': step, 'all': all}})

    def test_idle_history_wakes_once_for_parallel_readers(self):
        self.room()
        self.play()
        expected = copy.deepcopy(self.r['matches'])
        for player in self.r['players']:
            player['lastSeen'] = 0
        self.r['updatedAt'] = 0
        self.service._cool_history(self.r)
        self.assertNotIn('matches', self.r)
        self.assertTrue(self.service.my_rooms(self.ids[0])['rooms'])
        self.assertNotIn('matches', self.r)
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(self.play, (1,2,3)))
        self.assertEqual(self.r['matches'],expected)
        self.assertEqual(self.view(1)['season']['last'],expected)

    def test_ten_parallel_phones_generate_only_one_matchday(self):
        self.room(10)
        barrier = threading.Barrier(10)
        def play(who):
            barrier.wait()
            return self.play(who, step=0)
        with ThreadPoolExecutor(max_workers=10) as pool:
            list(pool.map(play, range(10)))
        self.assertEqual(len(self.r['matches']), 5, 'One click per phone must not simulate ten matchdays')
        views = [self.view(i) for i in range(10)]
        self.assertTrue(all(v['seasonStep'] == 1 for v in views))
        self.assertTrue(all(v['season'] == views[0]['season'] for v in views))
        self.assertTrue(all(row['played'] == 1 for row in views[0]['season']['standings']))

    def test_duplicate_retry_and_stale_tab_are_idempotent(self):
        self.room()
        self.play(step=0)
        before = copy.deepcopy(self.r['matches'])
        for _ in range(3):
            self.play(step=0)
        self.assertEqual(self.r['matches'], before)
        self.assertEqual(self.view()['seasonStep'], 1)
        self.assertEqual(self.view(1)['seasonStep'], 0)
        self.assertEqual(self.view(1)['season']['last'], [])

    def test_same_manager_ten_concurrent_retries_commit_once(self):
        self.room()
        barrier = threading.Barrier(10)
        def retry(_):
            barrier.wait()
            return self.play(step=0)
        with ThreadPoolExecutor(max_workers=10) as pool:
            responses = list(pool.map(retry, range(10)))
        self.assertEqual(len(self.r['matches']), 2)
        self.assertTrue(all(r['room']['seasonStep'] == 1 for r in responses))
        self.assertEqual(self.view(1)['seasonStep'], 0)

    def test_private_progress_preserves_public_revision(self):
        self.room()
        revision = self.r['publicVersion']
        self.play(); self.play(1)
        self.assertEqual(self.r['publicVersion'], revision)
        self.service.act(self.code, {'token':self.ids[0]['token'], 'action':{'type':'say','text':'Shared update'}})
        self.assertGreater(self.r['publicVersion'], revision)

    def test_sim_all_and_play_match_overlap_without_skipping_slow_manager(self):
        self.room()
        barrier = threading.Barrier(2)
        def play(who):
            barrier.wait()
            return self.play(who, step=0, all=who == 0)
        with patch.object(self.service, '_sim_season', wraps=self.service._sim_season) as engine:
            with ThreadPoolExecutor(max_workers=2) as pool:
                list(pool.map(play, (0, 1)))
            self.assertEqual(engine.call_count, 6)
        self.assertEqual(len(self.r['matches']), 12)
        self.assertEqual(self.view()['seasonStep'], 6)
        self.assertEqual(self.view(1)['seasonStep'], 1)
        self.assertTrue(all(row['played'] == 1 for row in self.view(1)['season']['standings']))

    def test_storage_failure_restores_match_cache_and_progress(self):
        self.room()
        before = copy.deepcopy(self.r)
        with patch.object(self.service.store, 'save_batch', side_effect=sqlite3.OperationalError('disk unavailable')):
            with self.assertRaises(sqlite3.OperationalError):
                self.play()
        self.assertEqual(self.r, before)
        self.play(step=0)
        self.assertEqual(len(self.r['matches']), 2)
        self.assertEqual(self.view()['seasonStep'], 1)

    def test_concurrent_rooms_keep_independent_progress(self):
        self.room(); first_code, first_ids = self.code, self.ids
        self.room(); second_code, second_ids = self.code, self.ids
        requests = [(code, identity) for code, ids in ((first_code,first_ids),(second_code,second_ids)) for identity in ids]
        barrier = threading.Barrier(len(requests))
        def play(item):
            code, identity = item
            barrier.wait()
            return self.service.act(code, {'token':identity['token'], 'action':{'type':'next','expectedStep':0}})
        with ThreadPoolExecutor(max_workers=8) as pool:
            responses = list(pool.map(play, requests))
        self.assertTrue(all(r['room']['seasonStep'] == 1 for r in responses))
        for code in (first_code,second_code):
            room = self.service.rooms[code]
            self.assertEqual(len(room['matches']), 2)
            self.assertTrue(all(p['seasonStep'] == 1 for p in room['players']))

    def test_parallel_match_progress_is_consistent_in_every_room_mode(self):
        for mode, count in (('h2h', 2), ('mini', 3), ('league', 6)):
            with self.subTest(mode=mode):
                self.room(count, mode, native_mode=True)
                barrier = threading.Barrier(count)
                def play(who):
                    barrier.wait()
                    return self.play(who, step=0)
                with ThreadPoolExecutor(max_workers=count) as pool:
                    responses = list(pool.map(play, range(count)))
                views = [self.view(i) for i in range(count)]
                self.assertTrue(all(response['room']['seasonStep'] == 1 for response in responses))
                self.assertTrue(all(view['season'] == views[0]['season'] for view in views))
                self.assertTrue(all(row['played'] == 1 for row in views[0]['season']['standings']))
                expected_teams = 4 if mode == 'mini' else count
                self.assertEqual(len(self.r['matches']), expected_teams // 2)

    def test_slow_phone_can_play_every_round_after_fast_phone_finishes(self):
        self.room()
        for _ in range(4):
            if self.view()['phase'] == 'done':
                break
            self.play(all=True)
        self.assertEqual(self.r['phase'], 'done')
        rooms = self.service.my_rooms(self.ids[1])['rooms']
        self.assertEqual(next(r for r in rooms if r['code'] == self.code)['phase'], 'season')
        frozen = copy.deepcopy(self.r['matches'])
        expected = [(m['stage'], m['home'], m['away'], m['winner']) for m in frozen if self.r['players'][1]['team'] in (m['home'], m['away'])]
        seen = []
        while self.view(1)['phase'] != 'done':
            self.play(1)
            seen.extend((m['stage'], m['home'], m['away'], m['winner']) for m in self.view(1)['season']['last'] if self.r['players'][1]['team'] in (m['home'], m['away']))
        self.assertEqual(seen, expected)
        self.assertEqual(self.r['matches'], frozen)
        self.assertEqual(self.view(1)['season'], self.view()['season'])

    def test_restart_preserves_each_phone_position_and_cached_scores(self):
        self.room()
        self.play(); self.play(); self.play(1)
        before = [copy.deepcopy(self.view(i)) for i in range(2)]
        self.service.store.close()
        self.service = OnlineService(Path(self.temp.name) / 'online.db')
        self.r = self.service.rooms[self.code]
        for i in range(2):
            self.assertEqual(self.view(i)['season'], before[i]['season'])
            self.assertEqual(self.view(i)['seasonStep'], before[i]['seasonStep'])
        count = len(self.r['matches'])
        self.play(1)
        self.assertEqual(len(self.r['matches']), count)
        self.assertEqual(self.view(1)['season'], self.view()['season'])

    def test_missing_invalid_or_future_step_cannot_advance(self):
        self.room()
        for value in (None, True, '0', -1, 99):
            with self.assertRaises(OnlineError):
                self.play(step=value) if value is not None else self.service.act(self.code, {'token': self.ids[0]['token'], 'action': {'type': 'next'}})
            self.assertEqual(self.r.get('matches', []), [])

    def test_failure_rolls_back_results_and_all_phone_positions(self):
        self.room()
        before = copy.deepcopy(self.r)
        simulate = self.service._sim_season
        def fail(*args, **kwargs):
            simulate(*args, **kwargs)
            raise RuntimeError('interrupted batch')
        with patch.object(self.service, '_sim_season', side_effect=fail):
            with self.assertRaises(RuntimeError):
                self.play(all=True)
        self.assertEqual(self.r, before)
        self.play()
        self.assertEqual(self.view()['seasonStep'], 1)

    def test_existing_room_migrates_without_resetting_or_deleting_scores(self):
        self.room()
        self.play()
        old = copy.deepcopy(self.r['matches'])
        del self.r['seasonSteps']
        for p in self.r['players']:
            p.pop('seasonStep', None)
        self.service._save_room(self.r)
        self.assertEqual(self.view()['season']['last'], old)
        self.play(); self.play(1)
        self.assertEqual(self.r['matches'][:len(old)], old)
        self.assertEqual(self.view()['season'], self.view(1)['season'])

    def test_two_to_ten_managers_catch_up_without_regenerating_matches(self):
        for count in range(2, 11):
            with self.subTest(managers=count):
                self.room(count)
                while self.view()['phase'] != 'done':
                    self.play(all=True)
                frozen = copy.deepcopy(self.r['matches'])
                for who in range(1, count):
                    while self.view(who)['phase'] != 'done':
                        self.play(who, all=True)
                    self.assertEqual(self.view(who)['season'], self.view()['season'])
                    history = self.service.matches(self.code, self.ids[who])['matches']
                    self.assertEqual(history, [m for m in frozen if self.r['players'][who]['team'] in (m['home'], m['away'])])
                self.assertEqual(self.r['matches'], frozen)

    def test_sse_does_not_hold_room_lock_during_network_write(self):
        import ast
        import json
        self.room()
        self.r['closed'] = True
        cond = self.service.conds[self.code]
        tree = ast.parse(Path('server.py').read_text())
        method = next(node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == '_sse_room')
        scope = dict(ONLINE_SERVICE=self.service, OnlineError=OnlineError, json=json)
        exec(compile(ast.Module(body=[method], type_ignores=[]), 'server.py', 'exec'), scope)
        test = self
        class Writer:
            def write(self, message):
                test.assertFalse(cond._is_owned(), 'A slow socket must not hold the room lock')
            def flush(self): pass
        class Connection:
            def settimeout(self, seconds): pass
        class Handler:
            wfile = Writer()
            connection = Connection()
            def send_response(self, *args): pass
            def send_header(self, *args): pass
            def end_headers(self): pass
        scope['_sse_room'](Handler(), self.code, self.ids[0]['token'])


if __name__ == '__main__':
    unittest.main()
