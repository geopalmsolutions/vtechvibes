#include "ui.h"
static const uint8_t numbers[10][7] = {
 {14,17,19,21,25,17,14},{4,12,4,4,4,4,14},{14,17,1,2,4,8,31},
 {30,1,1,14,1,1,30},{2,6,10,18,31,2,2},{31,16,16,30,1,1,30},
 {14,16,16,30,17,17,14},{31,1,2,4,8,8,8},{14,17,17,14,17,17,14},
 {14,17,17,15,1,1,14}
};
static const uint8_t small_numbers[10][5] = {
 {7,5,5,5,7},{2,6,2,2,7},{7,1,7,4,7},{7,1,7,1,7},{5,5,7,1,1},
 {7,4,7,1,7},{7,4,7,5,7},{7,1,1,1,1},{7,5,7,5,7},{7,5,7,1,7}
};
static const uint8_t letters[26][7] = {
 {14,17,17,31,17,17,17},{30,17,17,30,17,17,30},{14,17,16,16,16,17,14},
 {30,17,17,17,17,17,30},{31,16,16,30,16,16,31},{31,16,16,30,16,16,16},
 {14,17,16,23,17,17,15},{17,17,17,31,17,17,17},{14,4,4,4,4,4,14},
 {7,2,2,2,18,18,12},{17,18,20,24,20,18,17},{16,16,16,16,16,16,31},
 {17,27,21,21,17,17,17},{17,25,21,19,17,17,17},{14,17,17,17,17,17,14},
 {30,17,17,30,16,16,16},{14,17,17,17,21,18,13},{30,17,17,30,20,18,17},
 {15,16,16,14,1,1,30},{31,4,4,4,4,4,4},{17,17,17,17,17,17,14},
 {17,17,17,17,17,10,4},{17,17,17,21,21,21,10},{17,17,10,4,10,17,17},
 {17,17,10,4,4,4,4},{31,1,2,4,8,16,31}
};
void ui_rect(uint16_t *pixels, int x, int y, int width, int height, uint16_t color) {
    for (int yy=y; yy<y+height && yy<128; ++yy)
        for (int xx=x; xx<x+width && xx<128; ++xx)
            if (xx>=0 && yy>=0) pixels[yy*128+xx]=color;
}
void ui_text(uint16_t *pixels, int x, int y, const char *text, uint16_t color) {
    for (; *text; ++text,x+=6) {
        const uint8_t *glyph;
        if (*text>='A' && *text<='Z') glyph=letters[*text-'A'];
        else if (*text>='0' && *text<='9') glyph=numbers[*text-'0'];
        else continue;
        for (int row=0; row<7; ++row)
            for (int col=0; col<5; ++col)
                if (glyph[row] & (16>>col))
                    ui_rect(pixels,x+col,y+row,1,1,color);
    }
}
void ui_number(uint16_t *pixels, int x, int y, uint32_t number, uint16_t color) {
    uint8_t digits[10]; unsigned count=0;
    do { digits[count++]=(uint8_t)(number%10); number/=10; } while (number);
    while (count) {
        unsigned digit=digits[--count];
        for (int row=0; row<5; ++row) for (int col=0; col<3; ++col)
            if (small_numbers[digit][row] & (4>>col)) ui_rect(pixels,x+col,y+row,1,1,color);
        x+=4;
    }
}
