/* Temporary diagnostic. Only overwrite an exact, PC-prepared one-use file. */
#include "input_trace.h"
#include "trace_token.h"
#include "game2048.h"
#include "vibes.h"

#define CALL1(slot,a) ((uint32_t(*)(uint32_t))(*(volatile uint32_t *)(0x6b0+(slot))))((uint32_t)(a))
#define CALL2(slot,a,b) ((uint32_t(*)(uint32_t,uint32_t))(*(volatile uint32_t *)(0x6b0+(slot))))((uint32_t)(a),(uint32_t)(b))
#define CALL3(slot,a,b,c) ((uint32_t(*)(uint32_t,uint32_t,uint32_t))(*(volatile uint32_t *)(0x6b0+(slot))))((uint32_t)(a),(uint32_t)(b),(uint32_t)(c))
typedef struct { uint32_t frame, raw, translated, flags; } TraceEvent;
typedef struct {
    uint8_t token[64];
    uint32_t magic, count, dropped, frames, exit_event, score, flags, checksum;
    TraceEvent events[505];
    uint32_t commit[4];
} InputTrace;
typedef struct { uint32_t frame, attempted; } TraceState;
_Static_assert(sizeof(InputTrace)==8192, "Trace file must stay bounded");
__attribute__((used)) InputTrace input_trace;
__attribute__((used)) TraceState trace_state;

static uint32_t flags(void) {
    return ((uint32_t)(vibes.active+1)&255) | ((uint32_t)game2048.state<<8) |
           ((uint32_t)game2048.tracking<<16) | ((uint32_t)game2048.handled<<17);
}
__attribute__((used,noinline)) void input_trace_init(void) {
    uint8_t *data=(uint8_t *)&input_trace;
    for (unsigned i=0; i<sizeof(input_trace); ++i) data[i]=0;
    for (unsigned i=0; i<64; ++i) input_trace.token[i]=trace_token[i];
    input_trace.magic=0x31525456u; /* VTR1 */
    input_trace.commit[3]=0xa55aa55au; /* A partial write must not look complete. */
    trace_state.frame=0; trace_state.attempted=0;
}
__attribute__((used,noinline)) void input_trace_tick(void) { ++trace_state.frame; }
__attribute__((used,noinline)) void input_trace_event(uint32_t raw, uint32_t translated) {
    if (vibes.active!=1 || trace_state.attempted) return;
    if (input_trace.count>=505) { ++input_trace.dropped; return; }
    TraceEvent *event=&input_trace.events[input_trace.count++];
    event->frame=trace_state.frame; event->raw=raw;
    event->translated=translated; event->flags=flags();
}
static int prepared(int fd) {
    uint8_t buffer[512];
    for (unsigned offset=0; offset<sizeof(input_trace); offset+=sizeof(buffer)) {
        if (CALL3(0xc20,fd,buffer,sizeof(buffer))!=sizeof(buffer)) return 0;
        for (unsigned i=0; i<sizeof(buffer); ++i) {
            unsigned index=offset+i;
            if (buffer[i]!=(index<64 ? trace_token[index] : 0)) return 0;
        }
    }
    if (CALL3(0xc20,fd,buffer,1)!=0) return 0; /* Reject larger files too. */
    return CALL3(0xc2c,fd,0,0)==0;
}
__attribute__((used,noinline)) void input_trace_save(uint32_t exit_event) {
    if (!input_trace.count || trace_state.attempted) return;
    trace_state.attempted=1;
    input_trace.frames=trace_state.frame;
    input_trace.exit_event=exit_event;
    input_trace.score=game2048.score;
    input_trace.flags=flags();
    uint32_t checksum=2166136261u;
    const uint8_t *data=(const uint8_t *)&input_trace;
    for (unsigned i=64; i<sizeof(input_trace); ++i)
        if (i<92 || i>=96) checksum=(checksum^data[i])*16777619u;
    input_trace.checksum=checksum;
    static const char *const paths[]={"A:\\DOWNLOAD\\VIBESTRC.BIN","F:\\DOWNLOAD\\VIBESTRC.BIN"};
    for (unsigned i=0; i<2; ++i) {
        int fd=(int)CALL2(0xc18,paths[i],2); /* Existing read/write; never create/truncate. */
        if (fd<0) continue;
        if (!prepared(fd)) { CALL1(0xc1c,fd); continue; }
        CALL3(0xc24,fd,&input_trace,sizeof(input_trace));
        CALL1(0xc1c,fd);
        return; /* Never retry a write, including a partial/failed write. */
    }
}
