"""Web settings and actual Responses requests must agree. Uses only synthetic data."""
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from d_backend.studio import Studio
from d_backend.studio_server import StudioServer


class TestWebReasoningPreset(unittest.TestCase):
    def test_saved_choice_and_two_request_bodies(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            with StudioServer(0, Studio(home / "demo.sqlite3"), web_config=True, data_dir=home) as server:
                try:
                    # After an explicit preset, choosing the default again must clear it.
                    for selected in ("fast", "", "high", None):
                        with self.subTest(selected=selected):
                            value = {"mode": "compatible", "wire": "responses", "model": "synthetic",
                                     "base_url": "http://127.0.0.1:9/v1", "api_key": ""}
                            if selected is not None:
                                value["reasoning_effort"] = selected
                            self.assertEqual(server.configure(value)["reasoning_effort"], selected or "")
                            self.assertEqual(server.model_state()["reasoning_effort"], selected or "")

                            studio = server.service
                            seen = []

                            def fixture(req, timeout):
                                body = json.loads(req.data)
                                seen.append(body)
                                initial = json.loads(body["input"])["task"] == "followup"
                                if initial:
                                    out = {"followup": "Which assumption matters?"}
                                elif selected == "fast":
                                    out = {"j": "followup_only", "c": "A condition.", "n": "", "g": [],
                                           "x": "Review the condition.", "d": [["partial", "A reason.", ""]] * 5,
                                           "t": ["Practice", "Compare", "One example", "condition_missing"],
                                           "w": [], "e": [], "z": ""}
                                else:
                                    out = {"feedback": "Consider the condition.", "gap": "Give an example."}
                                envelope = {"status": "completed", "output": [{"type": "message",
                                            "role": "assistant", "content": [{"type": "output_text",
                                            "text": json.dumps(out)}]}]}
                                return io.BytesIO(json.dumps(envelope).encode())

                            with patch.object(studio.provider.client, "open", side_effect=fixture):
                                _, pid = studio.start_session({"questionId": "Q001", "questionCount": 1})
                                _, first = studio.submit(pid, "initial", "Synthetic answer.")
                                self.assertEqual(first["stage"], "awaiting_revision")
                                _, second = studio.submit(pid, "revision", "Synthetic revision.")
                                self.assertEqual(second["stage"], "complete")
                            self.assertEqual(len(seen), 2)
                            if selected:
                                efforts = ("low", "minimal") if selected == "fast" else (selected, selected)
                                self.assertEqual([b["reasoning"] for b in seen], [{"effort": x} for x in efforts])
                            else:
                                for body in seen:
                                    self.assertNotIn("reasoning", body)
                                    self.assertNotIn("verbosity", body["text"])
                finally:
                    server.close_current()
