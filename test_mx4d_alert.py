"""네트워크 없이 도는 테스트. 실행: python -m unittest -v"""
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

import mx4d_alert as m

DAY = (datetime.now(m.KST) + timedelta(days=3)).strftime("%Y%m%d")


def show(movie="1", name="아바타", hall="MEGA | MX4D", start="10:00"):
    return {"playDe": DAY, "movieNo": movie, "movieNm": name, "theabExpoNm": hall,
            "playKindNm": "2D MX4D", "playStartTime": start}


class AlertTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "state.json"
        env = mock.patch.dict(os.environ, {"STATE_FILE": str(self.path), "MOVIE_KEYWORDS": ""})
        env.start()
        self.addCleanup(env.stop)

    def run_check(self, shows, send=None):
        with mock.patch.object(m, "fetch_showtimes", return_value=shows), \
             mock.patch.object(m, "send_discord", side_effect=send) as sent:
            m.check(None)
        return [c.args[0] for c in sent.call_args_list]

    def test_first_run_only_announces_start(self):
        messages = self.run_check([show()])
        self.assertEqual(len(messages), 1)
        self.assertNotIn("아바타", messages[0])

    def test_alerts_new_movie_on_already_open_date_once(self):
        self.run_check([show()])
        shows = [show(), show(movie="2", name="듄")]
        self.assertIn("듄", self.run_check(shows)[0])
        self.assertEqual(self.run_check(shows), [])

    def test_ignores_other_halls(self):
        self.run_check([])
        self.assertEqual(self.run_check([show(hall="Dolby Cinema") | {"playKindNm": "2D"}]), [])

    def test_keyword_filter(self):
        os.environ["MOVIE_KEYWORDS"] = "듄"
        self.run_check([])
        self.assertEqual(self.run_check([show()]), [])

    def test_failed_send_is_retried(self):
        self.run_check([])
        with self.assertRaises(RuntimeError):
            self.run_check([show()], send=RuntimeError("boom"))
        self.assertEqual(json.loads(self.path.read_text())["seen"], [])
        self.assertEqual(len(self.run_check([show()])), 1)


if __name__ == "__main__":
    unittest.main()
