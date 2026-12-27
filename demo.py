"""Offline demo console. The two generators run the modules under test."""
import sys, json, tempfile
from pathlib import Path
from run import veto
from handoff_demo import CalendarLab,ReceiptJournal

def friday(tmp):
    db=tmp/'receipt.db'
    lab=CalendarLab(db)
    def result(title,en,caption,detail):
        s=lab.status()['state']
        disk=ReceiptJournal(db).history()[0]['state']
        assert s==disk
        return [title,en,caption,[('Body packets',sum(b for _,b in lab.transcript)),('Receipt queries',sum(op=='receipt' for op,_ in lab.transcript)),('SQLite state',disk)],detail]
    yield ['回执丢了，还要重发吗？','When the reply gets lost','在内存中启动电脑和手机两端。日程内容虚构，使用临时 SQLite 账本。',[('PC','Sender'),('Phone','Inbox'),('Transport','In memory')],lab.notice.splitlines()[0]+'   /   '+lab.notice.splitlines()[2]]
    lab.offer(lose_reply=True)
    assert '仅本机保留' not in lab.phone.inspect(lab.key)
    yield result('手机收到，电脑还不知道','Drop the first acknowledgement','手机收到了预览，测试器丢掉了返回包。电脑保留未知状态。',lab.phone.inspect(lab.key).replace('\n','   /   '))
    lab.decide(accept=True)
    status=lab.pc.stop_waiting(lab.key)
    yield result('停止等待不会撤回预览','Stop waiting after acceptance','手机端已选择接收。电脑端没有收到新证据，依旧不能宣称成功。',status['message'])
    lab.check_receipt(lose_reply=True)
    yield result('第一次查询也丢了','Drop one receipt reply','原会话再次收不到答复。查询包没有携带日程正文。',str(lab.transcript))
    lab.check_receipt()
    assert lab.status()['state']=='accepted'
    yield result('只查回执，正文仍只发一次','Recover the original receipt','重新打开数据库核对接收状态。这里只确认预览已接收，未写入日历。',str(lab.transcript))
    query=lab.map_input(confirmed=True)
    yield result('另行确认地点','Separate confirmation for the map preview','额外确认后才生成地图输入预览。没有启动导航或操作真实设备。','Map preview   /   '+query['query'])

def sky():
    yield ['点击后才听到“取消”','What if the veto arrives late?','运行确认卡片和监听代码。使用虚拟时钟、合成帧和预设转写，禁用真实操作。',[('Rates','4'),('Inputs','2'),('Scenarios','25')],'4 rates × 2 gestures × 2 policies × 25 schedules = 400 per arm']
    for i,arm in enumerate(['baseline','settle','guarded']):
        rows=list(veto(arm))
        conflict=[r for r in rows if r['group']=='conflict']
        early=[r for r in rows if r['scenario']=='early' and r['gesture']=='key']
        ordinary=[r for r in rows if r['group']=='ordinary']
        example=next(r for r in rows if r['scenario']=='pending' and r['hz']==16000 and r['gesture']=='button' and r['manual_only']==0)
        count=lambda group:str(sum(r['outcome']=='allow' for r in group))+' / '+str(len(group))
        yield [['先看原有逻辑','只统一等待时间','再检查语音是否待处理'][i],['Baseline review','Timing check alone','Timing and pending speech'][i],
          ['模拟转写尚未返回时的手动确认。统计卡片返回允许的次数。','提前的快捷键被拦住了，但稳定时间过后仍会出现冲突。','丢弃冲突手势，继续等待语音否决。安静和无监听的正常对照仍能确认。'][i],
          [('Conflict allows',count(conflict)),('Early keys',str(sum(1-r['held'] for r in early))+' / 8'),('Normal allows',count(ordinary))],
          '16 kHz   /   button   /   pending   /   held = '+str(example['held'])+'   /   outcome = '+example['outcome']]
    renew=[r for r in rows if r['group']=='renew']
    yield ['旧点击不会自动补发','A fresh gesture is required','语音不清、转写失败、迟到的同意或短促声音都可能增加一步操作。这是交互代价。',[('Renewal cases',len(renew)),('Fresh gestures',sum(r['fresh'] for r in renew)),('Auto replay',sum(r['outcome']=='allow' and not r['fresh'] for r in renew))],'Synthetic event schedules only   /   No microphone or desktop action']

def states(which,tmp):
    return friday(tmp) if which=='friday' else sky()

if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument('project',choices=['friday','opensky'])
    ap.add_argument('--step',action='store_true')
    args=ap.parse_args()
    with tempfile.TemporaryDirectory() as t:
        for i,state in enumerate(states(args.project,Path(t)),1):
            title,en,note,metrics,trace=state
            print(f'\n{i}. {title}  |  {en}\n{note}')
            for k,v in metrics:print(f'  {k:20} {v}')
            print('  '+trace)
            if args.step:input('Enter > ')

