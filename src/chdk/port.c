/* M-Film CHDK HAL, 2026-12-09. GPL-2.0-or-later.
 * Services use pinned CHDK declarations. Full elf2flt export validation is
 * pending the compiler-helper interworking fix documented in STATUS.md.
 * Experimental: compiled locally, never loaded on a camera.
 */
#include "compat.h"
#include "camera_info.h"
#include "keyboard.h"
#include "clock.h"
#include "viewport.h"
#include "gui.h"
#include "gui_draw.h"
#include "gui_batt.h"
#include "meminfo.h"
#include "runtime.h"
#include "display.h"
#include "hold.h"
#include "temperature.h"
#include "sd_card.h"
#include "fos_dev.h"
#ifdef MF_CAPTURE
#include "capture.h"
#endif

extern volatile int mf_abort_requested;
static struct mf_state state;
static struct mf_display display;
static uint32_t saved_palette[256],*palette_owner;
static uint8_t *font_blob,*film_blob;
static int palette_saved,io_error,bitmap_dirty;
static const int defaults[FS_COUNT]={
    [FS_HUD]=1,[FS_LEDS]=1,[FS_FOCUS]=1,[FS_WIND]=1,[FS_LENS_WIDE]=6,[FS_FSTOP]=10,
    [FS_STARTUP]=2,[FS_PLAYLOCK]=1,[FS_BOOTANIM]=1,[FS_SIZE]=FOS_SIZE_M,[FS_FADE]=1,
    [FS_SCR_FLIP]=-1,[FS_EXPSIM]=-1,[FS_CANON_OFF]=-1
};

static int path_ok(const char *p)
{ return p&&!strncmp(p,"A/",2)&&!strstr(p,"..")&&!strchr(p,':')&&!strchr(p,'\\'); }
static int raw_name(const char *p)
{
    const char *e=strrchr(p,'.'); char ext[5]; int i=0;
    if(!e) return 0;
    for(;e[i]&&i<4;i++) ext[i]=(char)toupper(e[i]);
    ext[i]=0;
    return !strcmp(ext,".DNG")||!strcmp(ext,".CR2")||!strcmp(ext,".CRW")||!strcmp(ext,".RAW");
}
void *fos_port_open(const char *p,int write)
{ return !path_ok(p)||(write&&raw_name(p))?0:fopen(p,write?"wb":"rb"); }
int fos_port_read(void *f,void *p,int n) { return n<0?-1:(int)fread(p,1,n,f); }
int fos_port_write(void *f,const void *p,int n)
{
    int got=n<0?-1:(int)fwrite(p,1,n,f);
    if(got!=n) io_error=1;
    return got;
}
int fos_port_seek(void *f,int n) { return n<0?-1:(int)fseek(f,n,SEEK_SET); }
void fos_port_close(void *f) { if(f && fclose(f)) io_error=1; }
const char *fos_port_card(void) { return "A/"; }
int fos_port_list(const char *p,int (*fn)(void *,const char *,int),void *ctx)
{
    if(!path_ok(p)) return -1;
    DIR *dir=opendir_chdk(p,OPENDIR_FL_CHDK_LFN); if(!dir) return -1;
    struct dirent *e; int n=0;
    while((e=readdir(dir))) {
        if(e->d_name[0]=='.') continue;
        char path[192]; struct stat st;
        int len=snprintf(path,sizeof(path),"%s/%s",p,e->d_name);
        if(len<0||len>=(int)sizeof(path)||stat(path,&st)) continue;
        n++; if(!fn(ctx,e->d_name,(st.st_attrib&DOS_ATTR_DIRECTORY)!=0)) break;
    }
    closedir(dir); return n;
}
int fos_port_mkdir(const char *p)
{
    struct stat st; if(!path_ok(p)) return -1;
    if(!stat(p,&st)) return st.st_attrib&DOS_ATTR_DIRECTORY?0:-1;
    return mkdir(p)==0?0:-1;
}
int fos_port_remove(const char *p)
{
    struct stat st;
    if(!path_ok(p)||raw_name(p)) { fos_port_log("RAW removal refused: originals are preserved"); return -1; }
    return stat(p,&st)?0:remove(p)==0?0:-1;
}
void *fos_port_alloc(int n)
{
    cam_meminfo mem; GetMemInfo(&mem);
    mf_memory.block_limit=mem.free_block_max_size>0?(size_t)mem.free_block_max_size:0;
    return mf_alloc(n);
}
void fos_port_free(void *p) { mf_free(p); }
int fos_port_ms(void) { return (int)get_tick_count(); }
void fos_port_sleep(int ms)
{
    if(bitmap_dirty) { vid_bitmap_refresh(); bitmap_dirty=0; }
    msleep(ms>0?ms:1);
}
int fos_port_abort(void)
{
    if(palette_saved&&vid_get_bitmap_active_palette()!=palette_owner) mf_abort_requested=1;
    return mf_abort_requested||kbd_is_key_pressed(KEY_SHOOT_HALF);
}

