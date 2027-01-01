/* When the darkroom waits by itself. GPL-2.0-or-later. */
#ifndef MF_HOLD_H
#define MF_HOLD_H

enum { MF_HOLD_NONE, MF_HOLD_BATTERY, MF_HOLD_HEAT, MF_HOLD_CARD };

/* Project policy, not camera specifications. The battery limit is where the
 * original turns its battery red. The heat limit is a cautious guess: nothing
 * here knows what this camera tolerates, and its own protection still applies. */
#define MF_BATTERY_HOLD 10      /* percent: wait at or below */
#define MF_BATTERY_GO   20
#define MF_HEAT_HOLD    60      /* Celsius, the hottest sensor: wait at or above */
#define MF_HEAT_GO      50
#define MF_CARD_HOLD    32768   /* KB free before a photograph is started */

struct mf_vitals {
    int battery;                /* percent; negative: unknown */
    int heat;                   /* Celsius, the hottest plausible sensor */
    int heat_known;
    unsigned card_kb;
    int card_known;
};

/* Folds one sensor in; a reading no camera could have is not a reading. */
void mf_vitals_heat(struct mf_vitals *v, int celsius);

/* current: what the last call returned. between: no photograph is under way. */
int mf_hold(int current, const struct mf_vitals *v, int between);
#endif
