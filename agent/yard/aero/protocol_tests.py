"""Deterministic protocol tests. No network calls or model mock outputs."""
import unittest, math, json, copy
from . import TASKS, SKILLS, Sim, policy
from .rewards import evaluate, boundary
from .experience import RoleMemory, corrected_choice


def find(s, i, skill, key=None):
    return next(
        x["label"]
        for x in s.observe(i)["options"]
        if x["skill"] == skill and (key is None or x["params"].get("target_id") == key)
    )


def choices(s):
    return {i: policy(s.observe(i)) for i in s.controlled}


def skills(s, i):
    return [a["skill"] for a in s.observe(i)["options"]]


class Authority(unittest.TestCase):
    def test_catalog_and_initialization(self):
        self.assertEqual(len(TASKS), 9)
        self.assertEqual(len(SKILLS), 22)
        for task in TASKS:
            s = Sim(task)
            first = s.observe(0)
            s.step(choices(s))
            s.reset()
            self.assertEqual(s.observe(0), first)
            for i in range(s.n):
                self.assertEqual(s.observe(i)["options"][0]["skill"], "hold_position")
            s.reset(10123)
            self.assertNotEqual(s.observe(0)["own"]["pos"], first["own"]["pos"])

    def test_unassigned_body_rejected(self):
        s = Sim("pursuit_evasion")
        for key in [-1, 3, 4, "0", 0.0, False]:
            with self.assertRaises(ValueError):
                s.step({key: "A"})
            self.assertEqual(s.round, 0)
        with self.assertRaises(IndexError):
            s.observe(-1)

    def test_malformed_hold_replaces_motion(self):
        for x in (None, [], {}, 0, False, "Z", "a", "BB", "A\n"):
            s = Sim("line_formation")
            s.step(choices(s))
            start = copy.deepcopy(s.pos)
            ev = s.step({0: x, 1: "B"})
            self.assertEqual(ev["decisions"][0]["reason"], "invalid")
            self.assertEqual(ev["decisions"][2]["reason"], "missing")
            self.assertEqual(s.pos[0], start[0])
            self.assertEqual(s.vel[0], [0.0, 0.0])
            self.assertNotEqual(s.pos[1], start[1])

    def test_observation_and_audit_are_snapshots(self):
        s = Sim("coverage")
        o = s.observe(0)
        o["objects"][0]["pos"][1] = 1e9
        o["options"].clear()
        o["own"]["pos"][0] = 1e9
        self.assertLess(max(map(abs, s.pos[0])), 70)
        self.assertLess(max(map(abs, s.objects[0]["pos"])), 70)
        e = s.step(choices(s))
        e["positions"][0][0] = 1e9
        e["messages"][0]["data"]["pos"][0] = 1e9
        self.assertLess(max(map(abs, s.pos[0])), 70)
        self.assertLess(s.observe(1)["messages"][0]["data"]["pos"][0], 70)

    def test_simultaneity(self):
        for task in TASKS:
            s = Sim(task, 440)
            s2 = Sim(task, 440)
            for k in range(3):
                actions = choices(s)
                self.assertEqual(s.step(actions), s2.step(dict(reversed(list(actions.items())))))

    def test_fixed_roles(self):
        self.assertEqual(Sim("world_communication").controlled, (0, 1, 2))
        self.assertEqual(Sim("pursuit_evasion").controlled, (0, 1, 2))
        self.assertEqual(Sim("private_communication").controlled, (0, 1))
        self.assertEqual(Sim("goal_concealment").controlled, (0, 1))


