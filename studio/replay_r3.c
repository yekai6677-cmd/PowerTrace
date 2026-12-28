/* Host-only fixture: reuse the actual R3 receiver and its simulated NOR. */
/* Renaming the unused C main loses its implicit return 0. */
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wreturn-type"
#define main receiver_tests
#include "../RevF-R3-Sync/tests/receiver.c"
#undef main
#pragma GCC diagnostic pop

int main(void) {
    memset(nor, 255, sizeof nor);
    App_Init();
    pair();
    FILE *out = fopen("wire.txt", "wb");
    assert(out);
    for (unsigned i = 0; i < 3; ++i) {
        command_byte(i ? '<' : 'r');
        assert(strstr(uart, "END,"));
        fputs(uart, out);
    }
    assert(fclose(out) == 0);
    return 0;
}
