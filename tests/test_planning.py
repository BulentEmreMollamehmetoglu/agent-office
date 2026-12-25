import unittest

from planning import parse_items, run_skill


SAMPLE = """P1 | 35 | Draft outline
P2 | 30 | Record narration
P1 | 40 | Check references
P3 | 10 | Back up notes"""


class PlanningTests(unittest.TestCase):
    def test_schedule_order_and_deferral(self):
        self.assertEqual(run_skill("schedule", SAMPLE, 90), """Schedule · elapsed time
85 of 90 min planned · 5 min free

00:00–00:35  #1 · P1 · Draft outline (35 min)
00:35–01:15  #3 · P1 · Check references (40 min)
01:15–01:25  #4 · P3 · Back up notes (10 min)

Deferred
#2 · P2 · Record narration (30 min)""")

    def test_skills_agree_on_budget_and_work(self):
        for skill in ("schedule", "audit", "checklist"):
            with self.subTest(skill=skill):
                output = run_skill(skill, SAMPLE, 90)
                self.assertEqual(output, run_skill(skill, SAMPLE, 90))
                self.assertIn("85 of 90 min planned · 5 min free", output)
                self.assertTrue(output.endswith("Deferred\n#2 · P2 · Record narration (30 min)"))
        audit = run_skill("audit", SAMPLE, 90)
        self.assertIn("115 min requested · 25 min over budget", audit)
        self.assertIn("P1 · 75 of 75 min fit · #1, #3", audit)
        self.assertIn("P2 · 0 of 30 min fit · #2", audit)
        self.assertIn("Allow 25 more min to add #2", audit)
        checklist = run_skill("checklist", SAMPLE, 90)
        self.assertEqual([s.split()[2] for s in checklist.splitlines() if s.startswith("[ ]")],
                         ["#1", "#3", "#4"])

    def test_source_locations_and_duplicates(self):
        notes = " P2 | 30 | Read \r\n\r\nP1|20|Study\nP2|30|Read\n"
        self.assertEqual([item.line for item in parse_items(notes)], [1, 3, 4])
        output = run_skill("checklist", notes, 50)
        self.assertIn("[ ] #3 · P1 · Study (20 min)\n[ ] #1 · P2 · Read (30 min)", output)
        self.assertIn("Deferred\n#4 · P2 · Read (30 min)", output)

    def test_no_fit_and_capacity_limits(self):
        notes = "P1|480|Research\nP2|1|Save"
        result = run_skill("audit", notes, 480)
        self.assertIn("480 of 480 min planned · 0 min free", result)
        self.assertIn("Reserve 1 min for #2 in a later session.", result)
        self.assertIn("00:00–08:00", run_skill("schedule", notes, 480))
        self.assertIn("00:00–00:01  #2", run_skill("schedule", notes, 1))
        for skill in ("schedule", "audit", "checklist"):
            result = run_skill(skill, "P1|120|Reading", 90)
            self.assertIn("No whole task fits", result)
            self.assertIn("0 of 90 min planned", result)
            self.assertIn("Deferred\n#1", result)

    def test_complete_fit_and_maximum_items(self):
        notes = ("P2|40|" + "x" * 140 + "\n") * 12
        self.assertIn("All tasks fit", run_skill("audit", notes, 480))
        result = run_skill("checklist", notes, 480)
        self.assertEqual(result.count("[ ]"), 12)
        self.assertNotIn("Deferred", result)
        with self.assertRaisesRegex(ValueError, "Line 13"):
            parse_items(notes + "P1|3|More")

    def test_invalid_notes_and_profiles(self):
        for bad in ("P2|5", "P1|5|A|B", "P4|2|A", "P2|1.0|A", "P3|0|A", "P1|481|B",
                    "P2|1| ", "P1|2|" + "x" * 141, "P1|1_5|B", "P1|+5|B"):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "Line 3"):
                parse_items("P1|2|OK\n\n" + bad)
        with self.assertRaisesRegex(ValueError, "tasks"):
            parse_items("  \n ")
        for bad in (True, 0, 481, 30.0, "30", None):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "budget"):
                run_skill("schedule", SAMPLE, bad)
        with self.assertRaisesRegex(ValueError, "Choose schedule"):
            run_skill("unknown", SAMPLE, 90)