static const struct { int physical,logical; } keymap[]={
    {KEY_LEFT,FK_LEFT},{KEY_RIGHT,FK_RIGHT},{KEY_UP,FK_UP},{KEY_DOWN,FK_DOWN},{KEY_SET,FK_SET},
    {KEY_MENU,FK_MENU},{KEY_VIDEO,FK_INFO},{KEY_WIFI,FK_HOME},
    {KEY_ZOOM_OUT,FK_WHEEL_L},{KEY_ZOOM_IN,FK_WHEEL_R}
};
int fos_port_key(void)
{
    static unsigned previous;
    for(unsigned i=0;i<sizeof(keymap)/sizeof(keymap[0]);i++) {
        unsigned bit=1u<<i; int down=kbd_is_key_pressed(keymap[i].physical)!=0;
        if(down!=((previous&bit)!=0)) {
            previous^=bit; return keymap[i].logical|(down?0:FK_RELEASE);
        }
    }
    return FK_NONE;
}

void fos_port_present(const uint8_t *rows,int pitch,int y0,int y1)
{
    if(!palette_saved||fos_port_abort()) return;
    for(int y=0;y<display.height;y++) {
        int sy=mf_display_source_y(&display,y); if(sy<y0||sy>=y1) continue;
        const uint8_t *row=rows+(sy-y0)*pitch;
        for(int x=display.x;x<display.x+display.w;x++) draw_pixel(x,y,row[mf_display_source_x(&display,x)]);
    }
    bitmap_dirty=1;
}
static int own_palette(void)
{
    uint32_t *p=vid_get_bitmap_active_palette();
    if(!p) { mf_abort_requested=1; return 0; }
    if(!palette_saved) { memcpy(saved_palette,p,sizeof(saved_palette)); palette_owner=p; palette_saved=1; }
    if(p!=palette_owner) { mf_abort_requested=1; return 0; }
    return 1;
}
void fos_port_palette(void)
{
    if(!own_palette()) return;
    for(int i=1;i<256;i++) palette_owner[i]=mf_display_vuya(fos_screen_yuv(i,255,state.settings[FS_SCR_STD],
        state.settings[FS_SCR_SAT],state.settings[FS_SCR_WARM],state.settings[FS_SCR_BRIGHT]),1);
    vid_bitmap_refresh();
}
void fos_port_photo(const uint8_t (*pal)[3],int n,int k)
{
    if(!own_palette()) return;
    for(int i=1;i<255;i++) {
        const uint8_t *c=i<=n?pal[i-1]:i>=FOS_FIXED_BASE&&i<FOS_FIXED_BASE+FOS_FIXED_N?fos_fixed_rgb[i-FOS_FIXED_BASE]:(const uint8_t*)"\0\0\0";
        uint32_t rgb=(uint32_t)(c[0]*k>>8)<<16|(uint32_t)(c[1]*k>>8)<<8|(uint32_t)(c[2]*k>>8);
        palette_owner[i]=mf_display_vuya(fos_screen_yuv_rgb(rgb,255,state.settings[FS_SCR_STD],
            state.settings[FS_SCR_SAT],state.settings[FS_SCR_WARM],state.settings[FS_SCR_BRIGHT]),1);
    }
    vid_bitmap_refresh();
}

