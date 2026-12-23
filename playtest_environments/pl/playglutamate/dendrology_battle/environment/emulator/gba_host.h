// A headless Game Boy Advance for hosts in other languages: plain C types, one opaque handle, no global state.
// Raise GBA_HOST_ABI whenever a signature or a meaning changes; emulator.py refuses any other number.
#ifndef GBA_HOST_H
#define GBA_HOST_H
#include <stddef.h>
#include <stdint.h>

#define GBA_HOST_ABI 1
#define GBA_WIDTH 240
#define GBA_HEIGHT 160
#define GBA_SOUND_RATE 32768

#define GBA_API __attribute__((visibility("default")))

typedef struct GbaHost GbaHost;

GBA_API uint32_t gba_abi(void);
GBA_API const char* gba_core_commit(void); // the mGBA commit this was built from

GBA_API GbaHost* gba_open(const void* rom, size_t size); // copies the ROM and switches on; NULL if it is not one
GBA_API void gba_close(GbaHost* host);
GBA_API void gba_reset(GbaHost* host); // off and on again, exactly like a new one

GBA_API void gba_set_keys(GbaHost* host, uint32_t keys); // a bit per button, held until the next call
// Runs whole frames. Without `draw` the picture is stale afterwards; the machine itself does the same either way.
GBA_API void gba_run(GbaHost* host, uint32_t frames, int draw);

GBA_API void gba_picture(GbaHost* host, uint8_t* rgb);        // GBA_WIDTH * GBA_HEIGHT * 3 bytes
GBA_API size_t gba_sound_ready(GbaHost* host);                // stereo samples the last gba_run made
GBA_API void gba_sound(GbaHost* host, int16_t* left_right);   // copies all of them, 2 numbers each

GBA_API void gba_read(GbaHost* host, uint32_t address, uint8_t* out, size_t size);
GBA_API void gba_write(GbaHost* host, uint32_t address, const uint8_t* data, size_t size);

GBA_API size_t gba_state_size(GbaHost* host);
GBA_API void gba_save_state(GbaHost* host, void* out);
GBA_API int gba_load_state(GbaHost* host, const void* state); // 0 if refused

#endif
