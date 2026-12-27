"""Run the review console interactively or produce paced, silent screen captures."""
import argparse,subprocess,shutil,tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from demo import states
from run import root
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('project',choices=['friday','opensky'])
    ap.add_argument('--record',action='store_true')
    ap.add_argument('--chrome',help='Chrome executable (defaults to Playwright Chromium)')
    args=ap.parse_args()
    name=args.project
    project,n=('FRIDAY   /   RECEIPT RECOVERY',6) if name=='friday' else ('OPENSKY UX   /   PENDING SPEECH',5)
    with sync_playwright() as p,tempfile.TemporaryDirectory() as t:
        captures=Path(t)
        frames=iter(enumerate(states(name,captures),1))
        def step():
            i,data=next(frames)
            return [project,i,n,data]
        browser=p.chromium.launch(executable_path=args.chrome,headless=args.record)
        page=browser.new_page(viewport={'width':1280,'height':720},offline=True)
        page.expose_function('nextStep',step)
        page.set_content((root/'console.html').read_text('utf8'))
        page.evaluate('advance()')
        if args.record:
            for i in range(1,n+1):
                if i>1:page.click('button')
                page.wait_for_selector(f'body[data-step="{i}"]',timeout=15000)
                assert page.evaluate('document.body.scrollHeight<=720 && document.body.scrollWidth<=1280')
                page.screenshot(path=captures/f'{i}.png')
                if i==n-1:shutil.copyfile(captures/f'{i}.png',root/(name+'.png'))
        else:
            page.wait_for_event('close',timeout=0)
        browser.close()
        if args.record:
            subprocess.run(['ffmpeg','-loglevel','error','-y','-framerate','1/6','-start_number','1','-i',str(captures/'%d.png'),'-vf','fps=24,format=yuv420p','-c:v','libx264','-threads','3','-crf','17','-movflags','+faststart',str(root/(name+'.mp4'))],check=True)
if __name__=='__main__':main()

