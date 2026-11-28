#ifndef VIBES_UI_H
#define VIBES_UI_H
#include <stdint.h>
#define RGB(r,g,b) ((uint16_t)(((r)<<10)|((g)<<5)|(b)))
void ui_rect(uint16_t *pixels, int x, int y, int width, int height, uint16_t color);
void ui_text(uint16_t *pixels, int x, int y, const char *text, uint16_t color);
void ui_number(uint16_t *pixels, int x, int y, uint32_t number, uint16_t color);
#endif
