"""Offline voice safety through the shipped file:// entry point (no hardware)."""
import argparse
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

WEB = Path(__file__).resolve().parents[1]


def run(entry):
    uri = entry.resolve().as_uri()
    errors = []
    with sync_playwright() as pw:
        exe = os.getenv("PLAYWRIGHT_CHROMIUM_EXECUTABLE")
        if not exe and os.name == "nt":
            edge = Path(os.getenv("PROGRAMFILES(X86)", "C:/Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe"
            if edge.is_file():
                exe = str(edge)
        browser = pw.chromium.launch(headless=True, executable_path=exe or None)
        ctx = browser.new_context()
        ctx.route("http://**/*", lambda route: route.abort())
        ctx.route("https://**/*", lambda route: route.abort())
        # A getUserMedia caller would receive a completely silent audio track.
        # Since file mode has no ASR, there must not even be a device request.
        ctx.add_init_script("""
            window.mediaRequests = 0;
            const devices = {
              async getUserMedia() {
                ++window.mediaRequests;
                const ac = new AudioContext();
                return ac.createMediaStreamDestination().stream;
              }
            };
            Object.defineProperty(navigator, 'mediaDevices', {value:devices});
        """)
        page = ctx.new_page()
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(uri + "#/choose/mock/Q001")
        expect(page.get_by_role("heading", name="模拟口答暂不可用")).to_be_visible()
        expect(page.get_by_text("不会开启麦克风或代填答案。", exact=False)).to_be_visible()
        assert not page.locator("[data-action=check-mic], [data-action=record], #start-practice").count()
        assert page.evaluate("localStorage.getItem('lingnan-interview-v1')") is None

        page.get_by_role("link", name="开始随机文字练习").click()
        page.select_option("[name=demo_question]", "Q001")
        page.click("#start-practice")
        expect(page.locator("[data-action=input-voice]")).to_be_disabled()
        initial, revision = "财政支出增加。", "财政支出增加，在给定条件下影响利率和投资。"
        page.fill("#answer-text", initial)
        page.click("form[data-form=answer] button[type=submit]")
        expect(page.locator(".followup")).to_be_visible()
        page.fill("#answer-text", revision)
        page.click("form[data-form=answer] button[type=submit]")
        expect(page.get_by_role("heading", name="练习复盘")).to_be_visible()
        completed = page.evaluate("Object.values(JSON.parse(localStorage.getItem('lingnan-interview-v1')).records)")
        assert len(completed) == 1 and completed[0]["stage"] == "complete"
        assert completed[0]["answers"] == {
            "initial": {"input": "text", "text": initial}, "revision": {"input": "text", "text": revision}
        }
        page.goto(uri + "#/choose/topic")
        expect(page.get_by_text("本场可用文字作答。", exact=False)).to_be_visible()
        assert page.evaluate("window.mediaRequests") == 0

        # An interrupted session saved by the old offline demo must be exitable,
        # not resumed by the page's normal running-stage auto-recovery.
        page.evaluate("""() => {
          const key='lingnan-interview-v1', s=JSON.parse(localStorage.getItem(key));
          const sample = Object.values(s.records)[0];
          s.records['legacy'] = {...sample, id:'legacy', mode:'mock', stage:'revision_running',
            completedAt:null, feedback:null, answers:{initial:{text:'旧版示例',input:'voice',demo:true},
            revision:{text:'旧版示例',input:'voice',demo:true}}, locked:{}, drafts:{}};
          localStorage.setItem(key, JSON.stringify(s));
        }""")
        page.goto(uri + "#/session/legacy")
        page.reload()
        expect(page.locator("#answer")).to_contain_text("旧版模拟口答不能继续")
        page.get_by_role("button", name="结束本轮").click()
        records = page.evaluate("JSON.parse(localStorage.getItem('lingnan-interview-v1')).records")
        assert records["legacy"]["stage"] == "abandoned" and not records["legacy"]["completedAt"]
        assert sum(r["stage"] == "complete" for r in records.values()) == 1
        assert page.evaluate("window.mediaRequests") == 0
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--entry", type=Path, default=WEB / "index.html")
    run(cli.parse_args().entry)
    print("PASS: offline oral disabled before device access, Q001 text round trip, topic fallback, legacy exit")
