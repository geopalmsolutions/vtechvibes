"""Verify the actual Vibes ARM program, bundled game, package and icon reader."""
import argparse
import json
from pathlib import Path
import struct
from build_vibes import validate
from decode_freedraw import ROOT
from verify_game import Watch, FRAME, png, verify_core
from verify_launcher_icons import verify_reader
import verify_2048
import verify_touch_firmware
import verify_bitfall
import verify_continuous_touch

EXPECTED_GROUPS=47

HOME=0x5000010e
def touch(x,y,pressed=True): return (0x31000000 if pressed else 0x33000000)|(y<<12)|x


class LauncherWatch(Watch):
    def __init__(self, folder, events=None, **kwargs):
        super().__init__(folder,**kwargs)
        self.events={frame:list(queue) for frame,queue in (events or {}).items()}
        self.snapshots={}
        self.capture_at=set(range(12))

    def launcher(self):
        return struct.unpack('<iiI',self.uc.mem_read(self.symbols['vibes']['address'],12))

    def poll_event(self):
        if self.frame_count>15: raise AssertionError('Scripted app loop did not exit')
        queue=self.events.get(self.frame_count,[])
        return queue.pop(0) if queue else 0

    def api(self,uc,address,size,name):
        if name=='event_flush': self.events.pop(self.frame_count,None)
        if name=='present': self.snapshots[self.frame_count]=(self.launcher(),self.state())
        return super().api(uc,address,size,name)


class FirmwareSwipeWatch(LauncherWatch):
    def __init__(self,folder,case):
        event=case['event']; self.injected=False; self.tile_snapshots={}
        super().__init__(folder,events={1:[touch(90,105)],2:[touch(64,60)],
            3:[touch(*case['start'])],4:[event,event & ~0x1000],
            5:[touch(*case['end'],False)],6:[0x30000000],
            7:[touch(127,127,False),event],8:[HOME],9:[HOME]})

    def poll_event(self):
        if self.frame_count==3 and not self.injected:
            # Inject data only: recursively entering Unicorn from an API hook is invalid.
            verify_2048.set_state(self,cells=[1]+[0]*14+[1],score=0,state=0,tracking=0,handled=0,won=0)
            self.injected=True
        return super().poll_event()

    def api(self,uc,address,size,name):
        if name=='present': self.tile_snapshots[self.frame_count]=verify_2048.state(self)
        return super().api(uc,address,size,name)


def verify_native_swipes(folder,firmware):
    for case in firmware['cases']:
        watch=FirmwareSwipeWatch(folder,case)
        assert watch.call('app_entry',0)==0xf0a10000
        before=watch.tile_snapshots[3]['cells']; after=watch.tile_snapshots[4]['cells']
        assert before!=after and sum(value!=0 for value in after)==3, case['name']
        assert watch.tile_snapshots[5]['cells']==after==watch.tile_snapshots[7]['cells']
        assert watch.tile_snapshots[6]['tracking']==watch.tile_snapshots[6]['handled']==0
    watch=LauncherWatch(folder)
    watch.call('vibes_reset'); watch.call('vibes_swipe',0)
    assert watch.launcher()==(-1,0,0)
    watch.call('vibes_touch',90,105,1); watch.call('vibes_touch',64,60,1)
    verify_2048.board(watch,[1,1])
    watch.call('vibes_touch',100,64,1); watch.call('vibes_touch',20,64,0)
    moved=verify_2048.state(watch)
    watch.call('vibes_swipe',0)
    assert verify_2048.state(watch)==moved  # Raw movement and native recognition are one gesture.
    watch.call('vibes_touch',0,0,2)
    watch.call('vibes_touch',20,64,1); watch.call('vibes_swipe',1)
    assert verify_2048.state(watch)['cells']!=moved['cells']  # New swipe rearms after release.
    watch.call('vibes_home'); watch.call('vibes_touch',20,105,1); watch.call('vibes_touch',64,60,1)
    assert watch.state()['state']==0
    watch.call('vibes_touch',0,0,2); watch.call('vibes_swipe',0)
    assert watch.state()['state']==0  # Release and swipe must not launch Brick Breaker's ball.
    return ['reference ARM classifier emits the verified four native swipe event codes',
            'all four real classifier events move 2048 through the complete app loop',
            'native repeats, mixed raw events, release and new gestures move once and preserve Brick Breaker']


