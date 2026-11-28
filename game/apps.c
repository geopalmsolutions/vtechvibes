#include "vibes.h"
#include "game.h"
#include "game2048.h"
#include "bitfall.h"
#include "ui.h"

static void brick_touch(int x, int y, int pressed) {
    (void)y;
    if (pressed!=VIBES_TOUCH_UP) game_touch(x, pressed==VIBES_TOUCH_DOWN);
}
static void brick_icon(uint16_t *pixels, int x, int y) {
    const uint16_t colors[] = {RGB(31,9,10), RGB(31,25,5), RGB(10,27,18)};
    ui_rect(pixels,x,y,32,32,RGB(2,3,8));
    for (int row=0; row<3; ++row)
        for (int col=0; col<3; ++col)
            ui_rect(pixels,x+2+col*10,y+3+row*6,8,4,colors[row]);
    ui_rect(pixels,x+20,y+22,3,3,RGB(31,31,31));
    ui_rect(pixels,x+8,y+28,16,3,RGB(6,28,31));
}

/* Add each built-in app here, with its own persistent in-memory state. */
const VibesApp vibes_apps[] = {
    {"brick-breaker", "BRICK", "BREAKER", game_reset, brick_touch,
     game_step, game_render, brick_icon, 0, 0, 0},
    {"2048", "2048", "SWIPE", game2048_reset, game2048_touch,
     game2048_step, game2048_render, game2048_icon, game2048_pause, game2048_swipe, 0},
    {"bitfall", "BITFALL", "DRAG", bitfall_reset, bitfall_touch,
     bitfall_step, bitfall_render, bitfall_icon, bitfall_pause, 0, 1},
};
const unsigned vibes_app_count = sizeof(vibes_apps)/sizeof(vibes_apps[0]);
_Static_assert(sizeof(vibes_apps)/sizeof(vibes_apps[0]) > 0, "Vibes needs an app");
_Static_assert(sizeof(vibes_apps)/sizeof(vibes_apps[0]) <= 8, "At most eight bundled apps");
