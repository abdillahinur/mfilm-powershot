/* GPL-2.0-or-later. */
#include "hold.h"

void mf_vitals_heat(struct mf_vitals *v, int celsius)
{
    if (celsius < -30 || celsius > 120 || (v->heat_known && celsius <= v->heat)) return;
    v->heat = celsius;
    v->heat_known = 1;
}

/* Waiting ends only once the reading has recovered past a second limit: a
 * battery rises as soon as the work stops, and would stop and start it. */
int mf_hold(int current, const struct mf_vitals *v, int between)
{
    if (v->battery >= 0 && (v->battery <= MF_BATTERY_HOLD || (current == MF_HOLD_BATTERY && v->battery < MF_BATTERY_GO)))
        return MF_HOLD_BATTERY;
    if (v->heat_known && (v->heat >= MF_HEAT_HOLD || (current == MF_HOLD_HEAT && v->heat > MF_HEAT_GO)))
        return MF_HOLD_HEAT;
    /* One under way has its space or fails on its own, keeping the negative. */
    if (between && v->card_known && v->card_kb < MF_CARD_HOLD) return MF_HOLD_CARD;
    return MF_HOLD_NONE;
}