static int save_state(void)
{
    char path[64]; uint8_t bytes[MF_STATE_BYTES],check[MF_STATE_BYTES+1]; struct mf_state candidate=state,verified;
    candidate.generation++; mf_state_encode(&candidate,bytes);
    snprintf(path,sizeof(path),"A/ML/DATA/STATE%d.DAT",(int)(candidate.generation&1));
    FILE *f=fopen(path,"wb"); if(!f) return 0;
    int ok=fwrite(bytes,1,sizeof(bytes),f)==sizeof(bytes); if(fflush(f)) ok=0; if(fclose(f)) ok=0;
    if(!ok) return 0;
    f=fopen(path,"rb"); if(!f) return 0;
    int n=(int)fread(check,1,sizeof(check),f); fclose(f);
    if(!mf_state_decode(&verified,check,(size_t)n,fos_nfilms)||verified.generation!=candidate.generation) return 0;
    state.generation=candidate.generation; return 1;
}
void fos_port_roll(struct fos_roll *r) { *r=state.roll; }
int fos_port_get(int setting) { return setting>=0&&setting<FS_COUNT?state.settings[setting]:0; }
void fos_port_set(int setting,int v)
{
    if(setting<0||setting>=FS_COUNT) return;
    state.settings[setting]=v;
    if(!save_state()) fos_port_log("settings save failed; previous valid slot retained");
#ifdef MF_CAPTURE
    if(setting==FS_HUD||setting==FS_WIND||setting==FS_STARTUP||setting==FS_BOOTANIM||setting==FS_PLAYLOCK) mf_capture_settings(&state);
#endif
    if(setting>=FS_SCR_STD&&setting<=FS_SCR_BRIGHT) fos_port_palette();
}
void fos_port_action(int action,int a,int b)
{
#ifdef MF_CAPTURE
    if(action==FA_LOAD) {
        if(a<0||a>=fos_nfilms||b<0||b>=FOS_NEXP||!mf_capture_load(&state,a,fos_exposure_choices[b],save_state))
            fos_port_log("roll load refused");
        return;
    }
    if(action==FA_REAPPLY) { mf_capture_reapply(&state); return; }
    if(action==FA_REWIND) { if(!mf_capture_rewind(&state,save_state)) fos_port_log("rewind refused"); return; }
#endif
    if(action==FA_LOAD) {
        if(a<0||a>=fos_nfilms||b<0||b>=FOS_NEXP||state.roll.number>=999) { fos_port_log("invalid roll load"); return; }
        state.roll.loaded=1; state.roll.number++; state.roll.film=a; state.roll.exposures=fos_exposure_choices[b];
        state.roll.shot=state.roll.nrecent=state.roll.need_wind=0;
        strftime(state.roll.loaded_at,sizeof(state.roll.loaded_at),"%Y-%m-%d %H:%M",get_localtime());
        fos_port_log("roll state loaded; capture logs and ISO/WB overrides are not integrated yet");
    }
    else if(action==FA_REWIND) state.roll.loaded=0;
    else if(action==FA_CANON_MENU) mf_abort_requested=1;
    else if(action==FA_REAPPLY) fos_port_log("film capture-setting overrides pending");
    /* FA_BUSY: CHDK itself keeps the power on in <ALT> (alt_prevent_shutdown, the default).
     * FA_DIM: its backlight calls are empty stubs for this firmware. */
    else if(action==FA_DIM&&a) fos_port_log("the backlight cannot be dimmed on this firmware");
    if((action==FA_LOAD||action==FA_REWIND)&&!save_state()) fos_port_log("roll save failed");
}
void fos_port_clock(char *p,int n) { if(n>0) strftime(p,(unsigned)n,"%H:%M",get_localtime()); }
int fos_port_battery(int *exact) { if(exact) *exact=0; return (int)get_batt_perc(); }
int fos_port_hold(int between)
{
    static int current,was_between; static unsigned looked; unsigned now=(unsigned)get_tick_count();
    /* Once a second, and before each photograph. */
    if(now-looked<1000&&between<=was_between) return current;
    looked=now; was_between=between;
    struct mf_vitals v={.battery=(int)get_batt_perc(),.card_kb=GetFreeCardSpaceKb(),.card_known=1};
    mf_vitals_heat(&v,get_battery_temp()); mf_vitals_heat(&v,get_ccd_temp()); mf_vitals_heat(&v,get_optical_temp());
    return current=mf_hold(current,&v,between);
}
int fos_port_lens_manual(void) { return 0; }
const char *fos_port_lens_name(void) { return "Canon 4.5-54mm"; }
const char *fos_port_model(void) { return "Canon PowerShot ELPH 360 HS"; }
const char *fos_port_version(void) { return "0.2.5-powershot-dev"; }
int fos_port_dev_cap(void) { return 0; }
void fos_port_stat(const struct fos_stat *s) { (void)s; }
void fos_port_log(const char *p)
{
    FILE *f=fopen("A/ML/FILMROLL.LOG","ab");
    if(f) { fwrite(p,1,strlen(p),f); fwrite("\n",1,1,f); fclose(f); }
}
static uint8_t *load_blob(const char *path,int max,int *size)
{
    struct stat st; if(stat(path,&st)||st.st_size<1||st.st_size>(unsigned)max) return 0;
    uint8_t *b=mf_alloc((int)st.st_size); FILE *f=b?fopen(path,"rb"):0;
    if(!f) { mf_free(b); return 0; }
    int n=(int)fread(b,1,(long)st.st_size,f); fclose(f);
    if(n!=(int)st.st_size) { mf_free(b); return 0; } *size=n; return b;
}
int mf_chdk_init(void)
{
    int n=0;
    if(!mf_display_init(&display,camera_screen.width,camera_screen.height)) return 0;
    font_blob=load_blob("A/ML/DATA/" FOS_FONT_FILE,1024*1024,&n);
    if(!font_blob||!fos_fonts_load(font_blob,n)) return 0;
    film_blob=load_blob("A/ML/DATA/" FOS_FILM_FILE,1024*1024,&n);
    if(!film_blob||!fos_films_load(film_blob,n)) return 0;
    memcpy(state.settings,defaults,sizeof(defaults)); state.roll.exposures=36;
    uint8_t bytes[2][MF_STATE_BYTES+1]; size_t ns[2]={0,0}; int exists=0;
    for(int i=0;i<2;i++) {
        char path[64]; snprintf(path,sizeof(path),"A/ML/DATA/STATE%d.DAT",i); FILE *f=fopen(path,"rb");
        if(f) { exists=1; ns[i]=(size_t)fread(bytes[i],1,sizeof(bytes[i]),f); fclose(f); }
    }
    if(mf_state_choose(bytes[0],ns[0],bytes[1],ns[1],&state,fos_nfilms)<0&&exists) {
        fos_port_log("both state slots invalid: refusing to reset roll"); return 0;
    }
#ifdef MF_CAPTURE
    if(mf_capture_resume(&state)&&!save_state()) fos_port_log("exposure count not saved; receipts are kept");
#endif
    fos_ui_init(); return 1;
}
void mf_chdk_shutdown(void)
{
    if(palette_saved&&vid_get_bitmap_active_palette()==palette_owner) {
        memcpy(palette_owner,saved_palette,sizeof(saved_palette)); vid_bitmap_refresh();
    }
    palette_saved=0; fos_dev_release(); mf_free(font_blob); mf_free(film_blob); font_blob=film_blob=0;
    if(io_error) fos_port_log("one or more file write/close operations failed");
}
