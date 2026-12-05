"""Optional scripted-replay UI regression. Run from the project folder."""
import argparse
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import create_app
from monitor import Monitor
from sources import Replay
from werkzeug.serving import make_server

def run(executable):
    from playwright.sync_api import sync_playwright
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as browser_driver:
        monitor=Monitor(Replay,"browser-check","Review replay",folder,True)
        monitor.open()
        server=make_server("127.0.0.1",0,create_app(monitor),threaded=True)
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            browser=browser_driver.chromium.launch(executable_path=executable)
            page=browser.new_page()
            errors=[]
            page.on("pageerror",lambda error: errors.append(str(error)))
            page.goto(f"http://127.0.0.1:{server.server_port}")
            page.wait_for_function("document.querySelector('#phase').textContent==='Ready'")
            page.click("#draw")
            box=page.locator("#frame").bounding_box()
            for x,y in ((.7,.3),(.9,.8)):
                page.mouse.click(box["x"]+x*box["width"],box["y"]+y*box["height"])
            page.click("#save")
            page.click("#start")
            page.wait_for_function("document.querySelector('#phase').textContent==='Ended'",timeout=45000)
            assert page.locator("#total").inner_text()=="3"
            assert page.locator("#rows tr").count()==3
            assert page.locator("#event").inner_text()=="Possible fall"
            assert not errors,errors
            page.click("#open")
            page.wait_for_function("document.querySelector('#phase').textContent==='Ready'")
            browser.close()
            print("Browser checks passed.")
        finally:
            server.shutdown()
            thread.join()
            monitor.stop()
            monitor.thread.join(5)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--executable",help="Optional path to a local Chromium executable")
    run(parser.parse_args().executable)
