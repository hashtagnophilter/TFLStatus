import tempfile
import unittest
from pathlib import Path

from analysis.load import sha256, source_hashes


class AnalysisProvenanceTest(unittest.TestCase):
    def test_hashes_actual_sources_and_dependency_manifests(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "analysis" / "output").mkdir(parents=True)
            (root / "tests" / "fixtures").mkdir(parents=True)
            files = {
                "analysis/example.py": "answer = 1\n",
                "analysis/requirements-analysis.txt": "pandas==1\n",
                "requirements.txt": "requests\n",
                "tests/fixtures/met_sections_gold.csv": "reviewed\n",
                "analysis/output/generated.py": "ignored\n",
            }
            for name, content in files.items():
                (root / name).write_text(content, encoding="utf-8")
            hashes = source_hashes(root)
            self.assertEqual(set(hashes), set(files) - {"analysis/output/generated.py"})
            self.assertEqual(hashes["analysis/example.py"], sha256(root / "analysis/example.py"))
            (root / "analysis/example.py").write_text("answer = 2\n", encoding="utf-8")
            self.assertNotEqual(source_hashes(root)["analysis/example.py"], hashes["analysis/example.py"])


if __name__ == "__main__":
    unittest.main()
