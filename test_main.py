import base64
import unittest
from unittest.mock import Mock, patch

import requests

import main


PPOMPPU = dict(id="ppomppu_1", source="ppomppu", title="재테크 [글]", votes=12,
               link="https://www.ppomppu.co.kr/zboard/view.php?id=money&no=1")
DC = dict(id="dc_0_2", source="dcinside", title="<새 글>", board_name="AI 활용",
          link="https://gall.dcinside.com/example/(2)")


class FeedTests(unittest.TestCase):
    @patch("main.requests.post")
    def test_mixed_batch(self, post):
        post.return_value = Mock(status_code=200, text="OK")
        main.send_feed([PPOMPPU, DC])
        self.assertEqual(post.call_count, 2)
        for call, nickname in zip(post.call_args_list, ("뽐뿌", "디씨")):
            self.assertEqual(call.args, (main.FEED_URL,))
            self.assertEqual(call.kwargs["params"], {"target": "추천알람"})
            self.assertFalse(call.kwargs["allow_redirects"])
            self.assertEqual(call.kwargs["timeout"], 10)
            payload = call.kwargs["json"]
            self.assertEqual(payload["target"], "추천알람")
            self.assertEqual(payload["nickname"], nickname)
            self.assertEqual(payload["title"], "[통합 알림] 신규 게시글 2건 감지")
            self.assertEqual(base64.b64decode(payload["image_url"].split(",", 1)[1]),
                             main.FEED_ICON.read_bytes())
        pp, dc = [call.kwargs["json"]["content"] for call in post.call_args_list]
        self.assertIn(r"재테크 \[글\]", pp)
        self.assertNotIn("AI 활용", pp)
        self.assertIn("&lt;새 글&gt;", dc)
        self.assertIn("%282%29", dc)

    @patch("main.requests.post")
    def test_one_source_failure_does_not_stop_the_other(self, post):
        post.side_effect = [requests.Timeout(), Mock(status_code=200, text="OK")]
        main.send_feed([PPOMPPU, DC])
        self.assertEqual(post.call_count, 2)

    @patch("main.requests.post")
    @patch("main.save_sent_ids")
    @patch("main.send_email")
    @patch("main.SEND_EMAIL", True)
    def test_main_keeps_one_email_and_existing_history(self, mail, history, post):
        post.side_effect = requests.ConnectionError()
        with patch("main.load_sent_ids", return_value=set()), \
             patch("main.check_ppomppu", return_value=[PPOMPPU]), \
             patch("main.check_dcinside", return_value=[DC]):
            main.main()
        mail.assert_called_once_with([PPOMPPU, DC])
        history.assert_called_once_with(["ppomppu_1", "dc_0_2"])
        self.assertEqual(post.call_count, 2)

    def test_channel_switches(self):
        for email, feed in ((False, True), (True, False), (True, True), (False, False)):
            with self.subTest(email=email, feed=feed), \
                 patch("main.SEND_EMAIL", email), patch("main.SEND_FEED", feed), \
                 patch("main.load_sent_ids", return_value=set()), \
                 patch("main.check_ppomppu", return_value=[PPOMPPU]) as check, \
                 patch("main.check_dcinside", return_value=[]), \
                 patch("main.send_email") as mail, patch("main.send_feed") as publish, \
                 patch("main.save_sent_ids") as history:
                main.main()
                self.assertEqual(mail.call_count, int(email))
                self.assertEqual(publish.call_count, int(feed))
                self.assertEqual(history.call_count, int(email or feed))
                self.assertEqual(check.call_count, int(email or feed))

    @patch("main.requests.post")
    @patch("main.send_email")
    def test_no_alerts(self, mail, post):
        with patch("main.load_sent_ids", return_value=set()), \
             patch("main.check_ppomppu", return_value=[]), \
             patch("main.check_dcinside", return_value=[]):
            main.main()
        mail.assert_not_called()
        post.assert_not_called()


if __name__ == "__main__":
    unittest.main()
