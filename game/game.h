#ifndef DX3_GAME_H
#define DX3_GAME_H
#include <stdint.h>
enum { WAITING, PLAYING, CLEARED, GAME_OVER };
typedef struct {
    int x, y, vx, vy, paddle, score, lives, level, state, remaining;
    uint8_t bricks[24];
} Game;
extern Game game;
__attribute__((noinline)) void game_reset(void);
__attribute__((noinline)) void game_touch(int x, int pressed);
__attribute__((noinline)) void game_step(void);
__attribute__((noinline)) void game_render(uint16_t *pixels);
#endif
