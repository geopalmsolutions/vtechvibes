"""BITFALL rules, frame input, rendering and lifecycle on the compiled ARM code."""
import itertools,json,random,struct
from verify_game import FRAME,png

FIELDS='score lines random best clear_mask kind rotation x y next state gravity grounded flash contact touch_x start_x start_y gesture_handled drag_column axis'.split()
FORMAT='<72B5I16i'
SHAPES=((( -1,0),(-1,1),(0,0),(0,1)),((-1,0),(0,1)),((0,1),(0,0),(-1,0)),((0,1),(0,0),(0,-1)))
EXPECTED_GROUPS=10
def state(w):
    values=struct.unpack(FORMAT,w.uc.mem_read(w.symbols['bitfall']['address'],struct.calcsize(FORMAT)))
    return dict(cells=list(values[:72]),**dict(zip(FIELDS,values[72:])))
def set_state(w,**changes):
    s=state(w)|changes
    w.uc.mem_write(w.symbols['bitfall']['address'],struct.pack(FORMAT,*s['cells'],*(s[k] for k in FIELDS)))
def ready(w,**changes):
    w.call('bitfall_reset');set_state(w,state=1,kind=2,x=3,y=10,**changes)
def tap(w,x,y):
    w.call('bitfall_touch',x,y,1);w.call('bitfall_touch',x,y,2)
def offsets(kind,rotation):
    pts=SHAPES[kind]
    for _ in range(rotation):pts=tuple((-y,x) for x,y in pts)
    return pts
