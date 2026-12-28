"""First-run index choices are explicit; external knowledge directories stay read-only."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

from c_knowledge import index_setup as setup


class FirstRun(unittest.TestCase):
    def test_interactive_skip_build_and_existing(self):
        with TemporaryDirectory() as directory, redirect_stdout(StringIO()):
            root = Path(directory).resolve()
            with patch.object(setup, "SOURCE_ROOT", root), patch.object(setup, "build_bundled_index", return_value=0) as run:
                setup.offer_first_run(root, lambda prompt, default: default)
                run.assert_not_called()
                setup.offer_first_run(root, lambda *_: "Y")
                run.assert_called_once_with(root)
                cache = root / setup.COLLECTION / setup.INDEX_FILE
                cache.parent.mkdir()
                cache.touch()
                no_prompt = Mock()
                setup.offer_first_run(root, no_prompt)
                no_prompt.assert_not_called()

    def test_external_root_never_prompts_or_invokes_builder(self):
        with TemporaryDirectory() as directory, redirect_stderr(StringIO()):
            root = Path(directory)
            prompt = Mock()
            with patch.object(subprocess, "run") as run:
                setup.offer_first_run(root, prompt)
                self.assertEqual(setup.build_bundled_index(root), 2)
                run.assert_not_called()
                prompt.assert_not_called()
            self.assertEqual(list(root.iterdir()), [])
            self.assertNotIn("--build-index", setup.missing_index_hint(root))

    def test_builder_runs_only_repo_script_and_propagates_status(self):
        with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 1)) as run, redirect_stdout(StringIO()):
            self.assertEqual(setup.build_bundled_index(setup.SOURCE_ROOT), 1)
        args, kwargs = run.call_args
        self.assertEqual(args[0][0], sys.executable)
        self.assertEqual(Path(args[0][-1]), setup.SOURCE_ROOT / setup.COLLECTION / "scripts" / "build_textbook_index.py")
        self.assertNotIn("--db", args[0])
        self.assertEqual(kwargs["cwd"], setup.SOURCE_ROOT.parent)
        self.assertIn("--build-index", setup.missing_index_hint(setup.SOURCE_ROOT))
