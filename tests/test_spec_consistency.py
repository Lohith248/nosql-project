"""Every pipeline must embed EXACTLY the canonical regular expressions of
logetl/spec.py.  This test extracts the regex literals from the Java and
MongoDB sources, undoes each language's string escaping, and compares.

Run:  python -m unittest discover -s tests -v
"""
import json
import re
import unittest
from pathlib import Path

from logetl import spec

ROOT = Path(__file__).resolve().parent.parent
PIPES = ROOT / "pipelines"
CANON = {spec.LINE_REGEX, spec.REQUEST_REGEX}


class SpecConsistency(unittest.TestCase):
    def test_java(self):
        src = (PIPES / "mapreduce" / "src" / "main" / "java" / "edu" / "das839" / "logetl" / "mr"
               / "LogRecordParser.java").read_text(encoding="utf-8")
        found = {}
        for name in ("LINE_REGEX", "REQUEST_REGEX"):
            m = re.search(name + r'\s*=\s*"((?:[^"\\]|\\.)*)"', src)
            self.assertIsNotNone(m, name)
            found[name] = re.sub(r"\\(.)", r"\1", m.group(1))   # Java unescape (\\ and \")
        self.assertEqual(found["LINE_REGEX"], spec.LINE_REGEX)
        self.assertEqual(found["REQUEST_REGEX"], spec.REQUEST_REGEX)

    def test_mongodb(self):
        doc = json.loads((PIPES / "mongodb" / "etl_parse_batch.json").read_text(encoding="utf-8"))
        regexes = set()

        def walk(n):
            if isinstance(n, dict):
                for k, v in n.items():
                    if k == "regex":
                        regexes.add(v)
                    walk(v)
            elif isinstance(n, list):
                for v in n:
                    walk(v)
        walk(doc["pipeline"])
        self.assertEqual(regexes, CANON)


if __name__ == "__main__":
    unittest.main()
