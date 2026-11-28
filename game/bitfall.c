#include "bitfall.h"
#include "vibes.h"
#include "ui.h"

__attribute__((used)) Bitfall bitfall;
static const int8_t shapes[4][4][2]={
    {{-1,0},{-1,1},{0,0},{0,1}}, {{-1,0},{0,1},{0,0},{0,0}},
    {{0,1},{0,0},{-1,0},{0,0}}, {{0,1},{0,0},{0,-1},{0,0}}
};
static const unsigned counts[4]={4,2,3,3};
static void offset(int kind,int rotation,unsigned i,int *x,int *y) {
    *x=shapes[kind][i][0]; *y=shapes[kind][i][1];
    for(int n=0;n<rotation;++n){int t=*x;*x=-*y;*y=t;}
}
static unsigned random_next(void) {
    uint32_t x=bitfall.random ? bitfall.random : 0xB17FA11u;
    x^=x<<13;x^=x>>17;x^=x<<5;bitfall.random=x;return x;
}
void bitfall_pause(void) {
    bitfall.contact=BIT_NONE;bitfall.gesture_handled=0;bitfall.axis=BIT_AXIS_NONE;
    bitfall.touch_x=0;bitfall.start_x=0;bitfall.start_y=0;bitfall.drag_column=0;
}
int bitfall_collision(int x,int y,int rotation) {
    for(unsigned i=0;i<counts[bitfall.kind];++i){
        int dx,dy;offset(bitfall.kind,rotation,i,&dx,&dy);dx+=x;dy+=y;
        if(dx<0||dx>=6||dy<0||(dy<12&&bitfall.cells[dy*6+dx]))return 1;
    }
    return 0;
}
static void spawn(void) {
    bitfall_pause();bitfall.kind=bitfall.next;bitfall.next=(int)(random_next()%4);
    bitfall.rotation=0;bitfall.x=3;bitfall.y=10;
    bitfall.gravity=0;bitfall.grounded=0;bitfall.flash=0;bitfall.clear_mask=0;
    bitfall.state=bitfall_collision(3,10,0)?BIT_OVER:BIT_PLAYING;
}
static void new_run(void) {
    for(unsigned i=0;i<72;++i)bitfall.cells[i]=0;
    bitfall.score=0;bitfall.lines=0;bitfall.next=(int)(random_next()%4);spawn();
}
void bitfall_reset(void) {
    bitfall.random=0xB17FA11u;bitfall.best=0;new_run();bitfall.state=BIT_READY;
}
void bitfall_move_to(int column) {
    if(bitfall.state!=BIT_PLAYING)return;
    int lo=0,hi=5;
    for(unsigned i=0;i<counts[bitfall.kind];++i){
        int dx,dy;offset(bitfall.kind,bitfall.rotation,i,&dx,&dy);
        if(-dx>lo)lo=-dx;if(5-dx<hi)hi=5-dx;
    }
    if(column<lo)column=lo;if(column>hi)column=hi;
    int step=column>bitfall.x?1:-1;
    while(column!=bitfall.x){
        if(bitfall_collision(bitfall.x+step,bitfall.y,bitfall.rotation))break;
        bitfall.x+=step;
    }
}
void bitfall_rotate(void) {
    if(bitfall.state!=BIT_PLAYING||bitfall.kind==0)return;
    static const int kicks[5]={0,-1,1,-2,2};int rotation=(bitfall.rotation+1)%4;
    for(unsigned i=0;i<5;++i)if(!bitfall_collision(bitfall.x+kicks[i],bitfall.y,rotation)){
        bitfall.x+=kicks[i];bitfall.rotation=rotation;return;
    }
}
int bitfall_landing(void) {
    int y=bitfall.y;while(!bitfall_collision(bitfall.x,y-1,bitfall.rotation))--y;return y;
}
static void lock(void) {
    bitfall_pause();
    for(unsigned i=0;i<counts[bitfall.kind];++i){
        int dx,dy;offset(bitfall.kind,bitfall.rotation,i,&dx,&dy);
        if(bitfall.y+dy>=12){bitfall.state=BIT_OVER;return;}
    }
    for(unsigned i=0;i<counts[bitfall.kind];++i){
        int dx,dy;offset(bitfall.kind,bitfall.rotation,i,&dx,&dy);
        bitfall.cells[(bitfall.y+dy)*6+bitfall.x+dx]=1;
    }
    bitfall.clear_mask=0;
    for(int y=0;y<12;++y){
        int full=1;for(int x=0;x<6;++x)if(!bitfall.cells[y*6+x])full=0;
        if(full)bitfall.clear_mask|=1u<<y;
    }
    if(bitfall.clear_mask){bitfall.state=BIT_CLEARING;bitfall.flash=10;}else spawn();
}
void bitfall_drop(void) {
    if(bitfall.state!=BIT_PLAYING)return;
    bitfall.y=bitfall_landing();lock();
}
static int region(int x,int y) {
    if(x<0||x>=128||y<0||y>=128)return BIT_NONE;
    if(bitfall.state==BIT_READY||bitfall.state==BIT_OVER)
        return x>=8&&x<120&&y>=45&&y<114 ? BIT_START:BIT_NONE;
    if(bitfall.state!=BIT_PLAYING)return BIT_NONE;
    return BIT_DRAG;
}
static void slide(void) {
    if(bitfall.contact!=BIT_DRAG||bitfall.axis!=BIT_AXIS_HORIZONTAL)return;
    int dx=bitfall.touch_x-bitfall.start_x;
    /* Keep the full-screen sensitivity, but measure displacement from the
       press. Round symmetrically so neither direction jumps on contact. */
    int columns=dx>=0?(dx*6+64)/128:-((-dx*6+64)/128);
    int target=bitfall.drag_column+columns;
    bitfall_move_to(target);
    if(bitfall.x!=target){
        /* Discard travel past a wall/stack; reversing stays responsive. */
        bitfall.drag_column=bitfall.x;bitfall.start_x=bitfall.touch_x;
    }
}
static void follow(int x,int y) {
    bitfall.touch_x=x;
    if(bitfall.gesture_handled)return;
    int dx=x-bitfall.start_x,dy=y-bitfall.start_y;
    int ax=dx<0?-dx:dx,ay=dy<0?-dy:dy;
    if(bitfall.axis==BIT_AXIS_NONE){
        if(ax>=8&&ax>ay)bitfall.axis=BIT_AXIS_HORIZONTAL;
        else if(ay>=8&&ay>ax)bitfall.axis=BIT_AXIS_VERTICAL;
    }
    if(bitfall.axis!=BIT_AXIS_VERTICAL||ay<18)return;
    bitfall.gesture_handled=1;
    /* Vertical gestures never apply their horizontal coordinates. */
    if(dy<0)bitfall_rotate();else bitfall_drop();
}
void bitfall_touch(int x,int y,int phase) {
    if(phase==VIBES_TOUCH_UP){
        int action=bitfall.contact;
        if(action==BIT_DRAG&&region(x,y)==BIT_DRAG){
            follow(x,y);
            slide();
        }else if(action==BIT_START&&region(x,y)==BIT_START)new_run();
        bitfall_pause();
        return;
    }
    if(phase==VIBES_TOUCH_DOWN){
        bitfall.contact=region(x,y);bitfall.touch_x=x;
        bitfall.start_x=x;bitfall.start_y=y;bitfall.gesture_handled=0;
        bitfall.drag_column=bitfall.x;bitfall.axis=BIT_AXIS_NONE;return;
    }
    if(bitfall.contact==BIT_DRAG){
        if(region(x,y)==BIT_DRAG)follow(x,y);
    }else if(region(x,y)!=bitfall.contact)bitfall_pause();
}
void bitfall_step(void) {
    random_next(); /* Timing varies subsequent runs, with deterministic replay. */
    if(bitfall.state==BIT_CLEARING){
        if(--bitfall.flash>0)return;
        int dest=0;unsigned cleared=0;
        for(int y=0;y<12;++y){
            if(bitfall.clear_mask&(1u<<y)){++cleared;continue;}
            for(int x=0;x<6;++x)bitfall.cells[dest*6+x]=bitfall.cells[y*6+x];++dest;
        }
        for(int i=dest*6;i<72;++i)bitfall.cells[i]=0;
        bitfall.lines+=cleared;if(bitfall.lines>999999)bitfall.lines=999999;
        bitfall.score+=100*cleared;if(bitfall.score>999999)bitfall.score=999999;
        if(bitfall.score>bitfall.best)bitfall.best=bitfall.score;
        spawn();return;
    }
    if(bitfall.state!=BIT_PLAYING)return;
    slide();
    unsigned speed=bitfall.lines/10;int interval=speed>=10?16:56-(int)speed*4;
    if(!bitfall_collision(bitfall.x,bitfall.y-1,bitfall.rotation)){
        if(++bitfall.gravity>=interval){--bitfall.y;bitfall.gravity=0;}
    }else bitfall.gravity=0;
    /* Ground budget is never reset by movement/rotation, including ledge hops. */
    if(bitfall_collision(bitfall.x,bitfall.y-1,bitfall.rotation)&&++bitfall.grounded>=20)lock();
}
static void cell(uint16_t *pixels,int x,int y,int style) {
    if(x<0||x>=6||y<0||y>=12)return;
    int px=34+x*10,py=128-(y+1)*128/12,height=(128-y*128/12)-py;
    ui_rect(pixels,px+1,py+1,8,height-2,style==2?RGB(15,31,29):style==1?RGB(9,18,21):RGB(8,13,15));
    if(!style)ui_rect(pixels,px+2,py+2,6,height-4,RGB(1,3,5));
}
void bitfall_render(uint16_t *pixels) {
    const uint16_t cyan=RGB(15,31,29),white=RGB(29,30,31),muted=RGB(20,23,27);
    ui_rect(pixels,0,0,128,128,RGB(1,2,4));
    ui_text(pixels,2,4,"SCORE",muted);ui_number(pixels,2,16,bitfall.score,white);
    ui_rect(pixels,33,0,62,128,RGB(4,7,10));ui_rect(pixels,34,0,60,128,RGB(1,3,5));
    for(int y=0;y<12;++y)for(int x=0;x<6;++x){
        if(bitfall.cells[y*6+x])cell(pixels,x,y,1);
        else ui_rect(pixels,39+x*10,128-(y+1)*128/12+5,1,1,RGB(4,6,9));
        if(bitfall.state==BIT_CLEARING&&(bitfall.clear_mask&(1u<<y)))cell(pixels,x,y,2);
    }
    if(bitfall.state==BIT_PLAYING||bitfall.state==BIT_READY){
        int landing=bitfall_landing();
        for(unsigned i=0;i<counts[bitfall.kind];++i){
            int dx,dy;offset(bitfall.kind,bitfall.rotation,i,&dx,&dy);cell(pixels,bitfall.x+dx,landing+dy,0);
        }
        for(unsigned i=0;i<counts[bitfall.kind];++i){
            int dx,dy;offset(bitfall.kind,bitfall.rotation,i,&dx,&dy);cell(pixels,bitfall.x+dx,bitfall.y+dy,2);
        }
    }
    ui_text(pixels,100,4,"NEXT",muted);
    for(unsigned i=0;i<counts[bitfall.next];++i){
        int dx,dy;offset(bitfall.next,0,i,&dx,&dy);ui_rect(pixels,110+dx*5,27-dy*5,4,4,cyan);
    }
    ui_text(pixels,100,48,"LV",muted);ui_number(pixels,100,60,1+bitfall.lines/10,white);
    if(bitfall.state==BIT_READY||bitfall.state==BIT_OVER){
        ui_rect(pixels,8,45,112,69,cyan);ui_rect(pixels,10,47,108,65,RGB(1,3,5));
        ui_text(pixels,bitfall.state==BIT_READY?43:37,53,bitfall.state==BIT_READY?"BITFALL":"GAME OVER",white);
        if(bitfall.state==BIT_READY){
            ui_text(pixels,43,68,"UP TURN",muted);ui_text(pixels,37,81,"DOWN DROP",muted);
        }else {ui_text(pixels,25,73,"ROWS",muted);ui_number(pixels,61,74,bitfall.lines,white);}
        ui_text(pixels,28,98,bitfall.state==BIT_READY?"TAP TO START":"TAP TO RETRY",cyan);
    }
}
void bitfall_icon(uint16_t *pixels,int x,int y) {
    ui_rect(pixels,x,y,32,32,RGB(1,3,5));
    for(int i=0;i<5;++i)ui_rect(pixels,x+1+i*6,y+25,5,5,RGB(9,18,21));
    ui_rect(pixels,x+13,y+7,5,5,RGB(15,31,29));
    ui_rect(pixels,x+7,y+13,5,5,RGB(15,31,29));ui_rect(pixels,x+13,y+13,5,5,RGB(15,31,29));
}