class Scope(unittest.TestCase):
    def test_guidance_role_and_delay(self):
        s = Sim("guided_navigation")
        before = s.observe(1)
        self.assertNotIn("goal", before["private"])
        self.assertNotIn("follow_signal", skills(s, 1))
        event = s.step(choices(s))
        self.assertEqual(event["decisions"][1]["skill"], "hold_position")
        after = s.observe(1)
        self.assertIn("follow_signal", skills(s, 1))
        self.assertEqual(after["messages"][0]["available_round"], 1)
        self.assertEqual(after["own"]["signal"], s.observe(0)["private"]["goal"])
        s.step({0: "A", 1: "A"})
        self.assertEqual(s.observe(1)["messages"], [])
        self.assertIn("follow_signal", skills(s, 1))

    def test_three_tasks_hidden_input(self):
        for task, viewer in [("guided_navigation", 1), ("goal_concealment", 2)]:
            s = Sim(task)
            o = s.observe(viewer)
            s.goal = "L" + str((int(s.goal[1:]) + 1) % 3)
            self.assertEqual(o, s.observe(viewer))
            self.assertFalse(o["private"])
        s = Sim("private_communication")
        o = s.observe(1)
        s.symbol = (s.symbol + 1) % 4
        self.assertEqual(o, s.observe(1))
        o = s.observe(2)
        s.key = (s.key + 1) % 4
        self.assertEqual(o, s.observe(2))

    def test_symbol_alphabet(self):
        for a in range(4):
            for b in range(4):
                s = Sim("private_communication")
                s.symbol = a
                s.key = b
                self.assertNotIn("decode_message", skills(s, 1))
                for k in range(3):
                    e = s.step(choices(s))
                    self.assertEqual(s.done, k == 2)
                    self.assertEqual(e["decisions"][2]["params"], {"symbol": 0})
                    self.assertFalse(s.observe(2)["private"])
                    self.assertTrue(all(set(m["data"]) == {"symbol"} for m in s.inbox[2]))
                self.assertEqual(s.received, a)
                self.assertEqual(s.success, a != 0)
                self.assertEqual(s.report()["episode_return"], 0.0 if a == 0 else 6.0)
                with self.assertRaises(RuntimeError):
                    s.step({})

    def test_sensing_and_radio_boundaries(self):
        s = Sim("coverage")
        s.pos = [[0.0, 0.0], [45.0, 0.0], [55.0, 0.0]]
        self.assertEqual([v["i"] for v in s.observe(0)["visible"]], [1])
        s.step({0: "A", 1: "A", 2: "A"})
        self.assertEqual([x["sender"] for x in s.inbox[0]], [1, 2])
        s.pos[1][0] += 0.01
        s.pos[2][0] += 0.01
        s.step({0: "A", 1: "A", 2: "A"})
        self.assertEqual([x["sender"] for x in s.inbox[0]], [1])
        self.assertFalse(s.observe(0)["visible"])

    def test_reports_ablation(self):
        for k in ("guided_navigation", "private_communication", "coverage", "pursuit_evasion"):
            s = Sim(k, reports=False)
            ev = s.step(choices(s))
            if k in ("coverage", "pursuit_evasion"):
                self.assertEqual(ev["messages"], [])
            else:
                self.assertTrue(ev["messages"])

    def test_leader_forest_visibility(self):
        s = Sim("world_communication")
        s.objects[1]["pos"] = [20.0, 20.0]
        s.objects[3]["pos"] = [60.0, 60.0]
        s.pos = [[0.0, -40.0], [20.0, 4.0], [21.0, 19.0], [20.0, 20.0], [45.0, 45.0]]

        def visible(i):
            return [r["i"] for r in s.observe(i)["visible"]]

        self.assertIn(3, visible(0))
        self.assertNotIn(3, visible(1))
        self.assertIn(3, visible(2))
        self.assertNotIn("follow_peer", skills(s, 1))
        s.step({0: find(s, 0, "signal_target", 3), 1: "A", 2: "A"})
        self.assertIn("follow_peer", skills(s, 1))
        self.assertNotIn("follow_peer", skills(s, 2))
        s.step({i: "A" for i in s.controlled})
        self.assertNotIn("follow_peer", skills(s, 1))

    def test_remote_treasure_invisible(self):
        s = Sim("collection_delivery")
        s.pos[0] = [69.0, 69.0]
        self.assertFalse(s.observe(0)["objects"])
        self.assertNotIn("collect_treasure", skills(s, 0))


