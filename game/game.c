#include "game.h"

Game game;
enum { FP = 256, RADIUS = 2, PADDLE_Y = 111, HALF_PADDLE = 14 };
#define RGB(r,g,b) ((uint16_t)(((r)<<10)|((g)<<5)|(b)))
static const uint16_t rows[4] = {RGB(31,12,6), RGB(31,7,20), RGB(18,12,31), RGB(5,26,28)};
static const uint8_t digits[10][5] = {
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

static int clamp(int v, int low, int high) { return v < low ? low : v > high ? high : v; }
static void dock_ball(void) {
    game.x = game.paddle * FP;
    game.y = (PADDLE_Y - RADIUS - 1) * FP;
    game.vx = 190;
    game.vy = -340 - clamp(game.level - 1, 0, 6) * 30;
    game.state = WAITING;
}
static void new_level(void) {
    for (int i = 0; i < 24; ++i) game.bricks[i] = 1;
    game.remaining = 24;
    dock_ball();
}
void game_reset(void) {
    game.paddle = 64;
    game.score = 0;
    game.lives = 3;
    game.level = 1;
    new_level();
}
void game_touch(int x, int pressed) {
    game.paddle = clamp(x, HALF_PADDLE + 2, 125 - HALF_PADDLE);
    if (game.state == GAME_OVER && pressed) game_reset();
    else if (game.state == CLEARED && pressed) { ++game.level; new_level(); }
    else if (game.state == WAITING) {
        game.x = game.paddle * FP;
        if (pressed) game.state = PLAYING;
    }
}
void game_step(void) {
    if (game.state != PLAYING) return;
    int old_x = game.x, old_y = game.y;
    game.x += game.vx;
    game.y += game.vy;
    if (game.x < 4 * FP) { game.x = 4 * FP; if (game.vx < 0) game.vx = -game.vx; }
    if (game.x > 123 * FP) { game.x = 123 * FP; if (game.vx > 0) game.vx = -game.vx; }
    if (game.y < 17 * FP) { game.y = 17 * FP; if (game.vy < 0) game.vy = -game.vy; }
    if (game.vy > 0 && old_y + RADIUS * FP <= PADDLE_Y * FP &&
        game.y + RADIUS * FP >= PADDLE_Y * FP &&
        game.x + RADIUS * FP >= (game.paddle - HALF_PADDLE) * FP &&
        game.x - RADIUS * FP <= (game.paddle + HALF_PADDLE) * FP) {
        int offset = (game.x >> 8) - game.paddle;
        game.y = (PADDLE_Y - RADIUS) * FP;
        game.vy = -340 - clamp(game.level - 1, 0, 6) * 30;
        game.vx = clamp(offset * 26, -320, 320);
        if (game.vx > -90 && game.vx < 90) game.vx = offset < 0 ? -90 : 90;
    }
    for (int i = 0; i < 24; ++i) {
        if (!game.bricks[i]) continue;
        int row = i / 6, col = i - row * 6;
        int left = 5 + col * 20, top = 23 + row * 9;
        if (game.x + RADIUS * FP < left * FP || game.x - RADIUS * FP >= (left + 18) * FP ||
            game.y + RADIUS * FP < top * FP || game.y - RADIUS * FP >= (top + 7) * FP) continue;
        game.bricks[i] = 0;
        game.score += 10;
        --game.remaining;
        if (old_y + RADIUS * FP <= top * FP) {
            game.y = (top - RADIUS - 1) * FP; game.vy = -game.vy;
        } else if (old_y - RADIUS * FP >= (top + 7) * FP) {
            game.y = (top + 7 + RADIUS) * FP; game.vy = -game.vy;
        } else {
            game.x = (old_x < left * FP ? left - RADIUS - 1 : left + 18 + RADIUS) * FP;
            game.vx = -game.vx;
        }
        if (!game.remaining) game.state = CLEARED;
        break;
    }
    if (game.y > 128 * FP) {
        if (--game.lives == 0) game.state = GAME_OVER;
        else dock_ball();
    }
}

static void rect(uint16_t *p, int x, int y, int w, int h, uint16_t color) {
    int right = clamp(x + w, 0, 128), bottom = clamp(y + h, 0, 128);
    x = clamp(x, 0, 128); y = clamp(y, 0, 128);
    for (int yy = y; yy < bottom; ++yy)
        for (int xx = x; xx < right; ++xx) p[yy * 128 + xx] = color;
}
static void text(uint16_t *p, int x, int y, const char *s, uint16_t color) {
    for (; *s; ++s, x += 6) {
        if (*s < 'A' || *s > 'Z') continue;
        for (int row = 0; row < 7; ++row)
            for (int col = 0; col < 5; ++col)
                if (letters[*s - 'A'][row] & (16 >> col)) rect(p, x + col, y + row, 1, 1, color);
    }
}
static void number(uint16_t *p, int x, int y, int n, int count, uint16_t color) {
    int divisor = count == 4 ? 1000 : count == 3 ? 100 : count == 2 ? 10 : 1;
    n = clamp(n, 0, 9999);
    for (; count; --count, x += 4, divisor /= 10) {
        int digit = n / divisor; n -= digit * divisor;
        for (int row = 0; row < 5; ++row)
            for (int col = 0; col < 3; ++col)
                if (digits[digit][row] & (4 >> col)) rect(p, x + col, y + row, 1, 1, color);
    }
}
void game_render(uint16_t *p) {
    for (int i = 0; i < 128 * 128; ++i) p[i] = RGB(1,2,5);
    text(p, 4, 3, "SCORE", RGB(16,23,29));
    number(p, 37, 4, game.score, 4, RGB(31,31,31));
    text(p, 77, 3, "LIVES", RGB(16,23,29));
    number(p, 113, 4, game.lives, 1, RGB(31,18,10));
    rect(p, 2, 13, 124, 1, RGB(6,10,17));
    rect(p, 1, 14, 1, 108, RGB(6,10,17));
    rect(p, 126, 14, 1, 108, RGB(6,10,17));
    for (int i = 0; i < 24; ++i) if (game.bricks[i]) {
        int row = i / 6, col = i - row * 6;
        rect(p, 5 + col * 20, 23 + row * 9, 18, 7, rows[row]);
        rect(p, 6 + col * 20, 23 + row * 9, 16, 1, RGB(31,27,28));
    }
    rect(p, game.paddle - HALF_PADDLE, PADDLE_Y, 28, 4, RGB(7,28,29));
    rect(p, game.paddle - HALF_PADDLE + 2, PADDLE_Y, 24, 1, RGB(25,31,31));
    if (game.state == PLAYING || game.state == WAITING) {
        rect(p, (game.x >> 8) - 2, (game.y >> 8) - 2, 4, 4, RGB(31,31,31));
    }
    if (game.state != PLAYING) {
        rect(p, 9, 64, 110, 31, RGB(3,5,10));
        if (game.state == WAITING) {
            text(p, 25, 68, "BRICK BREAKER", RGB(31,31,31));
            text(p, 31, 83, "TAP TO PLAY", RGB(9,29,30));
        } else if (game.state == CLEARED) {
            text(p, 31, 68, "WELL PLAYED", RGB(31,31,31));
            text(p, 16, 83, "TAP NEXT LEVEL", RGB(9,29,30));
        } else {
            text(p, 37, 68, "GAME OVER", RGB(31,31,31));
            text(p, 28, 83, "TAP TO RETRY", RGB(9,29,30));
        }
    }
    text(p, 19, 120, "SLIDE TO MOVE", RGB(12,18,25));
}
