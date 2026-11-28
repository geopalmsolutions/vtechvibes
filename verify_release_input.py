"""Replay owner-recorded press/release swipes through the actual ARM app loop."""
import argparse
import json
from pathlib import Path
from verify_vibes import LauncherWatch, HOME, touch
import verify_2048 as tiles
from decode_freedraw import ROOT

FIXTURE=ROOT/'fixtures/2048-touch-20261127.json'


def release(x,y): return 0x30000000|(y<<12)|x


class ReleaseWatch(LauncherWatch):
    def __init__(self,folder,events,initial=None):
        super().__init__(folder,events={1:[touch(90,105)],2:[touch(64,60)],**events})
        self.initial=initial or [1,0,0,0,1]+[0]*11
        self.injected=False; self.tiles={}

    def poll_event(self):
        if self.frame_count==3 and not self.injected:
            tiles.set_state(self,cells=self.initial,score=0,state=0,tracking=0,handled=0,won=0)
            self.injected=True
        return super().poll_event()

    def api(self,uc,address,size,name):
        if name=='present': self.tiles[self.frame_count]=tiles.state(self)
        return super().api(uc,address,size,name)


def replay(folder,expect_ignored=False):
    fixture=json.loads(FIXTURE.read_text())
    assert all(e['raw']==e['translated'] for e in fixture['events'])
    events={3+i:[int(e['raw'],16)] for i,e in enumerate(fixture['events'])}
    watch=ReleaseWatch(folder,events)
    assert watch.call('app_entry',0)==0xf0a00002
    changes=[frame for frame in range(4,10) if watch.tiles[frame]['cells']!=watch.tiles[frame-1]['cells']]
    assert changes==([] if expect_ignored else [5,7]), changes
    if not expect_ignored:
        assert watch.tiles[5]['score']==4 and watch.tiles[7]['score']==4
        assert watch.tiles[5]['cells'][0]==2 and watch.tiles[7]['cells'][12]==2
        assert watch.tiles[8]['cells']==watch.tiles[9]['cells']
        assert not watch.tiles[9]['tracking'] and not watch.tiles[9]['handled']
    result=dict(package_sha256=watch.report['package_sha256'],fixture=fixture,
                changed_frames=changes,expected_ignored=expect_ignored,
                scope='Actual recorded event words/order replayed against ARM; idle gaps removed, controlled board; physical retest pending')
    (folder/('recorded-input-failure.json' if expect_ignored else 'recorded-input-verification.json')).write_text(
        json.dumps(result,indent=2)+'\n')
    return result


def verify(folder):
    replay(folder)
    passed=['owner-recorded event sequence now completes two release-only swipes and ignores its tap']
    for start,end,index in (((100,70),(20,70),0),((20,70),(100,70),3),
                            ((70,100),(70,20),0),((70,20),(70,100),12)):
        initial=([1,1]+[0]*14) if start[1]==end[1] else [1,0,0,0,1]+[0]*11
        watch=ReleaseWatch(folder,{3:[touch(*start)],4:[release(*end)],5:[HOME],6:[HOME]},initial)
        assert watch.call('app_entry',0)==0xf0a10000
        assert watch.tiles[4]['cells'][index]==2 and watch.tiles[4]['score']==4
        assert watch.tiles[4]['tracking']==watch.tiles[4]['handled']==0
    passed.append('all four press/release-only swipe directions move through the complete app loop')
    # A release finishes the gesture even when invalid. Neither duplicates nor taps move.
    cases=(
        ('orphan',[release(20,70)],0),
        ('tap',[touch(100,70),release(100,70)],0),
        ('below-threshold',[touch(100,70),release(83,70)],0),
        ('threshold',[touch(100,70),release(82,70)],4),
        ('raw-dedup',[touch(100,70),touch(20,70,False),release(20,70),release(100,70)],4),
        ('native-dedup',[touch(100,70),0x35001050,release(20,70),release(100,70)],4),
        ('invalid-release',[touch(100,70),release(4095,70),touch(20,70,False),release(20,70)],0),
    )
    for name,sequence,score in cases:
        events={3+i:[event] for i,event in enumerate(sequence)}
        last=3+len(sequence)
        events.update({last:[HOME],last+1:[HOME]})
        watch=ReleaseWatch(folder,events,[1,1]+[0]*14)
        assert watch.call('app_entry',0)==0xf0a10000
        final=watch.tiles[last-1]
        assert final['score']==score and final['tracking']==final['handled']==0, name
        if not score: assert final['cells']==watch.initial, name
    # Home cancels a partial drag; late release after reopening cannot complete it.
    watch=ReleaseWatch(folder,{3:[touch(100,70)],4:[HOME],5:[touch(64,60)],
                              6:[release(20,70)],7:[HOME],8:[HOME]},[1,1]+[0]*14)
    assert watch.call('app_entry',0)==0xf0a10000 and watch.tiles[6]['cells']==watch.initial
    # Up must not activate the win/retry overlay or navigate/launch a menu item.
    watch=LauncherWatch(folder); watch.call('vibes_reset')
    watch.call('vibes_touch',90,105,2); assert watch.launcher()==(-1,0,0)
    watch.call('vibes_touch',64,60,2); assert watch.launcher()==(-1,0,0)
    for state in (1,2):
        tiles.board(watch,[1,1],state=state,won=1)
        before=tiles.state(watch)
        watch.call('game2048_touch',20,70,2)
        assert tiles.state(watch)==before
    passed.append('release handling preserves taps, threshold, deduplication, invalid-input cancellation, Home and overlays')
    return passed


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('build',type=Path)
    parser.add_argument('--expect-ignored',action='store_true')
    args=parser.parse_args(); folder=args.build.resolve()
    if not folder.is_relative_to(ROOT/'research'): raise ValueError('Use research build')
    print(json.dumps(replay(folder,True) if args.expect_ignored else dict(passed=verify(folder)),indent=2))
