/* GPL-2.0-or-later. Small standalone diagnostic for the pinned CHDK simple-module ABI. */
#include "compat.h"
#include "camera_info.h"
#include "gui.h"
#include "gui_draw.h"
#include "meminfo.h"
#include "module_def.h"
#include "simple_module.h"
#include "keyboard.h"

static gui_handler *previous;
static int running, log_error, last_key;
static cam_meminfo heap;

static void sample(const char *phase)
{
    memset(&heap, 0, sizeof(heap));
    GetMemInfo(&heap);
    FILE *f = fopen("A/CHDK/MFDIAG.LOG", "ab");
    if (!f) { log_error = 1; return; }
    char line[192];
    int n = sprintf(line, "%s %.24s %.8s %.16s %.12s free=%d largest=%d display=%dx%d key=%d\n",
                     phase, camera_info.platform, camera_info.platformsub, camera_info.build_number,
                     camera_info.build_svnrev, heap.free_size, heap.free_block_max_size,
                     camera_screen.width, camera_screen.height, last_key);
    if (n <= 0 || n >= (int)sizeof(line) || fwrite(line, 1, n, f) != n)
        log_error = 1;
    if (fclose(f)) log_error = 1;
}

static void redraw(int enforce)
{
    (void)enforce;
    char line[80];
    twoColors colors = MAKE_COLOR(COLOR_BLACK, COLOR_WHITE);
    draw_string(4, 4, "M-Film diagnostic    MENU to exit", colors);
    sprintf(line, "Free %d  largest %d", heap.free_size, heap.free_block_max_size);
    draw_string(4, 24, line, colors);
    draw_string(4, 44, log_error ? "Log write failed" : "SET to log a sample", colors);
}

static int input(void)
{
    int key = kbd_get_clicked_key();
    if (key) { last_key = key; sample("input"); }
    return 0;
}

static void finish(void)
{
    if (!running) return;
    gui_set_mode(previous);
    sample("leaving");
    running = 0;
}

static gui_handler handler = {GUI_MODE_MODULE, redraw, input, finish, 0, 0};
static int run(void)
{
    if (!running) {
        log_error = last_key = 0;
        sample("entered");
        previous = gui_set_mode(&handler);
        running = 1;
        sample("initialized");
    }
    return 0;
}
static int can_unload(void) { return !running; }
static int diag_exit_alt(void) { finish(); return 0; }
libsimple_sym _librun = {{0, 0, can_unload, diag_exit_alt, run}};
ModuleInfo _module_info = {
    MODULEINFO_V1_MAGICNUM, sizeof(ModuleInfo), SIMPLE_MODULE_VERSION,
    REQUIRE_CHDK_MAIN, 0, OPT_ARCHITECTURE, 12989, (int32_t)"M-Film diagnostic",
    MTYPE_TOOL, &_librun.base, ANY_VERSION, CAM_SCREEN_VERSION, ANY_VERSION, CAM_INFO_VERSION, 0
};
