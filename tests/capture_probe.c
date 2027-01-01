/* Drives the same collector, store and reconciler the ARM builds compile.
 * Commands on stdin; the card is the directory "A" below the working directory. */
#include "mf_collector.h"
#include "mf_prompt.h"
#include "mf_reconcile.h"
#include "mf_store.h"
#include "mf_libc.h"
#include <time.h>
#include <unistd.h>

static char fault_operation[16];
static int fault_after, fault_exit;

int mf_store_fault(const char *operation, const char *path)
{
    (void)path;
    if (!fault_operation[0] || strcmp(operation, fault_operation) || fault_after-- > 0) return 0;
    if (fault_exit) _exit(9);       /* power lost: nothing after this line runs */
    fault_operation[0] = 0;
    return 1;
}

static void format(char out[MF_LOADED_BYTES], uint32_t when)
{
    time_t t = (time_t)when;
    memset(out, 0, MF_LOADED_BYTES);
    strftime(out, MF_LOADED_BYTES, "%Y-%m-%d %H:%M:%S", gmtime(&t));
}

static void print(const struct mf_reconciled *r, int ok)
{
    printf("ok=%d shot=%d receipts=%d damaged=%d duplicates=%d extra=%d lost=%d added=%d conflicts=%d",
           ok, r->shot, r->receipts, r->damaged, r->duplicates, r->extra, r->lost, r->added, r->conflicts);
    const char *names[] = {"unchecked", "none", "missing", "bad", "shared", "present"};
    for (int i = 0; i <= MF_FILE_PRESENT; i++) printf(" dng_%s=%d jpeg_%s=%d", names[i], r->dng[i], names[i], r->jpeg[i]);
    printf(" recent=");
    for (int i = 0; i < r->nrecent; i++) printf("%d/%s/%s,", r->recent[i].no, r->recent[i].time, r->recent[i].fstop);
    puts("");
}

int main(void)
{
    static struct mf_reconcile_work work;
    static struct mf_prompt p;
    static struct mf_capture_view v;
    struct mf_roll_id roll = {0};
    char line[400], command[20];
    while (fgets(line, sizeof(line), stdin)) {
        line[strcspn(line, "\n")] = 0;
        if (sscanf(line, "%19s", command) != 1) continue;
        const char *rest = line + strlen(command) + (line[strlen(command)] == ' ');
        if (!strcmp(command, "boot")) mf_collector_boot("A/");
        else if (!strcmp(command, "roll")) {
            memset(&roll, 0, sizeof(roll));
            roll.loaded = 1;
            char day[11], hour[6];
            if (sscanf(rest, "%d %d %d %23s %10s %5s %d", &roll.number, &roll.film, &roll.exposures, roll.key, day, hour, &roll.options) < 6) return 2;
            snprintf(roll.loaded_at, sizeof(roll.loaded_at), "%s %s", day, hour);
        }
        else if (!strcmp(command, "arm")) printf("%d\n", mf_collector_arm(&roll));
        else if (!strcmp(command, "disarm")) printf("%d\n", mf_collector_arm(0));
        else if (!strcmp(command, "fault")) {
            if (sscanf(rest, "%15s %d %d", fault_operation, &fault_after, &fault_exit) != 3) return 2;
        }
        else if (!strcmp(command, "note")) {
            /* The strings live in a buffer that is overwritten at once. */
            char dng[200], jpeg[200];
            struct mf_exposure e = {0};
            if (sscanf(rest, "%d %u %u %d %199s %199s", &e.raw, &e.tick, &e.time, &e.file_number, dng, jpeg) != 6) return 2;
            e.raw_bytes = 1000;
            e.fnumber100 = 351;
            e.av96 = 348;
            e.dng = dng;
            e.jpeg = jpeg;
            mf_collector_note(&e);
            memset(dng, 'x', sizeof(dng));
            memset(jpeg, 'x', sizeof(jpeg));
        }
        else if (!strcmp(command, "service")) printf("%d\n", mf_collector_service((uint32_t)strtoul(rest, 0, 10), format));
        else if (!strcmp(command, "status")) {
            struct mf_capture_status s;
            mf_collector_status(&s);
            printf("armed=%d roll=%d pending=%d written=%d duplicates=%d collisions=%d ignored=%d lost=%d failures=%d\n",
                   s.armed, s.roll, s.pending, s.written, s.duplicates, s.collisions, s.ignored, s.lost, s.failures);
        }
        else if (!strcmp(command, "wind")) mf_collector_wind();
        else if (!strcmp(command, "idle")) { roll.loaded = 0; printf("%d\n", mf_collector_arm(&roll)); }
        else if (!strcmp(command, "start") || !strcmp(command, "play")) {
            int a, b; unsigned now;
            if (sscanf(rest, "%d %d %d %d %d %d %u", &v.loaded, &v.known, &v.finished, &v.options, &a, &b, &now) != 7) return 2;
            int what = command[0] == 's' ? mf_prompt_start(&p, &v, a, b, now) : mf_prompt_play(&p, &v, a, b, now);
            printf("%d\n", what);
        }
        else if (!strcmp(command, "step") || !strcmp(command, "set")) {
            int a, b, c; unsigned now;
            v.loaded = v.known = 1; v.options = 0;
            if (sscanf(rest, "%d %d %d %d %d %u", &v.finished, &v.need_wind, &a, &b, &c, &now) != 6) return 2;
            printf("%d\n", command[1] == 't' ? mf_prompt_step(&p, &v, a, b, c, now) : mf_prompt_set(&p, &v, a, b, now));
        }
        else if (!strcmp(command, "view")) {
            struct mf_capture_view v;
            struct mf_capture_event e;
            mf_collector_view(&v);
            mf_collector_event(&e);
            printf("loaded=%d known=%d taken=%d of=%d finished=%d wind=%d options=%d frame=%d beeps=%d no_raw=%d past_end=%d\n",
                   v.loaded, v.known, v.taken, v.exposures, v.finished, v.need_wind, v.options, e.frame, e.beeps, e.no_raw, e.past_end);
        }
        else if (!strcmp(command, "reconcile")) {
            struct mf_reconciled result;
            int checked = atoi(rest);
            const char *note = strchr(rest, ' ');
            int ok = mf_reconcile("A/", &roll, "101___12", checked, note ? note + 1 : 0, &result, &work);
            print(&result, ok);
        }
        else return 2;
        fflush(stdout);
    }
    return 0;
}
