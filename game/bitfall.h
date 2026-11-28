#ifndef VIBES_BITFALL_H
#define VIBES_BITFALL_H
#include <stdint.h>
enum { BIT_READY, BIT_PLAYING, BIT_CLEARING, BIT_OVER };
enum { BIT_NONE, BIT_DRAG, BIT_START };
enum { BIT_AXIS_NONE, BIT_AXIS_HORIZONTAL, BIT_AXIS_VERTICAL };
typedef struct {
    uint8_t cells[72]; /* Six columns, twelve rows; row zero is the floor. */
    uint32_t score, lines, random, best, clear_mask;
    int kind, rotation, x, y, next, state;
    int gravity, grounded, flash, contact, touch_x;
    int start_x, start_y, gesture_handled, drag_column, axis;
} Bitfall;
extern Bitfall bitfall;
void bitfall_reset(void);
void bitfall_touch(int x,int y,int phase);
void bitfall_pause(void);
void bitfall_step(void);
void bitfall_render(uint16_t *pixels);
void bitfall_icon(uint16_t *pixels,int x,int y);
__attribute__((used,noinline)) int bitfall_collision(int x,int y,int rotation);
__attribute__((used,noinline)) int bitfall_landing(void);
__attribute__((used,noinline)) void bitfall_move_to(int column);
__attribute__((used,noinline)) void bitfall_rotate(void);
__attribute__((used,noinline)) void bitfall_drop(void);
#endif
