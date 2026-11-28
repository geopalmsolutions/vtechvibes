#include <stdint.h>
#include "game.h"
#ifdef VIBES
#include "vibes.h"
#endif
#include "api_signatures.h"
#ifdef INPUT_TRACE
#include "input_trace.h"
#endif

#define CALL0(slot) ((uint32_t(*)(void))(*(volatile uint32_t *)(0x6b0+(slot))))()
#define CALL1(slot,a) ((uint32_t(*)(uint32_t))(*(volatile uint32_t *)(0x6b0+(slot))))((uint32_t)(a))
#define CALL2(slot,a,b) ((uint32_t(*)(uint32_t,uint32_t))(*(volatile uint32_t *)(0x6b0+(slot))))((uint32_t)(a),(uint32_t)(b))
typedef struct { int16_t width, height, format, reserved; uint16_t *pixels; } Layer;
static const uint32_t memory_config[8] = {0x8000,0x8000,0x8000,0x8000,0,0x96000,0x96000,0x258000};
#ifdef VIBES
/* Reference API 0x2c90: persistent 24-byte region descriptors. Selector zero
 * produces 0x33 movement while held. Zero delay/distance enables every change.
 * Only BITFALL requests this table; restore the original pointer/count on leave. */
typedef struct {
    uint8_t kind,reserved;
    int16_t x,y,width,height,delay,hold,padding;
    uint32_t distance,event;
} TouchRegion;
_Static_assert(sizeof(TouchRegion)==24,"Firmware touch descriptor ABI");
static const TouchRegion drag_region={0,0,0,0,128,128,0,0,0,0,0};
#endif

static int api_compatible(void) {
    for (unsigned i = 0; i < sizeof(api_signatures)/sizeof(api_signatures[0]); ++i) {
        uint32_t address = *(volatile uint32_t *)(0x6b0 + api_signatures[i].slot);
        if (address < 0x10000 || address >= 0x400000 || (address & 3)) return 0;
        for (unsigned j = 0; j < 4; ++j)
            if (((volatile uint32_t *)address)[j] != api_signatures[i].words[j]) return 0;
    }
    return 1;
}

__attribute__((section(".text.entry")))
uint32_t app_entry(uint32_t ignored) {
    (void)ignored;
    if (!api_compatible()) return 0;
    CALL1(0x2c18, 0);
    CALL1(0x12c0, memory_config);
    CALL1(0x235c, 5);
    uint16_t *buffers[4];
    for (unsigned i = 0; i < 4; ++i) {
        uint32_t address = CALL1(0x12b4, i);
        if (address < 0x508150 || address > 0x01ff8000 || (address & 63)) return 0;
        buffers[i] = (uint16_t *)address;
        for (unsigned j = 0; j < i; ++j)
            if (address < (uint32_t)buffers[j] + 0x8000 && address + 0x8000 > (uint32_t)buffers[j]) return 0;
    }
    for (unsigned i = 0; i < 4; ++i) {
        Layer layer = {128,128,4,0,buffers[i]};
        CALL2(0x2398, i, &layer);
        CALL1(0x23bc, i);
    }
    CALL1(0x2360, 1);
    uint32_t graphics = CALL0(0x2384);
    CALL2(0xf10, graphics, 1);
    CALL2(0x19fc, 255, 255);
#ifdef VIBES
    vibes_reset();
#ifdef INPUT_TRACE
    input_trace_init();
#endif
#else
    game_reset();
#endif
    CALL0(0x172c);
    CALL1(0x2c18, 1);
    uint32_t exit_event = 0;
#ifdef VIBES
    uint32_t previous_touch=0,previous_count=0;
    int drag_configured=0;
#endif
    for (;;) {
#ifdef VIBES
        int wants_drag=vibes_continuous_touch();
        if(wants_drag&&!drag_configured){
            previous_touch=CALL1(0x2ca0,&previous_count);
            if(previous_count>20 || (previous_count &&
               (previous_touch<0x10000 || previous_touch>0x01ffffe0-previous_count*24 || (previous_touch&3)))) {
                exit_event=0xf0a10000;goto done;
            }
            CALL2(0x2c90,&drag_region,1);drag_configured=1;
        }else if(!wants_drag&&drag_configured){
            CALL2(0x2c90,previous_touch,previous_count);drag_configured=0;
        }
#endif
        for (unsigned count = 0; count < 16; ++count) {
            uint32_t event = CALL0(0x1724);
            if (!event) break;
#ifdef INPUT_TRACE
            uint32_t raw_event=event;
#endif
            event = CALL1(0x17d0, event);
#ifdef INPUT_TRACE
            input_trace_event(raw_event,event);
#endif
            if ((event & 0xf0000000) == 0xf0000000) { exit_event = event; goto done; }
            if ((event & 0xf0000000) == 0x50000000) {
                if ((event & 0xffff) == 0x10e) {
#ifdef INPUT_TRACE
                    input_trace_save(event);
#endif
#ifdef VIBES
                    if (vibes_home()) { CALL0(0x172c); break; }
#endif
                    exit_event = 0xf0a10000; goto done;
                }
                if ((event & 0xffff) == 0x104) { exit_event = 0xf0a00002; goto done; }
            }
            uint32_t kind = event & 0xff000000;
#ifdef VIBES
            /* Firmware emits classified swipes instead of raw movement when recognized. */
            if (kind>=0x34000000 && kind<=0x37000000) {
                static const int directions[4]={1,0,3,2};
                vibes_swipe(directions[(kind>>24)-0x34]);
                continue;
            }
            if (kind==0x30000000) {
                /* Release can be the only endpoint of a physical swipe. */
                vibes_touch((int)(event&0xfff),(int)((event>>12)&0xfff),VIBES_TOUCH_UP);
                continue;
            }
#endif
            if (kind == 0x31000000 || kind == 0x33000000) {
                unsigned x = event & 0xfff, y = (event >> 12) & 0xfff;
                if (x < 128 && y < 128) {
#ifdef VIBES
                    vibes_touch((int)x, (int)y, kind == 0x31000000);
#else
                    game_touch((int)x, kind == 0x31000000);
#endif
                }
            }
        }
#ifdef VIBES
        vibes_step();
        vibes_render(buffers[0]);
#else
        game_step();
        game_render(buffers[0]);
#endif
        CALL0(0x2368);
        CALL1(0x1250, 16);
#ifdef INPUT_TRACE
        input_trace_tick();
#endif
    }
done:
#ifdef VIBES
    if(drag_configured)CALL2(0x2c90,previous_touch,previous_count);
#endif
#ifdef INPUT_TRACE
    input_trace_save(exit_event);
#endif
    CALL1(0x2c18, 0);
    CALL0(0x1f1c);
    CALL0(0x1a20);
    return exit_event;
}