class ContinuousWatch(LauncherWatch):
    def __init__(self,folder,events,controlled_piece=False):
        super().__init__(folder,events=events)
        self.touch_config_pointer=0x700000;self.touch_config_count=2;self.bitfall_snapshots={}
        self.controlled_piece=controlled_piece
    def poll_event(self):
        if self.frame_count==5 and self.controlled_piece:
            verify_bitfall.set_state(self,kind=2,rotation=0,x=3,y=10)
            self.controlled_piece=False
        return super().poll_event()
    def api(self,uc,address,size,name):
        if name=='present':self.bitfall_snapshots[self.frame_count]=verify_bitfall.state(self)
        return super().api(uc,address,size,name)


def verify_drag_loop(folder):
    firmware=verify_continuous_touch.verify(folder)
    samples=firmware['samples']
    events={1:[touch(90,105)],2:[touch(90,105)],3:[touch(64,60)],
        4:[touch(64,70),0x30046040],5:[samples[0]['event']],6:[samples[1]['event']],
        7:[samples[2]['event']],8:[samples[3]['event']],9:[firmware['release']],
        10:[HOME],11:[touch(64,60)],13:[0x50000104]}
    w=ContinuousWatch(folder,events)
    assert w.call('app_entry',0)==0xf0a00002
    assert [w.bitfall_snapshots[f]['x'] for f in (5,6,7,8,9)]==[3,4,2,3,3]
    assert w.bitfall_snapshots[8]['contact']==1 and w.bitfall_snapshots[9]['contact']==0
    assert w.bitfall_snapshots[10]['gravity']==w.bitfall_snapshots[9]['gravity']
    assert w.bitfall_snapshots[11]['contact']==0
    custom=(w.symbols['drag_region']['address'],1);original=(0x700000,2)
    assert w.touch_config_calls==[custom,original,custom,original]
    assert w.calls[-3:]==['activity','cleanup','app_services_exit']
    gestures={1:[touch(90,105)],2:[touch(90,105)],3:[touch(64,60)],
        4:[touch(64,70),0x30046040],5:[touch(110,100)],6:[touch(115,70,False)],
        7:[touch(127,70,False)],8:[0x3004607f],9:[touch(20,20)],
        10:[touch(20,80,False)],11:[touch(20,100,False),0x30064014,0x30064014],
        13:[0x50000104]}
    trial=ContinuousWatch(folder,gestures,controlled_piece=True)
    assert trial.call('app_entry',0)==0xf0a00002
    assert trial.bitfall_snapshots[6]['rotation']==trial.bitfall_snapshots[7]['rotation']==1
    assert all(trial.bitfall_snapshots[f]['x']==3 for f in range(5,10))
    assert trial.bitfall_snapshots[8]['contact']==0
    locked=trial.bitfall_snapshots[10]['cells'];assert sum(locked)==3
    assert locked[3] and locked[8] and locked[9] and trial.bitfall_snapshots[11]['cells']==locked
    assert trial.bitfall_snapshots[11]['contact']==0
    assert trial.touch_config_calls==[(trial.symbols['drag_region']['address'],1),original]
    for event,expected in ((HOME,0xf0a10000),(0x50000104,0xf0a00002),(0xf0500302,0xf0500302)):
        events={1:[touch(90,105),touch(90,105)],2:[touch(64,60)],4:[event]}
        if event==HOME:events[5]=[HOME]
        trial=ContinuousWatch(folder,events);assert trial.call('app_entry',0)==expected
        assert trial.touch_config_calls==[(trial.symbols['drag_region']['address'],1),original]
    for pointer,count in ((0,21),(0,1),(0x700001,2),(0x02000000,2)):
        trial=ContinuousWatch(folder,{1:[touch(90,105),touch(90,105)],2:[touch(64,60)]})
        trial.touch_config_pointer=pointer;trial.touch_config_count=count
        assert trial.call('app_entry',0)==0xf0a10000 and not trial.touch_config_calls
    return ['reference ARM touch configuration produces continuous movement and restores original filtering',
            'full app loop: relative movement follows each frame; off-center up/down gestures retain the selected column',
            'touch configuration restores across Home/resume/camera/system exit; malformed saved table fails closed']


