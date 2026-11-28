#include "vibes.h"
#include "ui.h"

/* Preserve the state symbol for bounded ARM verification and future app tooling. */
__attribute__((used)) Vibes vibes;

void vibes_reset(void) {
    vibes.active = -1;
    vibes.selected = 0;
    vibes.started = 0;
}
int vibes_home(void) {
    if (vibes.active < 0) return 0;
    if (vibes_apps[vibes.active].pause) vibes_apps[vibes.active].pause();
    vibes.selected = vibes.active;
    vibes.active = -1;
    return 1;
}
void vibes_touch(int x, int y, int pressed) {
    if (pressed==VIBES_TOUCH_UP) {
        if (vibes.active>=0) vibes_apps[vibes.active].touch(x,y,VIBES_TOUCH_UP);
        return;
    }
    if (x < 0 || y < 0 || x >= 128 || y >= 128) return;
    if (vibes.active >= 0) {
        vibes_apps[vibes.active].touch(x,y,pressed);
        return;
    }
    if (pressed!=VIBES_TOUCH_DOWN) return;
    if (x >= 8 && x < 120 && y >= 38 && y < 95) {
        unsigned bit = 1u << vibes.selected;
        if (!(vibes.started & bit)) {
            vibes_apps[vibes.selected].reset();
            vibes.started |= bit;
        }
        vibes.active = vibes.selected;
    } else if (vibes_app_count > 1 && y >= 98 && y < 114) {
        if (x >= 8 && x < 57)
            vibes.selected = vibes.selected ? vibes.selected-1 : (int)vibes_app_count-1;
        if (x >= 71 && x < 120)
            vibes.selected = (unsigned)(vibes.selected+1) < vibes_app_count ? vibes.selected+1 : 0;
    }
}
void vibes_swipe(int direction) {
    if (direction>=0 && direction<4 && vibes.active>=0 && vibes_apps[vibes.active].swipe)
        vibes_apps[vibes.active].swipe(direction);
}
void vibes_step(void) {
    if (vibes.active >= 0) vibes_apps[vibes.active].step();
}
int vibes_continuous_touch(void) {
    return vibes.active>=0 && vibes_apps[vibes.active].continuous_touch;
}
void vibes_render(uint16_t *pixels) {
    if (vibes.active >= 0) { vibes_apps[vibes.active].render(pixels); return; }
    const uint16_t white=RGB(30,31,31), cyan=RGB(7,28,31), muted=RGB(17,20,25);
    ui_rect(pixels,0,0,128,128,RGB(1,2,5));
    ui_rect(pixels,8,8,5,7,cyan);
    ui_rect(pixels,12,14,5,7,cyan);
    ui_rect(pixels,16,20,5,5,RGB(22,13,31));
    ui_rect(pixels,20,14,5,7,RGB(22,13,31));
    ui_rect(pixels,24,8,5,7,RGB(22,13,31));
    ui_text(pixels,39,9,"VIBES",white);
    ui_text(pixels,39,22,"YOUR APPS",muted);
    ui_rect(pixels,8,38,112,57,RGB(5,8,14));
    ui_rect(pixels,8,38,3,57,cyan);
    const VibesApp *app = &vibes_apps[vibes.selected];
    app->icon(pixels,17,48);
    ui_text(pixels,58,48,app->title_top,white);
    ui_text(pixels,58,60,app->title_bottom,white);
    ui_text(pixels,22,84,(vibes.started & (1u<<vibes.selected)) ? "TAP TO RESUME" : "TAP TO OPEN",cyan);
    if (vibes_app_count > 1) {
        ui_rect(pixels,8,98,49,16,RGB(5,8,14));
        ui_rect(pixels,71,98,49,16,RGB(5,8,14));
        ui_text(pixels,20,102,"PREV",white);
        ui_text(pixels,83,102,"NEXT",white);
    }
    ui_text(pixels,25,118,"HOME TO WATCH",muted);
}
