int get_tick_count(void);
void msleep(long ms);
#define get_localtime module_localtime
struct tm *module_localtime(void);