def verify_launcher(folder):
    passed=[]
    watch=LauncherWatch(folder)
    watch.call('vibes_reset')
    assert watch.launcher()==(-1,0,0)
    watch.call('vibes_render',FRAME)
    png(folder/'vibes-menu.png',bytes(watch.uc.mem_read(FRAME,0x8000)))
    for x,y,press in ((64,60,0),(0,0,1),(127,127,1),(-1,60,1),(128,60,1),(64,-1,1),(64,128,1),(64,105,1)):
        watch.call('vibes_touch',x,y,press)
        assert watch.launcher()==(-1,0,0)
    assert watch.call('vibes_home')==0
    passed.append('boots into menu; drag, out-of-card and invalid coordinates do not launch')
    watch.call('vibes_touch',64,60,1)
    assert watch.launcher()==(0,0,1) and watch.state()['state']==0
    watch.call('vibes_touch',64,115,1)
    watch.call('vibes_step')
    assert watch.state()['state']==1
    saved=watch.state()
    assert watch.call('vibes_home')==1
    for _ in range(30): watch.call('vibes_step')
    assert watch.state()==saved
    watch.call('vibes_render',FRAME)
    png(folder/'vibes-resume.png',bytes(watch.uc.mem_read(FRAME,0x8000)))
    watch.call('vibes_touch',64,60,1)
    assert watch.state()==saved
    passed.append('fresh tap launches ball; Home pauses; reopening resumes exact session')
    watch.call('vibes_reset'); watch.call('vibes_touch',64,60,1)
    assert watch.state()['state']==0 and watch.state()['score']==0 and watch.state()['lives']==3
    passed.append('new Vibes session resets app on first open')
    # Full entrypoint: opening touch must not reach game; Home flushes queued repeats.
    events={1:[touch(64,60)],2:[touch(64,115)],3:[touch(90,115,False)],
            5:[HOME,HOME,touch(64,60)],8:[touch(64,60)],10:[HOME],11:[HOME]}
    full=LauncherWatch(folder,events=events)
    assert full.call('app_entry',0)==0xf0a10000
    assert full.snapshots[0][0]==(-1,0,0)
    assert full.snapshots[1][1]['state']==0
    assert full.snapshots[3][1]['paddle']==90
    assert full.snapshots[5][0]==(-1,0,1)
    assert full.snapshots[4][1]==full.snapshots[5][1]==full.snapshots[7][1]
    assert full.snapshots[8][0]==(0,0,1)
    assert full.calls[-3:]==['activity','cleanup','app_services_exit']
    for frame,pixels in full.frames:
        assert all(value<0x8000 for (value,) in struct.iter_unpack('<H',pixels))
        if frame in (0,1,4,5,8): png(folder/f'vibes-frame-{frame:02}.png',pixels)
    passed.append('full loop: menu, launch, slide, Home flush, pause, resume and Home exit')
    for active in (False,True):
        for label,event,result in (('home',HOME,0xf0a10000),('camera',0x50000104,0xf0a00002),('system',0xf0500302,0xf0500302)):
            events={2:[event]}
            if active:
                events[1]=[touch(64,60)]
                if label=='home': events[3]=[HOME]
            case=LauncherWatch(folder,events=events)
            assert case.call('app_entry',0)==result
            assert case.calls[-3:]==['activity','cleanup','app_services_exit']
    passed.append('Home, camera and system exit correctly from menu and game')
    for signature in watch.report['api_signatures']:
        guarded=LauncherWatch(folder,bad_signature=signature['name'])
        assert guarded.call('app_entry',0)==0 and not guarded.calls
    invalid=LauncherWatch(folder,bad_buffer=True)
    assert invalid.call('app_entry',0)==0 and 'layer_init' not in invalid.calls
    passed.append(f'all {len(watch.report["api_signatures"])} API mismatch guards and invalid framebuffer guard pass')
    # Paging wraps in both directions; each app owns an independent paused session.
    watch.call('vibes_reset')
    watch.call('vibes_touch',90,105,0)
    assert watch.launcher()==(-1,0,0)
    watch.call('vibes_touch',90,105,1)
    assert watch.launcher()==(-1,1,0)
    watch.call('vibes_render',FRAME)
    png(folder/'vibes-2048-menu.png',bytes(watch.uc.mem_read(FRAME,0x8000)))
    watch.call('vibes_touch',90,105,1)
    assert watch.launcher()==(-1,2,0)
    watch.call('vibes_render',FRAME)
    png(folder/'vibes-bitfall-menu.png',bytes(watch.uc.mem_read(FRAME,0x8000)))
    watch.call('vibes_touch',90,105,1)
    assert watch.launcher()==(-1,0,0)
    watch.call('vibes_touch',20,105,1)
    assert watch.launcher()==(-1,2,0)
    watch.call('vibes_touch',20,105,1)
    assert watch.launcher()==(-1,1,0)
    watch.call('vibes_touch',64,60,1)
    assert watch.launcher()==(1,1,2)
    verify_2048.board(watch,[1,1],score=100)
    watch.call('vibes_touch',100,70,1)
    watch.call('vibes_touch',20,70,0)
    assert verify_2048.state(watch)['score']==104
    watch.call('vibes_home')
    paused=verify_2048.state(watch)
    for _ in range(10): watch.call('vibes_step')
    assert verify_2048.state(watch)==paused
    watch.call('vibes_touch',20,105,1)
    watch.call('vibes_touch',64,60,1)
    assert watch.launcher()==(0,0,3)
    watch.call('vibes_touch',64,115,1); watch.call('vibes_step')
    brick=watch.state()
    watch.call('vibes_home')
    watch.call('vibes_touch',90,105,1); watch.call('vibes_touch',64,60,1)
    watch.call('vibes_touch',110,90,0)
    assert verify_2048.state(watch)==paused and watch.state()==brick
    watch.call('vibes_home')
    watch.call('vibes_touch',20,105,1); watch.call('vibes_touch',64,60,1)
    assert watch.state()==brick
    passed.append('three-app paging wraps; existing games resume independently; stale swipe is cancelled')
    scripted=LauncherWatch(folder,events={1:[touch(90,105)],2:[touch(64,60)],
        3:[touch(20,70),touch(100,70,False)],4:[HOME],5:[touch(20,105)],
        6:[touch(64,60)],7:[HOME],8:[HOME]})
    assert scripted.call('app_entry',0)==0xf0a10000
    assert scripted.snapshots[2][0]==(1,1,2) and scripted.snapshots[6][0]==(0,0,3)
    assert scripted.calls[-3:]==['activity','cleanup','app_services_exit']
    passed.append('full firmware event loop launches 2048, swipes, switches to Brick Breaker and exits')
    return passed


