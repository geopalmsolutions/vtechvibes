#include "game2048.h"
#include "ui.h"
#include "vibes.h"

__attribute__((used)) Game2048 game2048;
static const uint16_t colors[] = {
    RGB(5,8,13), RGB(29,28,25), RGB(30,26,18), RGB(31,19,10),
    RGB(31,13,7), RGB(30,8,12), RGB(28,7,19), RGB(23,10,29),
    RGB(17,11,30), RGB(10,17,30), RGB(5,23,27), RGB(7,27,21)
};
static uint32_t next_random(void) {
    uint32_t x=game2048.random;
    if (!x) x=0x204854u;
    x ^= x<<13; x ^= x>>17; x ^= x<<5;
    game2048.random=x;
    return x;
}
static void spawn(void) {
    unsigned empty[16], count=0;
    for (unsigned i=0; i<16; ++i) if (!game2048.cells[i]) empty[count++]=i;
    if (count) {
        unsigned index=empty[next_random()%count];
        game2048.cells[index]=next_random()%10 ? 1 : 2;
    }
}
static int can_move(void) {
    for (int y=0; y<4; ++y) for (int x=0; x<4; ++x) {
        unsigned value=game2048.cells[y*4+x];
        if (!value) return 1;
        if (value<31 && ((x<3 && value==game2048.cells[y*4+x+1]) ||
                        (y<3 && value==game2048.cells[(y+1)*4+x]))) return 1;
    }
    return 0;
}
void game2048_reset(void) {
    for (int i=0; i<16; ++i) game2048.cells[i]=0;
    game2048.score=0; game2048.random=0x204854u;
    game2048.state=TILE_PLAYING; game2048.won=0;
    game2048.start_x=0; game2048.start_y=0;
    game2048.tracking=0; game2048.handled=0;
    spawn(); spawn();
}
int game2048_move(int direction) {
    if (direction<0 || direction>3 || game2048.state!=TILE_PLAYING) return 0;
    int changed=0;
    for (int line=0; line<4; ++line) {
        unsigned indices[4], compact[4], output[4]={0,0,0,0};
        int count=0, used=0;
        for (int i=0; i<4; ++i) {
            int position=(direction==TILE_RIGHT || direction==TILE_DOWN) ? 3-i : i;
            unsigned index=direction<2 ? line*4+position : position*4+line;
            indices[i]=index;
            if (game2048.cells[index]) compact[count++]=game2048.cells[index];
        }
        for (int i=0; i<count; ++i) {
            unsigned value=compact[i];
            if (i+1<count && value==compact[i+1] && value<31) {
                ++value; ++i;
                uint32_t points=1u<<value;
                game2048.score=UINT32_MAX-game2048.score<points ? UINT32_MAX : game2048.score+points;
            }
            output[used++]=value;
        }
        for (int i=0; i<4; ++i) {
            if (game2048.cells[indices[i]]!=output[i]) changed=1;
            game2048.cells[indices[i]]=(uint8_t)output[i];
        }
    }
    if (changed) spawn();
    if (!game2048.won) for (int i=0; i<16; ++i) if (game2048.cells[i]>=11) {
        game2048.won=1; game2048.state=TILE_WON; break;
    }
    if (game2048.state==TILE_PLAYING && !can_move()) game2048.state=TILE_OVER;
    return changed;
}
static void update_gesture(int x, int y) {
    if (!game2048.tracking || game2048.handled) return;
    int dx=x-game2048.start_x, dy=y-game2048.start_y;
    int ax=dx<0 ? -dx : dx, ay=dy<0 ? -dy : dy;
    if (ax<18 && ay<18) return;
    game2048_swipe(ax>=ay ? (dx<0 ? TILE_LEFT : TILE_RIGHT) : (dy<0 ? TILE_UP : TILE_DOWN));
}
void game2048_touch(int x, int y, int pressed) {
    if (pressed==VIBES_TOUCH_UP) {
        if (game2048.state==TILE_PLAYING && x>=0 && y>=0 && x<128 && y<128)
            update_gesture(x,y);
        game2048_pause();
        return;
    }
    if (x<0 || y<0 || x>=128 || y>=128) return;
    if (game2048.state!=TILE_PLAYING) {
        if (pressed) {
            if (game2048.state==TILE_OVER) game2048_reset();
            else { game2048.state=can_move() ? TILE_PLAYING : TILE_OVER; game2048.tracking=0; }
        }
        return;
    }
    if (pressed) {
        game2048.start_x=x; game2048.start_y=y;
        game2048.tracking=1; game2048.handled=0;
        return;
    }
    update_gesture(x,y);
}
void game2048_swipe(int direction) {
    if (direction<0 || direction>3 || game2048.state!=TILE_PLAYING ||
        !game2048.tracking || game2048.handled) return;
    game2048.handled=1;
    game2048_move(direction);
}
void game2048_step(void) {
    /* Human input timing varies future tile positions without another firmware API. */
    game2048.random+=0x9e3779b9u;
}
void game2048_pause(void) {
    game2048.tracking=0; game2048.handled=0;
}
static void label(uint16_t *pixels, int x, int y, uint32_t value, uint16_t color) {
    char text[11]; unsigned count=0;
    do { text[count++]=(char)('0'+value%10); value/=10; } while (value);
    for (unsigned i=0; i<count/2; ++i) {
        char tmp=text[i]; text[i]=text[count-1-i]; text[count-1-i]=tmp;
    }
    text[count]=0;
    ui_text(pixels,x,y,text,color);
}
void game2048_render(uint16_t *pixels) {
    uint16_t white=RGB(31,31,31), dark=RGB(4,5,7);
    ui_rect(pixels,0,0,128,128,RGB(1,2,5));
    ui_text(pixels,8,7,"SCORE",RGB(17,20,25));
    ui_number(pixels,44,8,game2048.score,white);
#ifdef INPUT_TRACE
    ui_text(pixels,95,7,"REC",RGB(31,12,10));
#else
    ui_text(pixels,95,7,"2048",RGB(7,28,31));
#endif
    for (int y=0; y<4; ++y) for (int x=0; x<4; ++x) {
        unsigned value=game2048.cells[y*4+x];
        int left=13+x*26, top=23+y*26;
        ui_rect(pixels,left,top,24,24,colors[value<12 ? value : 11]);
        if (value) {
            uint32_t number=1u<<value, n=number; int digits=0;
            do { ++digits; n/=10; } while (n);
            if (digits<=4) label(pixels,left+(25-digits*6)/2,top+8,number,value<=2 ? dark : white);
            else if (digits<=6) ui_number(pixels,left+(25-digits*4)/2,top+9,number,white);
            else ui_text(pixels,left+3,top+8,"MAX",white);
        }
    }
    if (game2048.state!=TILE_PLAYING) {
        ui_rect(pixels,8,47,112,44,RGB(7,28,31));
        ui_rect(pixels,10,49,108,40,RGB(2,4,9));
        ui_text(pixels,game2048.state==TILE_WON ? 43 : 25,56,
                game2048.state==TILE_WON ? "YOU WIN" : "NO MORE MOVES",white);
        ui_text(pixels,game2048.state==TILE_WON ? 13 : 28,74,
                game2048.state==TILE_WON ? "TAP TO KEEP GOING" : "TAP TO RETRY",RGB(7,28,31));
    }
}
void game2048_icon(uint16_t *pixels, int x, int y) {
    ui_rect(pixels,x,y,32,32,RGB(2,3,8));
    for (int row=0; row<4; ++row) for (int col=0; col<4; ++col)
        ui_rect(pixels,x+1+col*8,y+1+row*8,6,6,colors[1+(row+col)%8]);
}