class Dynamics(unittest.TestCase):
    def test_coverage_reset_streak_and_threshold(self):
        s = Sim("coverage")
        goals = [x["pos"][:] for x in s.objects]
        s.pos = copy.deepcopy(goals)
        s.pos[0][0] += 2.999
        holds = {0: "A", 1: "A", 2: "A"}
        for k in range(2):
            self.assertFalse(s.step(holds)["done"])
        s.pos[0][0] += 0.01
        self.assertEqual(s.step(holds)["streak"], 0)
        s.pos = goals
        for k in range(3):
            self.assertEqual(s.step(holds)["done"], k == 2)
        self.assertTrue(s.success)

    def test_contact_not_success(self):
        s = Sim("pursuit_evasion")
        s.pos = [[8.0, 0.0], [0.0, 8.0], [20.0, 20.0], [0.0, 0.0]]
        rewards, diag, met = evaluate(s)
        self.assertEqual(rewards[:3], [20.0] * 3)
        self.assertFalse(met)
        self.assertEqual(diag["contacts"], 2)
        s.pos[0] = [0.0, 6.0]
        s.pos[1] = [6.0, 0.0]
        self.assertTrue(evaluate(s)[2])
        s.pos[0] = [9.0, 0.0]
        self.assertFalse(evaluate(s)[2])

    def test_formation_owner_not_permutation_reward(self):
        for task in ("line_formation", "circular_formation"):
            s = Sim(task)
            s.pos = [z["pos"][:] for z in s.objects[:5]]
            self.assertTrue(evaluate(s)[2])
            s.pos[0], s.pos[1] = s.pos[1], s.pos[0]
            reward, _, met = evaluate(s)
            self.assertFalse(met)
            self.assertAlmostEqual(reward[0], 0.0, places=10)

    def test_collection_transfer_requires_action_and_color(self):
        s = Sim("collection_delivery")
        point = s.object("T0")["pos"]
        s.pos = [point[:] for _ in s.pos]
        hold = {i: "A" for i in range(4)}
        self.assertFalse(s.step(hold)["events"])
        e = s.step(
            {
                **hold,
                0: find(s, 0, "collect_treasure", "T0"),
                1: find(s, 1, "collect_treasure", "T0"),
            }
        )
        self.assertEqual(e["events"], [dict(kind="pickup", i=0, id="T0")])
        self.assertEqual(s.cargo[:2], ["T0", None])
        self.assertNotIn("collect_treasure", skills(s, 0))
        self.assertNotIn("meet_collector", skills(s, 3))
        with self.assertRaises(StopIteration):
            find(s, 0, "deliver_treasure", 3)
        self.assertFalse(s.step(hold)["events"])
        e = s.step({**hold, 0: find(s, 0, "deliver_treasure", 2)})
        self.assertEqual(e["events"], [dict(kind="delivery", i=0, id="T0", to=2)])
        self.assertEqual(s.delivered, ["T0"])
        self.assertNotIn("T0", s.available)
        self.assertEqual(e["diagnostics"]["drop_contacts"], 0)

    def test_no_early_success_without_binary_condition(self):
        for task in ("goal_concealment", "world_communication"):
            s = Sim(task)
            for k in range(24):
                e = s.step(choices(s))
                self.assertEqual(s.done, k == 23)
            self.assertIsNone(s.success)
            self.assertEqual(s.ended, "horizon")

    def test_reward_boundary(self):
        self.assertEqual(boundary(-60.0), 0.0)
        self.assertAlmostEqual(boundary(66.5), 0.5)
        self.assertEqual(boundary(70.0), 1.0)

    def test_guidance_reward(self):
        s = Sim("guided_navigation")
        s.object(s.goal)["pos"] = [0.0, 0.0]
        s.pos[1] = [21.0, 28.0]
        self.assertEqual(evaluate(s)[0], [-0.25, -0.25])

    def test_world_reward(self):
        s = Sim("world_communication")
        s.pos = [[0.0, 0.0], [0.0, 20.0], [0.0, -20.0], [7.0, 0.0], [40.0, 0.0]]
        s.objects[0]["pos"] = [7.0, 0.0]
        s.objects[2]["pos"] = [40.0, 0.0]
        r, diag, _ = evaluate(s)
        self.assertEqual(diag["contacts"], 1)
        self.assertEqual(diag["food_contacts"], 2)
        self.assertAlmostEqual(r[0], 4.99)
        self.assertEqual(r[3:], [-3.0, 2.0])

    def test_other_rewards(self):
        s = Sim("goal_concealment")
        s.pos = [[0.0, 7.0], [0.0, 28.0], [0.0, 35.0]]
        s.object(s.goal)["pos"] = [0.0, 0.0]
        self.assertEqual(evaluate(s)[0], [0.4, 0.4, -0.5])
        s = Sim("coverage")
        s.pos = [[0.0, 0.0], [7.0, 0.0], [70.0, 0.0]]
        for a, p in zip(s.objects, s.pos):
            a["pos"] = p
        self.assertEqual(evaluate(s)[0], [-0.5, -0.5, 0.0])


