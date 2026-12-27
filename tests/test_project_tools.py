from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

import projects
from project_tools import Actions, Folder, Refused


class ProjectToolsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.file = self.root / "hello.txt"
        self.file.write_bytes(b"first\r\nsecond\r\n")
        self.review = Mock(return_value=True)
        self.actions = Actions(Folder(self.root, self.review), "fixture", "node")
        self.edit = dict(path="hello.txt", old_text="second", new_text="last")

    def read(self):
        return self.actions.perform("read_file", {"path":"hello.txt"})

    def test_each_action_requires_approval_and_edits_require_a_read(self):
        with self.assertRaises(Refused):
            self.actions.perform("edit_file", self.edit)
        self.review.return_value = False
        with self.assertRaises(Refused):
            self.read()
        self.assertFalse(self.actions.reads)
        self.review.return_value = True
        self.read()
        self.review.return_value = False
        with self.assertRaises(Refused):
            self.actions.perform("edit_file", self.edit)
        self.assertIn("-second\n+last", self.review.call_args.args[-1])
        self.assertEqual(self.file.read_bytes(), b"first\r\nsecond\r\n")
        with self.assertRaises(Refused):
            self.actions.perform("run_cli", {"command":"node --version"})
        self.assertEqual(self.review.call_count, 4)

    def test_search_is_approved_bounded_and_does_not_grant_edit(self):
        reviewer = self.actions.reviewer("Code reviewer")
        self.file.write_bytes(b"header\r\n" + b"second\r\n" * 18)
        found = reviewer.perform("search_file", dict(path="hello.txt", query="second"))
        self.assertEqual(len(found), 10)
        self.assertEqual(found[0], dict(offset=8, line=2, text="second\r\n"))
        self.review.assert_called_once()
        self.assertFalse(reviewer.reads)

    def test_create_requires_approval_and_never_overwrites(self):
        args = {"path":"new.txt", "text":"new contents"}
        self.review.return_value = False
        with self.assertRaises(Refused):
            self.actions.perform("create_file", args)
        self.assertFalse((self.root / "new.txt").exists())
        self.review.return_value = True
        self.actions.perform("create_file", args)
        with self.assertRaises(FileExistsError):
            self.actions.perform("create_file", dict(args, text="other"))
        self.assertEqual((self.root / "new.txt").read_text(), args["text"])

    def test_subagents_cannot_mutate_and_share_stop_on_denial(self):
        reviewer = self.actions.reviewer("Test reviewer")
        for name in ("create_file", "edit_file", "run_cli"):
            with self.assertRaises(Refused):
                reviewer.perform(name, {})
        self.review.assert_not_called()
        self.review.return_value = False
        with self.assertRaises(Refused):
            reviewer.perform("list_files", {})
        with self.assertRaises(Refused):
            self.read()
        self.review.assert_called_once()

    def test_checkpoint_is_single_use_and_stops_before_lead(self):
        import app
        import threading
        import pi_document
        from unittest.mock import patch
        for choice in ("stop", "continue"):
            checkpoint = app.TeamCheckpoint()
            lead = Actions(None, "local:lead", None)
            def pause(notes):
                self.assertIn("Review complete", notes[0])
                decision = dict(token=checkpoint.token, decision=choice, direction="Prefer Saturday")
                self.assertFalse(checkpoint.decide(dict(decision, token="stale")))
                self.assertFalse(checkpoint.decide(dict(decision, direction="x"*501)))
                self.assertTrue(checkpoint.decide(decision))
                self.assertFalse(checkpoint.decide(decision))
                return checkpoint.wait(lead.stopped)
            lead.pause_before_lead = pause
            agent = dict(provider="magnitude", modelId="local:A", task="Check dates")
            body = dict(provider="magnitude", modelId="local:lead", prompt="Plan", maxTokens=100,
                        cli=False, workflow="chat", team=dict(parallel=1, agents=[agent]))
            with patch("providers.relay_stage", return_value=dict(text="Review complete")) as call:
                if choice == "stop":
                    with self.assertRaises(Refused):
                        pi_document.agent_stage(body, lead)
                    self.assertEqual(call.call_count, 1)
                else:
                    pi_document.agent_stage(body, lead)
                    self.assertEqual(call.call_count, 2)
                    self.assertIn("Prefer Saturday", call.call_args.args[2])
        stopped = threading.Event()
        stopped.set()
        with self.assertRaises(Refused):
            app.TeamCheckpoint().wait(stopped)

    def test_chat_checkpoint_resumes_only_the_local_lead(self):
        from unittest.mock import patch
        import pi_document
        lead = Actions(None, "local:lead", None)
        team = dict(resume=["Compare dates"], agents=[], direction="Prefer Saturday")
        body = dict(provider="magnitude", modelId="local:lead", prompt="Plan a picnic", maxTokens=100,
                    cli=False, workflow="chat", team=team)
        with patch("providers.relay_stage", return_value={"text":"Done"}) as call:
            self.assertEqual(pi_document.agent_stage(body, lead)["text"], "Done")
            self.assertIn("Compare dates", call.call_args.args[2])
            self.assertIn("Prefer Saturday", call.call_args.args[2])
            self.assertTrue(call.call_args.kwargs["strict_zero_cost"])
            for change in [dict(resume=[]), dict(resume=["x"]*7), dict(resume=["a"*2201]),
                           dict(direction="x"*501), dict(agents=[{}]), dict(project="folder")]:
                with self.assertRaises(pi_document.EditError):
                    pi_document.agent_stage(dict(body, team=dict(team, **change)), lead)
            with self.assertRaises(pi_document.EditError):
                pi_document.agent_stage(dict(body, workflow="implement"), self.actions)
            self.assertEqual(call.call_count, 1)

    def test_project_resume_rechecks_files_and_never_replays_actions(self):
        import pi_document
        from unittest.mock import patch
        worker = self.actions.reviewer("Review")
        worker.perform("search_file", dict(path="hello.txt", query="second"))
        worker.perform("list_files", {})
        team = dict(resume=["Check line two"], agents=[], direction="Plan only",
                    stamp=worker.project_stamp(), versions=worker.versions)
        body = dict(provider="ssd", modelId="local:lead", prompt="Review", maxTokens=100,
                    cli=True, workflow="review", team=team)
        def fresh():
            return Actions(Folder(self.root, self.review), "local:lead", None)
        with patch.object(pi_document, "_interactive_stage", return_value={"text":"Done"}) as call:
            lead = fresh()
            self.assertNotEqual(worker.folder.token, lead.folder.token)
            self.assertEqual(pi_document.agent_stage(body, lead)["text"], "Done")
            self.assertTrue(lead.read_only)
            for action in ("edit_file", "run_cli", "create_file"):
                with self.assertRaises(Refused):
                    lead.perform(action, self.edit)
            self.review.return_value = False
            with self.assertRaises(Refused):
                pi_document.agent_stage(body, fresh())
            self.review.return_value = True
            with self.assertRaises(Refused):
                pi_document.agent_stage(dict(body, team=dict(team, stamp="0"*64)), fresh())
            with self.assertRaises(pi_document.EditError):
                pi_document.agent_stage(dict(body, workflow="implement"), fresh())
            self.file.write_text("changed")
            with self.assertRaisesRegex(Refused, "Stale"):
                pi_document.agent_stage(body, fresh())
            self.assertEqual(self.file.read_text(), "changed")
            self.file.unlink()
            with self.assertRaisesRegex(Refused, "Stale"):
                pi_document.agent_stage(body, fresh())
            self.assertEqual(call.call_count, 1)

    def test_project_checkpoint_filters_notes_and_only_reduces_access(self):
        from unittest.mock import patch
        import app
        import pi_document
        for workflow, decision in [("implement", "plan"), ("implement", "build"), ("review", "continue")]:
            lead = Actions(self.actions.folder, "local:lead", None)
            def pause(notes):
                checkpoint = app.TeamCheckpoint(workflow, len(notes))
                choice = dict(token=checkpoint.token, decision=decision, direction="Check dates", include=[True, False])
                self.assertFalse(checkpoint.decide(dict(choice, include=[1,0])))
                self.assertFalse(checkpoint.decide(dict(choice, decision="build" if workflow=="review" else "continue")))
                self.assertTrue(checkpoint.decide(choice))
                return checkpoint.wait(lead.stopped)
            lead.pause_before_lead = pause
            def reply(body, actor):
                if actor is lead:
                    self.assertEqual(actor.read_only, decision != "build")
                    self.assertIn("Check dates", body["prompt"])
                    self.assertIn("include this", body["prompt"])
                    self.assertNotIn("omit this", body["prompt"])
                    return dict(text="Done")
                return dict(text="omit this" if actor.index else "include this")
            with patch.object(pi_document, "_interactive_stage", side_effect=reply):
                pi_document.agent_stage(dict(provider="ssd", modelId="local:lead", prompt="Test",
                                             workflow=workflow, maxTokens=100), lead)

    def test_team_redistributes_unused_finding_space(self):
        from unittest.mock import patch
        import pi_document
        lead = Actions(None, "local:lead", None)
        finding = "x" * 360 + " important conclusion"
        rows = [dict(provider="magnitude", modelId="local:" + name, task="Check " + name) for name in "ABCDEF"]
        body = dict(provider="magnitude", modelId="local:lead", prompt="Compare", maxTokens=320,
                    cli=False, workflow="chat", team=dict(parallel=2, agents=rows))

        def reply(provider, model, prompt, *args, **kwargs):
            if model == "local:lead":
                self.assertIn(finding, prompt)
            return dict(text=finding if model == "local:C" else "OK")

        with patch("providers.relay_stage", side_effect=reply):
            pi_document.agent_stage(body, lead)

    def test_maximum_team_prompt_keeps_every_approved_excerpt(self):
        from unittest.mock import patch
        import pi_document
        lead = Actions(None, "local:lead", None)
        symbol = chr(0x1F680)
        rows = [dict(provider="magnitude", modelId="local:" + name, task=symbol*80) for name in "ABCDEF"]
        body = dict(provider="magnitude", modelId="local:lead", prompt="x"*12000, maxTokens=320,
                    cli=False, workflow="chat", team=dict(parallel=2, agents=rows))
        approved = []

        def checkpoint(notes):
            approved.extend(notes)
            return "continue", symbol*500, [True]*6

        def reply(provider, model, prompt, *args, **kwargs):
            if model == "local:lead":
                self.assertLessEqual(len(prompt.encode()), 16384)
                self.assertIn(symbol*500, prompt)
                self.assertEqual(len(approved), 6)
                self.assertTrue(prompt.endswith("\n".join(approved)))
                for name, note in zip("ABCDEF", approved):
                    self.assertIn(name + symbol, note)
                    self.assertTrue(note.endswith("…"))
            return dict(text=model[-1] + symbol*400)

        lead.pause_before_lead = checkpoint
        with patch("providers.relay_stage", side_effect=reply):
            pi_document.agent_stage(body, lead)

    def test_chat_team_has_no_folder_or_project_actions(self):
        import threading
        from unittest.mock import patch
        import pi_document
        lead = Actions(None, "local:lead", None)
        events = []
        lead.on_progress = lambda *event: events.append(event)
        barrier = threading.Barrier(2, timeout=4)
        def reply(provider, model, prompt, limit, stage, **kwargs):
            self.assertEqual((provider, stage, kwargs["strict_zero_cost"]), ("magnitude", "reply", True))
            self.assertNotIn("project", prompt.lower())
            if model == "local:lead":
                self.assertIn("answer A", prompt)
                self.assertIn("answer B", prompt)
                return dict(text="Combined")
            barrier.wait()
            return dict(text="answer " + model[-1])
        rows = [dict(provider="magnitude", modelId="local:" + name, task="Consider " + name) for name in "AB"]
        body = dict(provider="magnitude", modelId="local:lead", prompt="Plan a picnic", maxTokens=100,
                    cli=False, workflow="chat", team=dict(parallel=2, agents=rows))
        with patch("providers.relay_stage", side_effect=reply) as call:
            result = pi_document.agent_stage(body, lead)
            self.assertEqual(result["text"], "Combined")
            self.assertEqual(len(lead.audit), 2)
            self.assertEqual({i for i, phase, _ in events if phase == "done"}, {-1, 0, 1})
            for change in [dict(cli=True), dict(document="data"), dict(workflow="implement"),
                           dict(workflow="review"), dict(team=None)]:
                with self.assertRaises(pi_document.EditError):
                    pi_document.agent_stage(dict(body, **change), lead)
            with self.assertRaises(pi_document.EditError):
                pi_document.agent_stage(body, self.actions)
            self.assertEqual(call.call_count, 3)
        for actor in [lead, lead.reviewer("reviewer")]:
            with self.assertRaises(Refused):
                actor.perform("list_files", {"path":"."})
        self.review.assert_not_called()

    def test_parallel_review_and_single_lead(self):
        import threading
        from unittest.mock import patch
        import pi_document
        barrier = threading.Barrier(2, timeout=5)
        def stage(body, actions):
            if actions is self.actions:
                self.assertTrue(actions.read_only)
                self.assertIn("Code reviewer: found", body["prompt"])
                self.assertIn("Test reviewer: found", body["prompt"])
                self.assertFalse(actions.reads)
            else:
                barrier.wait()
                actions.perform("read_file", {"path":"hello.txt"})
            return dict(text="found", input_tokens=3, output_tokens=5)
        with patch.object(pi_document, "_interactive_stage", side_effect=stage):
            result = pi_document.agent_stage(dict(provider="ssd", modelId="local:test", prompt="test",
                                                 workflow="review", maxTokens=100), self.actions)
        self.assertEqual(result["input_tokens"], 9)
        self.assertEqual(result["output_tokens"], 15)
        self.assertEqual(len(self.actions.audit), 4)
        self.assertEqual(self.review.call_count, 2)

    def test_team_uses_assigned_models_limit_and_independent_action_budgets(self):
        import threading
        from unittest.mock import patch
        import pi_document
        events = []
        self.actions.on_progress = lambda *event: events.append(event)
        team = {"parallel":2, "agents":[
            {"task":"Review logic", "modelId":"local:ram", "provider":"magnitude"},
            {"task":"Review tests", "modelId":"other:7b", "expectedDigest":"sha256:"+"a"*64},
            {"task":"Review docs", "modelId":"other:7b", "expectedDigest":"sha256:"+"a"*64},
        ]}
        barrier = threading.Barrier(2, timeout=5)
        def stage(body, actions):
            if actions is self.actions:
                self.assertEqual(body["modelId"], "local:lead")
                self.assertEqual(actions.action_count, 0)
                self.assertTrue(all("note " + str(i) in body["prompt"] for i in range(3)))
                actions.perform("create_file", {"path":"test.py", "text":"# reviewed"})
                return {"text":"built"}
            i = actions.index
            self.assertTrue(actions.read_only)
            self.assertIn(team["agents"][i]["task"], body["prompt"])
            for key in ("modelId","provider","expectedDigest"):
                self.assertEqual(body.get(key), team["agents"][i].get(key))
            self.assertIn(body["modelId"],actions.model)
            if i < 2:
                barrier.wait()
            else:
                self.assertTrue(any(e[1] == "done" for e in events))
            actions.perform("read_file", {"path":"hello.txt"})
            return {"text":"note "+str(i)}
        with patch.object(pi_document, "_interactive_stage", side_effect=stage):
            pi_document.agent_stage(dict(provider="ssd", modelId="local:lead", prompt="test",
                                         workflow="implement", team=team, maxTokens=100), self.actions)
        for i in range(3):
            self.assertIn((i,"approval",0), events)
            self.assertIn((i,"done",1), events)
        self.assertEqual(events[-1], (-1,"done",1))
        self.assertEqual((self.root / "test.py").read_text(), "# reviewed")

    def test_team_failure_or_denial_stops_queued_work_and_lead(self):
        from unittest.mock import patch
        import pi_document
        for denied in (True, False):
            lead = Actions(self.actions.folder, "fixture", "node")
            phases = []
            lead.on_progress = lambda i, phase, tools: phases.append((i,phase))
            def stage(body, actions):
                if denied:
                    self.review.return_value = False
                    actions.perform("read_file", {"path":"hello.txt"})
                raise pi_document.EditError("Model stopped.")
            team = {"parallel":1,"agents":[dict(task="Check",provider="ssd",modelId="local:test")]*3}
            with patch.object(pi_document, "_interactive_stage", side_effect=stage) as run:
                with self.assertRaises(Refused if denied else pi_document.EditError):
                    pi_document.agent_stage(dict(provider="ssd", modelId="local:lead", prompt="test",
                                                 workflow="implement", team=team, maxTokens=100), lead)
                self.assertEqual(run.call_count, 1)
                self.assertIn((0, "stopped" if denied else "failed"), phases)
                self.assertIn((2, "stopped"), phases)
                self.assertNotIn((-1, "running"), phases)

    def test_truncated_review_cannot_start_build(self):
        from unittest.mock import patch
        import pi_document
        team = {"parallel": 1, "agents": [dict(task="Review", provider="ssd", modelId="local:test")]}
        with patch.object(pi_document, "_interactive_stage", return_value={
            "text": "unfinished findings", "stop_reason": "output-limit"
        }) as stage:
            with self.assertRaisesRegex(pi_document.EditError, "reply limit"):
                pi_document.agent_stage(dict(provider="ssd", modelId="local:lead", prompt="test",
                                             workflow="implement", team=team, maxTokens=100), self.actions)
            stage.assert_called_once()
            self.review.assert_not_called()

    def test_rejects_bad_team_before_work(self):
        from unittest.mock import patch
        import pi_document
        row = dict(provider="ssd", modelId="local:test", task="Review")
        body = dict(provider="ssd", modelId="local:test",prompt="test",workflow="review",maxTokens=100)
        with patch.object(pi_document, "_interactive_stage") as run:
            for team in [
                dict(parallel=1, agents=[]), dict(parallel=1, agents=[row]*7),
                dict(parallel=True, agents=[row]), dict(parallel=2, agents=[row]),
                *[dict(parallel=1, agents=[dict(row, **change)]) for change in (
                    {"task":" "}, {"task":"x"*2001}, {"provider":"gemini"}, {"apiKey":"bad"},
                    {"modelId":"abc"}, {"expectedDigest":"a"*64}, {"readOnly":False})],
            ]:
                with self.subTest(team=team), self.assertRaises(pi_document.EditError):
                    pi_document.agent_stage(dict(body, team=team), self.actions)
            run.assert_not_called()

    def test_no_overwrite_after_external_change(self):
        self.read()
        self.review.side_effect = lambda *_: self.file.write_text("other") > 0
        with self.assertRaises(Refused):
            self.actions.perform("edit_file", self.edit)
        self.assertEqual(self.file.read_text(), "other")

    def test_bounded_paths_and_commands(self):
        for path in ["../outside.txt", "a/../hello.txt", "C:/outside.txt", "a\\hello.txt", "CON.txt",
                     ".env", ".git/config", "secret.txt", "file.txt:stream"]:
            with self.subTest(path=path), self.assertRaises((projects.ProjectError, Refused)):
                self.actions.perform("read_file", {"path":path})
        for cmd in ["npm test && dir", "node --eval", "git push", "npm run build\n"]:
            with self.subTest(cmd=cmd), self.assertRaises(Refused):
                self.actions.perform("run_cli", {"command":cmd})
        self.review.assert_not_called()

    def test_hard_links_filtered_and_edits_preserve_crlf(self):
        (self.root / "duplicate.txt").hardlink_to(self.file)
        with self.assertRaises(Refused):
            self.read()
        (self.root / "duplicate.txt").unlink()
        self.read()
        self.actions.perform("edit_file", self.edit)
        self.assertEqual(self.file.read_bytes(), b"first\r\nlast\r\n")
        self.assertEqual(self.actions.audit, ["Read hello.txt","Edited hello.txt"])
