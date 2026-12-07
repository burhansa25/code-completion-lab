"""Regression tests for the unified offline preparation portal."""

import io
import tempfile
import unittest

from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

import prepare
from benchmark.languages import LANGUAGES


class PreparePortalTests(unittest.TestCase):

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)

        self.root = Path(temporary.name)

        self.manifest = self.root / "encoding.json"
        self.manifest.write_text("{}", encoding="utf-8")

        output_patch = patch.object(
            prepare,
            "DEFAULT_OUTPUT",
            self.root / "prepared",
        )
        manifest_patch = patch.object(
            prepare,
            "CPP_ENCODING_MANIFEST",
            self.manifest,
        )

        output_patch.start()
        manifest_patch.start()

        self.addCleanup(output_patch.stop)
        self.addCleanup(manifest_patch.stop)

    def execute(self, args):
        with redirect_stdout(io.StringIO()):
            return prepare.main(args)

    def test_single_language_default_output(self):
        with patch.object(
            prepare, "prepare_main", return_value=0
        ) as worker:
            self.assertEqual(
                self.execute(["--language", "c"]),
                0,
            )

            args = worker.call_args.args[0]

            self.assertEqual(
                args[args.index("--out") + 1],
                str(self.root / "prepared" / "c"),
            )

    def test_all_nine_languages(self):
        with patch.object(
            prepare, "prepare_main", return_value=0
        ) as worker:
            self.assertEqual(
                self.execute(["--language", "all"]),
                0,
            )

            self.assertEqual(
                worker.call_count,
                len(LANGUAGES),
            )

            languages = [
                call.args[0][1]
                for call in worker.call_args_list
            ]

            self.assertEqual(languages, list(LANGUAGES))

    def test_dry_run_does_not_prepare(self):
        with patch.object(
            prepare, "prepare_main"
        ) as worker:
            self.assertEqual(
                self.execute([
                    "--language", "all",
                    "--dry-run",
                ]),
                0,
            )

            worker.assert_not_called()
            self.assertFalse(
                (self.root / "prepared").exists()
            )

    def test_cpp_reviewed_encoding_manifest(self):
        args = prepare.build_plan(
            "cpp", self.root / "cpp", []
        )

        self.assertIn("--encoding-manifest", args)

        self.assertEqual(
            args[args.index("--encoding-manifest") + 1],
            str(self.manifest),
        )

    def test_custom_cpp_corpus_avoids_historical_manifest(self):
        args = prepare.build_plan(
            "cpp",
            self.root / "cpp",
            ["--source-dir", str(self.root / "custom")],
        )

        self.assertNotIn("--encoding-manifest", args)

    def test_explicit_mapping_override(self):
        custom = self.root / "custom.json"

        args = prepare.build_plan(
            "c",
            self.root / "c",
            ["--manual-mapping", str(custom)],
        )

        self.assertEqual(args.count("--manual-mapping"), 1)

        self.assertEqual(
            args[args.index("--manual-mapping") + 1],
            str(custom),
        )

    def test_existing_output_blocks_entire_plan(self):
        (self.root / "prepared" / "ruby").mkdir(
            parents=True
        )

        with patch.object(
            prepare, "prepare_main"
        ) as worker:
            with redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    self.execute(["--language", "all"])

            worker.assert_not_called()

    def test_failed_preparation_stops_batch(self):
        with patch.object(
            prepare, "prepare_main", return_value=2
        ) as worker:
            self.assertEqual(
                self.execute(["--language", "all"]),
                2,
            )

            self.assertEqual(worker.call_count, 1)


if __name__ == "__main__":
    unittest.main()
