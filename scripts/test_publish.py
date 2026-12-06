import unittest
from datetime import date
from scripts.publish import parse_daily

class ParserTest(unittest.TestCase):
    def test_blank_weekend_future_and_nonfinite(self):
        d = date(2026, 12, 1)
        html = """<table><tr><td>2026 Nov-23 to Nov-27</td><td>1</td><td>2</td>
        <td>NaN</td><td>&nbsp;</td><td>3</td></tr>
        <tr><td>2026 Nov-30 to Dec- 4</td><td>4</td><td>5</td><td>999</td>
        <td>999</td><td>999</td></tr></table>"""
        self.assertEqual(parse_daily(html, d), [
            {"date":"2026-11-23","value":1.0},{"date":"2026-11-24","value":2.0},
            {"date":"2026-11-27","value":3.0},{"date":"2026-11-30","value":4.0},
            {"date":"2026-12-01","value":5.0}])
    def test_invalid_page(self):
        with self.assertRaises(ValueError):
            parse_daily("<html>Unavailable</html>", date(2026,12,1))

if __name__ == "__main__":
    unittest.main()
