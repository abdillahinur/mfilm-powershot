/* CHDK module lifecycle wrapper for the complete original film OS. GPL-2.0-or-later. */
#include "compat.h"
#include "camera_info.h"
#include "module_def.h"
#include "simple_module.h"
#include "gui.h"
#include "gui_draw.h"
#include "task.h"
#include "clock.h"
#include "meminfo.h"
#include "runtime.h"

#ifdef MF_CAPTURE
#include "capture.h"
#define OPENING_SCREEN (mf_capture_roll_ended ? FOS_OPEN_END : FOS_OPEN_SHELF)
#else
#define OPENING_SCREEN FOS_OPEN_SHELF
#endif

int mf_chdk_init(void);
void mf_chdk_shutdown(void);
volatile int mf_abort_requested;
static volatile int running,finished;
static unsigned finished_at;
static gui_handler *previous_gui;
static void redraw(int enforce) { if(enforce) fos_ui_overdrawn(0,FOS_H); }
static int keys(void) { return 1; }
static void menu(void) { /* MENU is polled as FK_MENU by the worker. */ }
static gui_handler handler={GUI_MODE_MODULE,redraw,keys,menu,0,GUI_MODE_FLAG_NODRAWRESTORE};

static int admit_worker(void)
{
    cam_meminfo mem; GetMemInfo(&mem);
    /* Admission reserve is provisional; hardware memory diagnostics must validate it. */
    if(mem.free_size<=256*1024) return 0;
    size_t initial_ceiling=1087704; /* HW-USER-002; total free heap, not a contiguous block. */
    size_t free_now=(size_t)mem.free_size;
    if(free_now>initial_ceiling) free_now=initial_ceiling;
    mf_memory.limit=free_now-256*1024;
    mf_memory.block_limit=mem.free_block_max_size>0?(size_t)mem.free_block_max_size:0;
    return 1;
}

static void worker(void)
{
    if(admit_worker() && mf_chdk_init()) fos_ui_run(OPENING_SCREEN);
    else fos_port_log("M-Film initialization failed (assets, state, geometry or memory)");
    mf_chdk_shutdown(); finished_at=(unsigned)get_tick_count(); finished=1;
    ExitTask();
}
static int run(void)
{
    if(running) return 0;
    mf_abort_requested=finished=0; running=1;
    previous_gui=gui_set_mode(&handler);
    if(!CreateTask("MFilm",0x19,16*1024,worker)) { running=0; gui_set_mode(previous_gui); return 1; }
    return 0;
}
static int can_unload(void)
{
    if(running&&finished&&(unsigned)((unsigned)get_tick_count()-finished_at)>100) {
        gui_set_mode(previous_gui); draw_restore(); running=0;
    }
    return !running;
}
static int exit_alt(void) { mf_abort_requested=1; return 0; }
libsimple_sym _librun={{0,0,can_unload,exit_alt,run}};
ModuleInfo _module_info={
    MODULEINFO_V1_MAGICNUM,sizeof(ModuleInfo),SIMPLE_MODULE_VERSION,
    REQUIRE_CHDK_MAIN,0,OPT_ARCHITECTURE,12989,
    (int32_t)"M-Film (experimental)",MTYPE_TOOL,&_librun.base,
    ANY_VERSION,CAM_SCREEN_VERSION,CAM_SENSOR_VERSION,ANY_VERSION,0x2a
};
