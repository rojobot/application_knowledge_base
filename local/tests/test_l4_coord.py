"""l4_coord: claims, per-task state, locks, planning, and two agents merging into one catalog."""
import concurrent.futures as cf
import json
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

import yaml

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL / "generator"))

import l4_coord as co  # noqa: E402
import merge_l4_fragment as mg  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.claims = self.tmp / "claims"
        self.state = self.tmp / "state"


class Claims(Base):
    def test_only_one_of_many_racing_agents_gets_a_task(self):
        with cf.ThreadPoolExecutor(12) as ex:
            got = list(ex.map(lambda i: co.claim("L4B-X-01", f"agent-{i}", claims_dir=self.claims), range(12)))
        self.assertEqual(sum(got), 1)
        owner = co.read_claim("L4B-X-01", claims_dir=self.claims)["agent"]
        self.assertTrue(co.claim("L4B-X-01", owner, claims_dir=self.claims))       # owner may re-claim

    def test_different_tasks_and_roles_do_not_clash(self):
        self.assertTrue(co.claim("T-1", "a", claims_dir=self.claims))
        self.assertTrue(co.claim("T-2", "b", claims_dir=self.claims))
        self.assertTrue(co.claim("T-1", "r", role="review", claims_dir=self.claims))
        self.assertFalse(co.claim("T-1", "b", claims_dir=self.claims))

    def test_expired_claim_can_be_taken_over(self):
        self.assertTrue(co.claim("T-1", "a", ttl=-1, claims_dir=self.claims))      # already expired
        self.assertTrue(co.claim("T-1", "b", claims_dir=self.claims))
        self.assertEqual(co.read_claim("T-1", claims_dir=self.claims)["agent"], "b")

    def test_release_only_by_owner_unless_forced(self):
        co.claim("T-1", "a", claims_dir=self.claims)
        self.assertFalse(co.release("T-1", "b", claims_dir=self.claims))
        self.assertTrue(co.release("T-1", "a", claims_dir=self.claims))
        co.claim("T-1", "a", claims_dir=self.claims)
        self.assertTrue(co.release("T-1", None, claims_dir=self.claims))
        self.assertIsNone(co.read_claim("T-1", claims_dir=self.claims))

    def test_heartbeat_extends_only_for_the_owner(self):
        co.claim("T-1", "a", ttl=1, claims_dir=self.claims)
        before = co.read_claim("T-1", claims_dir=self.claims)["expires_at"]
        self.assertFalse(co.heartbeat("T-1", "b", claims_dir=self.claims))
        self.assertTrue(co.heartbeat("T-1", "a", ttl=30, claims_dir=self.claims))
        self.assertGreater(co.read_claim("T-1", claims_dir=self.claims)["expires_at"], before)

    def test_active_claims_lists_only_live_ones(self):
        co.claim("T-1", "a", claims_dir=self.claims)
        co.claim("T-2", "b", ttl=-1, claims_dir=self.claims)
        self.assertEqual([c["task"] for c in co.active_claims(self.claims)], ["T-1"])


class State(Base):
    def test_roundtrip_one_file_per_task(self):
        co.write_state("T-1", {"status": "drafted", "agent": "a"}, self.state)
        co.write_state("T-2", {"status": "blocked"}, self.state)
        self.assertEqual(co.read_state("T-1", self.state)["status"], "drafted")
        self.assertEqual(sorted(co.all_states(self.state)), ["T-1", "T-2"])
        self.assertEqual(co.read_state("T-9", self.state), {})
        self.assertEqual(len(list(self.state.glob("*.json"))), 2)       # no leftover temp files

    def test_parallel_writers_never_leave_a_torn_file(self):
        def write(i):
            for k in range(20):
                co.write_state("T-1", {"status": "drafted", "agent": f"a{i}", "n": k, "pad": "x" * 2000}, self.state)
        with cf.ThreadPoolExecutor(6) as ex:
            list(ex.map(write, range(6)))
        self.assertEqual(co.read_state("T-1", self.state)["status"], "drafted")

    def test_migrate_legacy_file(self):
        legacy = self.tmp / "L4_Build_State.json"
        legacy.write_text(json.dumps({"T-1": {"status": "drafted"}, "T-2": {"status": "partial"}}), encoding="utf-8")
        co.write_state("T-2", {"status": "merged"}, self.state)                 # newer per-task state wins
        self.assertEqual(co.migrate_legacy(legacy, self.state), 1)
        self.assertEqual(co.read_state("T-2", self.state)["status"], "merged")
        self.assertEqual(co.read_state("T-1", self.state)["status"], "drafted")
        self.assertFalse(legacy.exists())
        self.assertEqual(co.migrate_legacy(legacy, self.state), 0)


class Locks(Base):
    def test_lock_is_exclusive_across_threads(self):
        lock = self.tmp / "cat.lock"
        counter = {"n": 0, "inside": 0, "max_inside": 0}

        def work(_):
            with co.file_lock(lock):
                counter["inside"] += 1
                counter["max_inside"] = max(counter["max_inside"], counter["inside"])
                n = counter["n"]
                time.sleep(0.005)
                counter["n"] = n + 1
                counter["inside"] -= 1
        with cf.ThreadPoolExecutor(8) as ex:
            list(ex.map(work, range(24)))
        self.assertEqual(counter["n"], 24)
        self.assertEqual(counter["max_inside"], 1)
        self.assertFalse(lock.exists())

    def test_stale_lock_is_cleared_and_timeout_is_reported(self):
        lock = self.tmp / "cat.lock"
        lock.write_text("dead 2020-01-01", encoding="utf-8")
        with co.file_lock(lock, stale=0):
            pass
        lock.write_text("alive", encoding="utf-8")
        with self.assertRaises(TimeoutError):
            with co.file_lock(lock, timeout=0.2, stale=3600):
                pass


