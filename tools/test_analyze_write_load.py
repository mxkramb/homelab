import importlib.util
import io
import pathlib
import tempfile
import unittest
from contextlib import redirect_stdout

HERE = pathlib.Path(__file__).parent
spec = importlib.util.spec_from_file_location("analyze", HERE / "analyze_write_load.py")
analyze = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analyze)

SAMPLE = """#CONTAINERS
abc123 app1
#SAMPLE 1000
   8       0 sda 1 0 0 0 100 0 2000 0 0 0 0 0 0 0 0 0 0
   8      16 sdb 1 0 0 0 10 0 0 0 0 0 0 0 0 0 0 0 0
#VMSTAT  0  0   0 0 0 0    0    0     0     5 1 1  1  1 98  0  0
#CG docker-abc123.scope 10
#CG systemd-journald.service 5
#SAMPLE 4600
   8       0 sda 1 0 0 0 300 0 2002000 0 0 0 0 0 0 0 0 0 0
   8      16 sdb 1 0 0 0 10 0 0 0 0 0 0 0 0 0 0 0 0
#VMSTAT  0  0   0 0 0 0    0    0     0     5 1 1  1  1 98  0  0
#CG docker-abc123.scope 40
#CG systemd-journald.service 15
"""


class AnalyzeTest(unittest.TestCase):
    def run_on(self, text):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write(text)
        out = io.StringIO()
        with redirect_stdout(out):
            analyze.main(f.name)
        return out.getvalue()

    def test_computes_mb_per_hour_and_day(self):
        out = self.run_on(SAMPLE)
        # 2,000,000 sectors * 512 B = 1024 MB in 1 h
        self.assertIn("duration: 1.00 h", out)
        self.assertIn("Boot SSD: 1,024 MB in 1.0 h = 1,024.0 MB/h ≈ 24.6 GB/day, 200 writes", out)

    def test_maps_container_names_and_sorts(self):
        out = self.run_on(SAMPLE)
        lines = [l for l in out.splitlines() if "%" in l]
        self.assertIn("Container app1", lines[0])
        self.assertIn("75.0 %", lines[0])
        self.assertIn("systemd-journald.service", lines[1])

    def test_too_few_samples(self):
        with self.assertRaises(SystemExit):
            self.run_on("#CONTAINERS\n#SAMPLE 1\n   8 0 sda 1 0 0 0 1 0 1 0 0 0 0\n")


if __name__ == "__main__":
    unittest.main()
