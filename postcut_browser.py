"""Local two-button prototype. No installed assistant, external action or audio."""
from playwright.sync_api import sync_playwright
import csv, os, io, sys
from pathlib import Path
root=Path(__file__).resolve().parent
# HTML buttons keep their native activation behavior. Only click commits.
html="""<!doctype html><html lang="en"><meta charset="utf-8"><title>Replay</title>
<h1 tabindex="-1" id="question">Confirm the preview?</h1>
<button id="approve">Confirm</button><button id="cancel">Cancel</button>
<output id="state">pending</output>
<script>
const yes=document.getElementById('approve'), no=document.getElementById('cancel');
let time, start, clicks, repeats, policy, decision, armed, initial;
function reset(mode) {
    policy=mode; time=0; start=0; clicks=0; repeats=0; decision='pending'; armed=false;
    document.getElementById('state').value=decision;
    document.getElementById('question').focus();
}
function finish(x) {
    if(decision==='pending') decision=x;
    document.getElementById('state').value=decision;
}
function clock(t){time=t}
yes.addEventListener('click',()=>{clicks++; if(time-start>=400)finish('allow')});
no.addEventListener('click',()=>finish('no'));
document.addEventListener('keydown',e=>{
    if(e.repeat)repeats++;
    if(e.key==='Escape')finish('no');
    if(e.key==='F8'){e.preventDefault();return}  // shortcut disabled throughout
    if(policy==='native'||e.target!==yes||!['Enter',' '].includes(e.key))return;
    if(e.repeat||time-start<400){e.preventDefault();return}
    if(e.key===' ')armed=true;
});
document.addEventListener('keyup',e=>{
    if(e.key===' ' && policy==='fresh' && e.target===yes && !armed)e.preventDefault();
    if(e.key===' ')armed=false;
});
yes.addEventListener('blur',()=>{armed=false});
</script></html>"""
def trial(p,mode,d,case):
    ev=p.evaluate
    ev('m=>reset(m)',mode)
    kb=p.keyboard
    def clock(x):ev('t=>clock(t)',x)
    def tab():
        kb.press('Tab')
        assert ev("document.activeElement.id")=='approve'
    clock(d)
    if case=='shortcut':
        kb.press('F8')
    elif case=='cancel':
        tab();kb.press('Tab');kb.press('Enter')
    elif case=='escape':
        kb.press('Escape')
    elif case in ('Enter','Space'):
        tab();kb.press(case)
    elif case=='repeat_enter':
        tab();clock(399);kb.down('Enter');clock(d);kb.down('Enter');kb.up('Enter')
    elif case=='span_space':
        tab();clock(399);kb.down('Space');clock(d);kb.up('Space')
    elif case=='retry_enter':
        tab();clock(399);kb.press('Enter');clock(d);kb.press('Enter')
    elif case=='retry_space':
        tab();clock(399);kb.press('Space');clock(d);kb.press('Space')
    else:raise ValueError(case)
    return ev('[decision,clicks,repeats]')
def main():
    assert sys.argv[1:] in ([],['--write'])
    with sync_playwright() as pw:
        opts={'headless':True,'args':['--disable-gpu','--disable-breakpad','--disable-crash-reporter']}
        if os.getenv('CHROME_PATH'):opts['executable_path']=os.environ['CHROME_PATH']
        b=pw.chromium.launch(**opts)
        print('Chromium',b.version)
        p=b.new_page()
        p.set_content(html)
        rows=[]
        for mode in ('native','fresh'):
            for case in ('shortcut','cancel','escape','Enter','Space','repeat_enter','span_space','retry_enter','retry_space'):
                for d in ([0,399,400,401,800] if '_' not in case else [400,401,800]):
                    v,c,r=trial(p,mode,d,case)
                    rows.append([mode,case,d,v,c,r])
                    print(mode,case,d,v,c,r)
        b.close()
    buffer=io.StringIO()
    csv.writer(buffer,lineterminator='\n').writerows([['mode','sequence','ms','decision','clicks','repeats'],*rows])
    path=root/'postcut_browser.csv'
    if sys.argv[1:]==['--write']:path.write_bytes(buffer.getvalue().encode())
    else:assert buffer.getvalue().encode()==path.read_bytes()
if __name__=='__main__':main()
