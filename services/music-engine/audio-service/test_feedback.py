import unittest
from feedback import review
class FeedbackTests(unittest.TestCase):
    def setUp(self):
        self.chart={"method":"test","segments":[{"segment_id":"chord-000000","start_seconds":0,"end_seconds":1,
            "bass_note":"C","candidates":[{"display_label":"C6"},{"display_label":"Am7/C"}]}]}
    def test_choice_is_preserved_and_learning_is_opt_in(self):
        event=review(self.chart,"chord-000000","Am7/C")
        self.assertEqual(event["selected_label"],"Am7/C")
        self.assertFalse(event["learning_opt_in"])
        self.assertTrue(review(self.chart,"chord-000000","C6",allow_learning=True)["learning_opt_in"])
        self.assertNotIn("selected_label",self.chart["segments"][0])
    def test_custom_and_unresolved(self):
        self.assertEqual(review(self.chart,"chord-000000","custom","Cmaj9")["selected_label"],"Cmaj9")
        self.assertFalse(review(self.chart,"chord-000000","unresolved",allow_learning=True)["learning_opt_in"])
        with self.assertRaises(ValueError):review(self.chart,"chord-000000","invalid")