class History(unittest.TestCase):
    def test_unavailable_scores(self):
        s = Sim("coverage")
        m = RoleMemory()
        o = s.observe(0)
        letter = policy(o)
        self.assertEqual(m.choose(o, letter)["reason"], "no_first_token_logprobs")
        self.assertEqual(m.choose(o, letter)["label"], letter)
        self.assertEqual(RoleMemory(False).choose(o, letter)["reason"], "disabled")

    def test_appendix_arithmetic_only(self):
        # Published rounded arithmetic fixture, not a response from an online API.
        opt = [
            dict(label=k, skill=s)
            for k, s in zip("ABC", ("return_in_bounds", "explore_local", "hold_position"))
        ]
        scores = [dict(token=k, logprob=x) for k, x in zip("ABC", (-0.724, -1.683, -1.121))]
        adv = dict(return_in_bounds=-1.823, explore_local=0.0, hold_position=0.182)
        r = corrected_choice(opt, "A", adv, scores)
        self.assertTrue(r["changed"])
        self.assertEqual(r["label"], "C")
        m = corrected_choice(opt, "A", adv, scores[:2])
        self.assertFalse(m["changed"])
        self.assertEqual(m["reason"], "missing_bound")

    def test_temporal_causality(self):
        s = Sim("guided_navigation")
        m = RoleMemory()
        initial = s.observe(1)
        r = []
        while not s.done:
            state = {i: s.observe(i) for i in s.controlled}
            n = m.feedback(state[1])["retrieved"]
            self.assertEqual(n, s.round)
            e = s.step(choices(s))
            r.append(e["rewards"][1])
            self.assertEqual(n, m.feedback(state[1])["retrieved"])
            m.record(state, e)
            with self.assertRaises(ValueError):
                m.record(state, e)
            first = m.records[(s.task, "listener")][0]
            self.assertAlmostEqual(first["value"], sum(y * 0.95**k for k, y in enumerate(r)))
        self.assertFalse(m.active)
        self.assertEqual(m.feedback(Sim("line_formation").observe(0))["retrieved"], 0)
        self.assertEqual(m.feedback(initial)["retrieved"], s.round)

    def test_invalid_input_not_reused(self):
        s = Sim("line_formation")
        m = RoleMemory()
        for k in range(11):
            obs = {i: s.observe(i) for i in s.controlled}
            x = s.step({0: "Z", 1: "A", 2: "A", 3: "A", 4: "A"})
            m.record(obs, x)
            self.assertEqual(m.feedback(obs[0])["retrieved"], min((k + 1) * 4, 32))


if __name__ == "__main__":
    unittest.main()
