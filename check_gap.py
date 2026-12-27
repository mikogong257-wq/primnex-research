"""Offline agreement check. Run with Python 3.10+ and Node 24."""
import json
import subprocess
from pathlib import Path
import gap_oracle

def main():
    folder=Path(__file__).resolve().parent
    expected=json.loads((folder/'gap_counts.json').read_text(encoding='utf8'))
    def run(name):
        raw=subprocess.check_output(['node',str(folder/name)],cwd=folder,timeout=30)
        return json.loads(raw)
    js=run('gap_events.cjs')
    py=gap_oracle.evaluate()
    if js!=py or js!=expected['events']:
        raise SystemExit('Different event decisions or counts. Inspect both arms.')
    ui=run('gap_labels.cjs')
    if ui!=expected['labels']:
        raise SystemExit('Notice fixture mismatch')
    for i,label in enumerate(['reference','candidate']):
        arm=js[i]
        print(label,arm['n'],'schedules | early',arm['early'],'| repeated key approvals',arm['repeat'],
              '| later button',arm['later'],'| stale hints',ui[i]['late'])
    print('PASS (virtual events only)')

if __name__=='__main__':main()

