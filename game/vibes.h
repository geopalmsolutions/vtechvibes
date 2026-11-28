#ifndef VIBES_H
#define VIBES_H
#include <stdint.h>
enum { VIBES_TOUCH_MOVE, VIBES_TOUCH_DOWN, VIBES_TOUCH_UP };
typedef struct {
    const char *id, *title_top, *title_bottom;
    void (*reset)(void);
    void (*touch)(int x, int y, int phase);
    void (*step)(void);
    void (*render)(uint16_t *pixels);
    void (*icon)(uint16_t *pixels, int x, int y);
    void (*pause)(void); /* Optional: cancel a partial gesture without resetting the app. */
    void (*swipe)(int direction); /* Optional: left=0, right=1, up=2, down=3. */
    unsigned continuous_touch; /* Request raw movement while this app is active. */
} VibesApp;
extern const VibesApp vibes_apps[];
extern const unsigned vibes_app_count;
typedef struct { int active, selected; unsigned started; } Vibes;
extern Vibes vibes;
__attribute__((noinline)) void vibes_reset(void);
__attribute__((noinline)) void vibes_touch(int x, int y, int pressed);
__attribute__((noinline)) void vibes_swipe(int direction);
__attribute__((noinline)) void vibes_step(void);
__attribute__((noinline)) void vibes_render(uint16_t *pixels);
__attribute__((noinline)) int vibes_home(void);
__attribute__((used,noinline)) int vibes_continuous_touch(void);
#endif