class Selection(Base):
    TASKS = [
        {"id": "A-01", "module": "A", "pillar": "HCM", "l3": [1, 2]},
        {"id": "A-02", "module": "A", "pillar": "HCM", "l3": [1]},
        {"id": "B-01", "module": "B", "pillar": "ERP", "l3": [1, 2, 3, 4, 5]},
        {"id": "C-01", "module": "C", "pillar": "ERP", "l3": [1, 2, 3]},
        {"id": "D-01", "module": "D", "pillar": "SCM", "l3": [1, 2]},
    ]

    def test_pick_skips_done_and_claimed_and_honours_filters(self):
        states = {"A-01": {"status": "merged"}, "A-02": {"status": "blocked"}}
        co.claim("B-01", "x", claims_dir=self.claims)
        ids = [t["id"] for t in co.pick_tasks(self.TASKS, states, claims_dir=self.claims)]
        self.assertEqual(ids, ["A-02", "C-01", "D-01"])
        self.assertEqual([t["id"] for t in co.pick_tasks(self.TASKS, states, pillar="erp", claims_dir=self.claims)],
                         ["C-01"])
        self.assertEqual([t["id"] for t in co.pick_tasks(self.TASKS, states, module="a", redo=True,
                                                         claims_dir=self.claims)], ["A-01", "A-02"])

    def test_tasks_tried_too_often_are_left_for_a_person(self):
        states = {"A-01": {"status": "blocked", "attempts": 2}, "A-02": {"status": "partial", "attempts": 1}}
        ids = [t["id"] for t in co.pick_tasks(self.TASKS, states, max_attempts=2, claims_dir=self.claims)]
        self.assertNotIn("A-01", ids)
        self.assertIn("A-02", ids)
        ids = [t["id"] for t in co.pick_tasks(self.TASKS, states, claims_dir=self.claims)]
        self.assertIn("A-01", ids)

    def test_review_role_picks_drafted_work_not_yet_reviewed(self):
        states = {"A-01": {"status": "drafted"}, "A-02": {"status": "drafted", "reviewed_by": "r"},
                  "B-01": {"status": "blocked"}}
        ids = [t["id"] for t in co.pick_tasks(self.TASKS, states, role="review", claims_dir=self.claims)]
        self.assertEqual(ids, ["A-01"])

    def test_plan_balances_whole_modules(self):
        lanes = co.plan(self.TASKS, {}, 2)
        self.assertEqual(sum(lane["l3"] for lane in lanes), 13)
        mods = [m for lane in lanes for m in lane["modules"]]
        self.assertEqual(sorted(mods), ["A", "B", "C", "D"])           # each module in exactly one lane
        self.assertLessEqual(abs(lanes[0]["l3"] - lanes[1]["l3"]), 3)
        done = {"B-01": {"status": "merged"}}
        self.assertNotIn("B", [m for lane in co.plan(self.TASKS, done, 2) for m in lane["modules"]])


CATALOG = ("guide:\r\n  id: TST\r\nareas:\r\n  - id: TST-A\r\n    name: Area\r\n    processes:\r\n" +
           "".join(f"      - id: TST-A-{i:02d}\r\n        name: P{i}\r\n        page: {i}\r\n"
                   f"        node_type: process\r\n        status: skeleton\r\n" for i in range(1, 9)))


def flow(page):
    return [{"id": "S01", "name": "Start", "type": "startEvent", "lane": "A_USER", "page": page, "next": ["S02"]},
            {"id": "S02", "name": "Do", "type": "userTask", "lane": "A_USER", "page": page, "next": ["E01"]},
            {"id": "E01", "name": "End", "type": "endEvent", "lane": "A_USER", "page": page}]


class ParallelMerge(Base):
    def test_agents_merging_into_the_same_catalog_all_land(self):
        cat = self.tmp / "tst.yaml"
        cat.write_bytes(CATALOG.encode("utf-8"))
        roles = self.tmp / "roles.yaml"
        roles.write_text(yaml.safe_dump({"roles": {"A_USER": {"name": "u"}}}), encoding="utf-8")

        def agent(i):
            frag = self.tmp / f"frag{i}.yaml"
            frag.write_text(yaml.safe_dump({f"TST-A-{i:02d}": {"status": "ok", "steps": flow(i)}}), encoding="utf-8")
            return mg.merge(cat, frag, roles, run_check=False)

        with cf.ThreadPoolExecutor(8) as ex:
            results = list(ex.map(agent, range(1, 9)))
        self.assertTrue(all(code == 0 and r["written"] for r, code in results), results)
        data = yaml.safe_load(cat.read_bytes().decode("utf-8"))
        procs = {p["id"]: p for a in data["areas"] for p in a["processes"]}
        self.assertEqual(sum(1 for p in procs.values() if p.get("steps")), 8)      # none was lost
        self.assertTrue(all(p["status"] == "l4-draft" for p in procs.values()))
        self.assertFalse(list(self.tmp.glob("*.lock")))


if __name__ == "__main__":
    unittest.main()
