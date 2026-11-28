#ifndef VIBES_2048_H
#define VIBES_2048_H
#include <stdint.h>
enum { TILE_PLAYING, TILE_WON, TILE_OVER };
enum { TILE_LEFT, TILE_RIGHT, TILE_UP, TILE_DOWN };
typedef struct {
    uint8_t cells[16]; /* Powers of two: 0 empty, 1 means 2, 11 means 2048. */
    uint32_t score, random;
    int state, start_x, start_y, tracking, handled, won;
} Game2048;
extern Game2048 game2048;
__attribute__((noinline)) void game2048_reset(void);
__attribute__((noinline)) void game2048_touch(int x, int y, int pressed);
__attribute__((noinline)) void game2048_swipe(int direction);
__attribute__((used,noinline)) int game2048_move(int direction);
__attribute__((noinline)) void game2048_step(void);
__attribute__((noinline)) void game2048_render(uint16_t *pixels);
void game2048_icon(uint16_t *pixels, int x, int y);
void game2048_pause(void);
#endif
