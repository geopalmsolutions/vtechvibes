"""2048 rules, gestures and renderer checks against the compiled ARM functions."""
import struct
from verify_game import FRAME, png

FIELDS='score random state start_x start_y tracking handled won'.split()


def state(watch):
    data=bytes(watch.uc.mem_read(watch.symbols['game2048']['address'],48))
    return dict(cells=list(data[:16]),**dict(zip(FIELDS,struct.unpack('<8I',data[16:]))))


def set_state(watch,**changes):
    values=state(watch)|changes
    watch.uc.mem_write(watch.symbols['game2048']['address'],
                       bytes(values['cells'])+struct.pack('<8I',*(values[key] for key in FIELDS)))


def board(watch,cells,**changes):
    watch.call('game2048_reset')
    set_state(watch,cells=cells+[0]*(16-len(cells)),**changes)


def verify(watch,folder):
    passed=[]
    watch.call('game2048_reset')
    initial=state(watch)
    assert sum(value!=0 for value in initial['cells'])==2
    assert all(value in (0,1,2) for value in initial['cells']) and initial['score']==initial['state']==0
    passed.append('2048 starts with two valid tiles and zero score')
    for direction,start,end in ((0,[1,1]+[0]*14,0),(1,[1,1]+[0]*14,3),
                                 (2,[1,0,0,0,1]+[0]*11,0),(3,[1,0,0,0,1]+[0]*11,12)):
        board(watch,start)
        assert watch.call('game2048_move',direction)==1
        result=state(watch)
        assert result['cells'][end]==2 and result['score']==4
        assert sum(value!=0 for value in result['cells'])==2
    passed.append('2048 merges and spawns correctly in all four directions')
    for values,prefix,score in (([1,1,1,1],[2,2],8),([1,1,2,0],[2,2],4),
                                ([2,2,2,0],[3,2],8),([0,1,0,1],[2],4)):
        board(watch,values)
        watch.call('game2048_move',0)
        result=state(watch)
        assert result['cells'][:len(prefix)]==prefix and result['score']==score
        assert sum(value!=0 for value in result['cells'])==len(prefix)+1
    passed.append('2048 compresses gaps; a tile merges only once per move')
    board(watch,[1,2,3,4])
    before=state(watch)
    for direction in (0,4,-1):
        assert watch.call('game2048_move',direction)==0 and state(watch)==before
    passed.append('2048 unchanged and invalid moves do not spawn or advance random state')
    board(watch,[1,2,1,2,2,1,2,1,1,2,1,2,2,1,2,1])
    assert watch.call('game2048_move',0)==0 and state(watch)['state']==2
    watch.call('game2048_touch',64,64,1)
    assert state(watch)==initial
    board(watch,[1,1,2,3,2,2,3,1,1,3,2,3,2,1,3,1])
    assert watch.call('game2048_move',2)==0 and state(watch)['state']==0
    passed.append('2048 detects game over only when no legal move exists; tap retries')
    board(watch,[10,10])
    watch.call('game2048_move',0)
    assert state(watch)['cells'][0]==11 and state(watch)['score']==2048
    assert state(watch)['state']==state(watch)['won']==1
    watch.call('game2048_touch',64,64,1)
    assert state(watch)['state']==0 and state(watch)['won']==1
    watch.call('game2048_move',1)
    assert state(watch)['state']!=1
    board(watch,[30,30],won=1)
    watch.call('game2048_move',0)
    assert state(watch)['cells'][0]==31 and state(watch)['score']==0x80000000
    board(watch,[1,1],score=0xfffffffe,won=1)
    watch.call('game2048_move',0)
    assert state(watch)['score']==0xffffffff
    board(watch,[31,31],won=1)
    assert watch.call('game2048_move',0)==0
    passed.append('2048 win continues once; exponent limit and score saturation avoid overflow')
    for start,end,direction in (((100,70),(20,70),0),((20,70),(100,70),1),
                                 ((70,100),(70,20),2),((70,20),(70,100),3)):
        cells=[1,1]+[0]*14 if direction<2 else [1,0,0,0,1]+[0]*11
        board(watch,cells)
        expected_index=(0,3,0,12)[direction]
        before=state(watch)
        watch.call('game2048_touch',*end,0)
        assert state(watch)==before
        watch.call('game2048_touch',*start,1)
        watch.call('game2048_touch',start[0]+1,start[1]+1,0)
        assert state(watch)['cells']==cells
        watch.call('game2048_touch',*end,0)
        assert state(watch)['cells'][expected_index]==2 and state(watch)['score']==4
        moved=state(watch)
        watch.call('game2048_touch',*start,0)
        watch.call('game2048_touch',-1,50,1)
        assert state(watch)==moved
    passed.append('2048 swipe threshold, dominant axis and one move per gesture work')
    for screen in range(3):
        board(watch,[1,2,3,0,2,3,4,0,4,5,0,0,6,7,0,0],score=1240,state=screen)
        watch.call('game2048_render',FRAME)
        pixels=bytes(watch.uc.mem_read(FRAME,0x8000))
        assert all(value<0x8000 for (value,) in struct.iter_unpack('<H',pixels))
        png(folder/f'2048-state-{screen}.png',pixels)
    board(watch,list(range(16,32)),won=1)
    watch.call('game2048_render',FRAME)
    passed.append('2048 board, win, loss and large tiles render within framebuffer')
    watch.call('game2048_reset')
    moves=0
    for tick in range(512):
        current=state(watch)
        if current['state']==2: watch.call('game2048_reset')
        if current['state']==1: watch.call('game2048_touch',64,64,1)
        before=state(watch)
        changed=watch.call('game2048_move',(tick*13+tick//7)%4)
        after=state(watch)
        assert all(0<=value<=31 for value in after['cells'])
        assert after['score']>=before['score']
        delta=sum((1<<v) if v else 0 for v in after['cells'])-sum((1<<v) if v else 0 for v in before['cells'])
        assert delta in (2,4) if changed else delta==0
        moves+=bool(changed)
    assert moves>100
    passed.append('512 ARM 2048 moves preserve tile sums, spawn counts and score invariants')
    return passed