def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('build',type=Path)
    folder=parser.parse_args().build.resolve()
    if not folder.is_relative_to(ROOT/'research'): raise ValueError('Use research build')
    package=validate(folder)
    if json.loads((folder/'build.json').read_text()).get('input_trace'):
        from verify_input_trace import verify
        verify(folder)
    firmware=verify_touch_firmware.verify(folder)
    passed=verify_native_swipes(folder,firmware)
    print('PASS: reference swipe classifier and existing game routing',flush=True)
    from verify_release_input import verify as verify_release
    passed+=verify_release(folder)
    print('PASS: owner-recorded 2048 input and release regressions',flush=True)
    passed+=verify_core(LauncherWatch(folder),folder)+verify_launcher(folder)
    print('PASS: Brick Breaker, launcher, lifecycle and guarded APIs',flush=True)
    passed+=verify_2048.verify(LauncherWatch(folder),folder)
    print('PASS: 2048 rules and invariant replay',flush=True)
    passed+=verify_bitfall.verify(LauncherWatch(folder),folder)
    print('PASS: BITFALL rules, input, rendering and lifecycle',flush=True)
    passed+=verify_drag_loop(folder)
    reader=verify_reader(folder)
    assert len(reader['cases'])==2 and all(case['passed'] for case in reader['cases'])
    passed.append('both system icons read successfully by reference ARM reader')
    assert len(passed)==EXPECTED_GROUPS
    report=dict(**package,passed=passed,scope='Actual ARM program with simulated firmware APIs; physical acceptance pending')
    (folder/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__': main()