def verify(w,folder):
    passed=[]
    assert w.symbols['bitfall']['size']==struct.calcsize(FORMAT)
    w.call('bitfall_reset');assert state(w)['state']==0 and not any(state(w)['cells'])
    w.call('bitfall_render',FRAME);png(folder/'bitfall-start.png',bytes(w.uc.mem_read(FRAME,0x8000)))
    w.call('bitfall_touch',64,70,2);assert state(w)['state']==0
    tap(w,64,70);assert state(w)['state']==1 and state(w)['contact']==0
    passed.append('BITFALL empty start screen, fresh tap and bounded state ABI')
    for kind in range(4):
        for rotation in range(4):
            ready(w);set_state(w,kind=kind,rotation=rotation)
            pts=offsets(kind,rotation);lo=-min(x for x,y in pts);hi=5-max(x for x,y in pts)
            for x in range(-2,8):assert bool(w.call('bitfall_collision',x,6,rotation))==(x<lo or x>hi)
            landing=-min(y for x,y in pts);assert w.call('bitfall_landing')==landing
            expected={(3+x,landing+y) for x,y in pts}
            w.call('bitfall_drop');actual={(i%6,i//6) for i,v in enumerate(state(w)['cells']) if v}
            assert actual==expected
    passed.append('all four native footprints and rotations preserve cells, walls, floor and ghost/drop parity')
    ready(w)
    w.call('bitfall_touch',64,80,1);w.call('bitfall_step');assert state(w)['x']==3
    for finger,column in ((85,4),(43,2),(64,3)):
        before=state(w)['x'];w.call('bitfall_touch',finger,80,0);assert state(w)['x']==before
        w.call('bitfall_step');assert state(w)['x']==column
    w.call('bitfall_touch',106,80,2);w.call('bitfall_step');assert state(w)['x']==5
    w.call('bitfall_touch',0,80,0);w.call('bitfall_step');assert state(w)['x']==5
    # No screen position snaps the piece on a fresh press, including the margins.
    for y in (0,64,127):
        for x in range(128):
            ready(w);w.call('bitfall_touch',x,y,1);w.call('bitfall_step');assert state(w)['x']==3
    # The same relative displacement works from different starting positions.
    for origin in (24,64,100):
        for delta in (-21,21):
            ready(w);w.call('bitfall_touch',origin,64,1)
            w.call('bitfall_touch',origin+delta,64,0);w.call('bitfall_step')
            assert state(w)['x']==(2 if delta<0 else 4)
            w.call('bitfall_touch',origin+delta,64,2)
    # Sub-cell movement is symmetric; lift/re-touch establishes a new anchor.
    for delta in (-10,10):
        ready(w);w.call('bitfall_touch',64,64,1)
        w.call('bitfall_touch',64+delta,64,0);w.call('bitfall_step');assert state(w)['x']==3
    ready(w);set_state(w,x=5);tap(w,0,64);assert state(w)['x']==5
    w.call('bitfall_touch',100,64,1);w.call('bitfall_touch',79,64,2);assert state(w)['x']==4
    # Discard excess travel against walls, so reversing doesn't need to undo it.
    ready(w);w.call('bitfall_touch',10,80,1)
    for finger,column in ((116,5),(95,4),(0,1),(21,2)):
        w.call('bitfall_touch',finger,80,0);w.call('bitfall_step');assert state(w)['x']==column
    ready(w);w.call('bitfall_touch',127,80,1);w.call('bitfall_pause')
    w.call('bitfall_touch',127,80,0);w.call('bitfall_step');assert state(w)['x']==3
    cells=[0]*72;cells[10*6+3]=1;set_state(w,cells=cells,x=1)
    w.call('bitfall_touch',0,80,1);w.call('bitfall_touch',127,80,0);w.call('bitfall_step');assert state(w)['x']==2
    w.call('bitfall_touch',106,80,0);w.call('bitfall_step');assert state(w)['x']==1
    passed.append('relative frame sliding never snaps on press; re-touch, symmetric deltas, reversals, endpoint, wall/stack clamp')
    ready(w);tap(w,90,70);assert state(w)['x']==3 and state(w)['rotation']==0 and not any(state(w)['cells'])
    w.call('bitfall_touch',64,80,1);w.call('bitfall_touch',64,63,0);assert state(w)['rotation']==0
    w.call('bitfall_touch',64,62,0);assert state(w)['rotation']==1
    w.call('bitfall_touch',64,20,0);w.call('bitfall_touch',64,110,0)
    assert state(w)['rotation']==1 and not any(state(w)['cells'])
    w.call('bitfall_touch',0,110,0);w.call('bitfall_step');assert state(w)['x']==3
    w.call('bitfall_touch',0,110,2);assert state(w)['x']==3 and state(w)['rotation']==1 and state(w)['contact']==0
    # Regression for the owner's symptom: vertical swipes anywhere must keep
    # the selected column, across press frames, raw movement and release alone.
    for origin in (0,10,64,110,127):
        for column in (1,3,5):
            for direction in (-1,1):
                ready(w);set_state(w,x=column)
                w.call('bitfall_touch',origin,64,1);w.call('bitfall_step');assert state(w)['x']==column
                w.call('bitfall_touch',origin,64+direction*40,2);s=state(w)
                if direction<0:assert s['x']==column and s['rotation']==1
                else:
                    expected={column-1,column,column+6}
                    assert {i for i,v in enumerate(s['cells']) if v}==expected
    # A vertical direction locks before activation, so later sideways drift
    # (even larger than its initial vertical travel) cannot move the piece.
    ready(w);w.call('bitfall_touch',10,100,1)
    for x,y,rotation in ((13,92,0),(45,88,0),(50,80,1),(100,75,1)):
        w.call('bitfall_touch',x,y,0);w.call('bitfall_step')
        assert state(w)['x']==3 and state(w)['rotation']==rotation
    w.call('bitfall_touch',120,70,2);assert state(w)['x']==3
    # A horizontal slide stays a slide until lift, even if the finger goes down.
    ready(w);w.call('bitfall_touch',64,20,1);w.call('bitfall_touch',85,22,0);w.call('bitfall_step')
    w.call('bitfall_touch',85,100,2);assert state(w)['x']==4 and not any(state(w)['cells'])
    # A down swipe keeps the selected column. Remaining events, including a
    # reversed stroke and duplicate release, cannot drop a successor.
    ready(w);w.call('bitfall_touch',95,20,1);w.call('bitfall_touch',100,38,0)
    locked=state(w)['cells'];assert sum(locked)==3 and locked[2] and locked[3] and locked[9]
    assert state(w)['contact']==0
    for x,y,phase in ((100,80,0),(100,0,0),(100,127,2),(100,127,2)):
        w.call('bitfall_touch',x,y,phase);assert state(w)['cells']==locked
    # Endpoint-only gestures work too, while taps, short/diagonal strokes, bad
    # release coordinates and Home cancellation do not turn or drop a piece.
    for dy,expected_rotation,expected_cells in ((-17,0,0),(-18,1,0),(17,0,0),(18,0,3)):
        ready(w);w.call('bitfall_touch',64,64,1);w.call('bitfall_touch',64,64+dy,2)
        assert state(w)['rotation']==expected_rotation and sum(state(w)['cells'])==expected_cells
    for end in ((100,90),(100,28),(82,82),(4095,4095),(-1,40)):
        ready(w);w.call('bitfall_touch',64,64,1);w.call('bitfall_touch',*end,2)
        assert state(w)['contact']==0 and state(w)['rotation']==0 and not any(state(w)['cells'])
    ready(w);w.call('bitfall_touch',64,80,1);w.call('bitfall_pause');w.call('bitfall_touch',64,20,2)
    assert state(w)['rotation']==0
    # Clearing and top-out ignore gameplay strokes until a fresh start tap.
    for mode in (2,3):
        ready(w);set_state(w,state=mode)
        w.call('bitfall_touch',0,0,1);w.call('bitfall_touch',0,100,0);w.call('bitfall_touch',0,100,2)
        assert state(w)['state']==mode and not any(state(w)['cells'])
    ready(w);set_state(w,kind=3,x=0,rotation=0);w.call('bitfall_rotate');assert state(w)['x']==1
    set_state(w,cells=[1]*72);before=(state(w)['x'],state(w)['rotation']);w.call('bitfall_rotate')
    assert (state(w)['x'],state(w)['rotation'])==before
    passed.append('vertical swipes preserve the chosen column at any origin; axis lock, jitter, deduplication, cancellation and kicks')
    # All physically possible 1/2/3-row clear subsets, plus survivor ordering.
    for count in (1,2,3):
        for cleared in itertools.combinations(range(12),count):
            rows=[[1]*6 if y in cleared else [int(x==y%6) for x in range(6)] for y in range(12)]
            expected=[v for y,row in enumerate(rows) if y not in cleared for v in row]+[0]*(count*6)
            ready(w);set_state(w,cells=sum(rows,[]),state=2,clear_mask=sum(1<<y for y in cleared),flash=1)
            w.call('bitfall_step');s=state(w)
            assert s['cells']==expected and s['score']==count*100 and s['lines']==count
    ready(w);cells=[1,1,0,0,1,1]+[0]*66;set_state(w,cells=cells,score=999950,lines=9)
    w.call('bitfall_drop');assert state(w)['state']==2
    for _ in range(9):w.call('bitfall_step')
    assert state(w)['state']==2
    w.call('bitfall_step');assert state(w)['score']==999999 and state(w)['lines']==10
    passed.append('298 row-clear combinations collapse in order; flash lasts ten ticks; score saturates')
    ready(w);y=state(w)['y']
    for _ in range(55):w.call('bitfall_step')
    assert state(w)['y']==y
    w.call('bitfall_step');assert state(w)['y']==y-1
    ready(w);set_state(w,lines=100);y=state(w)['y']
    for _ in range(16):w.call('bitfall_step')
    assert state(w)['y']==y-1
    ready(w);set_state(w,y=0);w.call('bitfall_touch',64,80,1)
    for _ in range(19):w.call('bitfall_step')
    assert not any(state(w)['cells'])
    w.call('bitfall_step');assert sum(state(w)['cells'])==3 and state(w)['contact']==0
    passed.append('gravity accelerates to bounded floor and grounded lock expires without held-contact carryover')
    ready(w);set_state(w,kind=0,y=11);cells=[0]*72;cells[10*6+2]=1;set_state(w,cells=cells)
    w.call('bitfall_drop');assert state(w)['state']==3 and state(w)['cells']==cells
    w.call('bitfall_render',FRAME);png(folder/'bitfall-over.png',bytes(w.uc.mem_read(FRAME,0x8000)))
    tap(w,64,70);assert state(w)['state']==1 and not any(state(w)['cells'])
    cells=[0]*72;cells[10*6+3]=1;ready(w);set_state(w,cells=cells,next=0,kind=3,x=0)
    w.call('bitfall_drop');assert state(w)['state']==3
    passed.append('locking above ceiling and blocked spawn end the run; retry clears the board')
    w.call('vibes_reset');w.call('vibes_touch',90,105,1);w.call('vibes_touch',90,105,1);w.call('vibes_touch',64,60,1)
    assert w.launcher()==(2,2,4) and w.call('vibes_continuous_touch')==1
    tap(w,64,70);w.call('vibes_touch',28,80,1);w.call('vibes_step');w.call('vibes_home');s=state(w)
    assert s['contact']==0 and w.call('vibes_continuous_touch')==0
    for _ in range(25):w.call('vibes_step')
    assert state(w)==s
    w.call('vibes_touch',64,60,1);assert state(w)==s
    passed.append('third app launches independently; Home freezes timers and resume cancels contact')
    # Two identical timed input streams must give identical native PRNG/game states.
    ready(w)
    for _ in range(3):w.call('bitfall_step')
    w.call('bitfall_drop');first=state(w)
    ready(w)
    for _ in range(3):w.call('bitfall_step')
    w.call('bitfall_drop');assert state(w)==first
    rng=random.Random(2048);ready(w)
    for i in range(1200):
        if state(w)['state']==3:tap(w,64,70)
        action=rng.randrange(5)
        if action==0:w.call('bitfall_move_to',rng.randrange(6))
        if action==1:w.call('bitfall_rotate')
        if action==2:w.call('bitfall_drop')
        w.call('bitfall_step');s=state(w)
        assert all(c in (0,1) for c in s['cells']) and 0<=s['score']<=999999
        assert 0<=s['kind']<4 and 0<=s['next']<4 and 0<=s['rotation']<4
        if s['state']==1:assert not w.call('bitfall_collision',s['x'],s['y'],s['rotation'])
    passed.append('deterministic timed seed replay and 1200 mixed actions preserve native state invariants')
    for screen in range(4):
        ready(w);set_state(w,state=screen,score=999999,lines=999999,clear_mask=1,flash=5,cells=[1]*6+[0]*66)
        w.call('bitfall_render',FRAME);pixels=bytes(w.uc.mem_read(FRAME,0x8000))
        assert all(value<0x8000 for (value,) in struct.iter_unpack('<H',pixels))
        png(folder/f'bitfall-state-{screen}.png',pixels)
    # Full-height centered board: settled blocks reach the first and last rows,
    # with equally sized margins and no header/footer or old control panels.
    ready(w);cells=[0]*72;cells[0]=cells[71]=1;set_state(w,cells=cells,score=123456)
    w.call('bitfall_render',FRAME);pixels=bytes(w.uc.mem_read(FRAME,0x8000))
    values=struct.unpack('<16384H',pixels)
    at=lambda x,y:values[y*128+x]
    rgb=lambda r,g,b:(r<<10)|(g<<5)|b
    assert at(35,126)==at(92,1)==rgb(9,18,21)
    assert all(at(33,y)==at(94,y)==rgb(4,7,10) for y in range(128))
    assert all(at(32,y)==at(95,y)==rgb(1,2,4) for y in range(128))
    assert any(at(x,y)==rgb(29,30,31) for y in range(16,21) for x in range(2,26))
    assert all(at(x,y)==rgb(1,2,4) for y in range(90,120) for x in range(96,128))
    png(folder/'bitfall-layout.png',pixels)
    passed.append('bounded RGB555 screens; centered full-height board, score in left margin and no action panels')
    assert len(passed)==EXPECTED_GROUPS
    return passed
