import unittest
from contextlib import redirect_stdout
from datetime import date
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError

from scripts import publish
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

class RefreshTest(unittest.TestCase):
    def test_http_failures_log_status_and_preserve_last_snapshot(self):
        original = (
            '{"responses":{"BRENT":{"payload":{"data":[{"date":"2026-12-15","value":80}]}},'
            '"NATGAS_US":{"payload":{"data":[{"date":"2026-12-15","value":3}]}}},"research":[]}\n'
        )
        with TemporaryDirectory() as directory:
            root = Path(directory)
            data = root / "data"
            data.mkdir()
            snapshot = data / "latest.json"
            snapshot.write_text(original)
            (data / "research.json").write_text("[]")
            failures = [
                HTTPError(url, status, "opaque upstream response", None, None)
                for (url, _), status in zip(publish.SOURCES.values(), (403, 503))
            ]
            output = StringIO()
            with (
                patch.object(publish, "ROOT", root),
                patch.object(publish, "urlopen", side_effect=failures) as request,
                redirect_stdout(output),
                self.assertRaisesRegex(SystemExit, "Source refresh incomplete"),
            ):
                publish.run()

            self.assertEqual(request.call_count, 2)
            self.assertEqual(snapshot.read_bytes(), original.encode())
            self.assertEqual(
                output.getvalue().splitlines(),
                [
                    "BRENT HTTP 403 - last good data preserved",
                    "NATGAS_US HTTP 503 - last good data preserved",
                ],
            )


if __name__ == "__main__":
    unittest.main()
