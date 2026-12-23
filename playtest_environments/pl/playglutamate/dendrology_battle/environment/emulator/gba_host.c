// Drives mGBA through its core interface. See gba_host.h.
#include "gba_host.h"

#include <mgba/core/blip_buf.h>
#include <mgba/core/config.h>
#include <mgba/core/core.h>
#include <mgba/core/log.h>
#include <mgba/gba/core.h>
#include <mgba/internal/gba/gba.h>
#include <mgba-util/vfs.h>

#include <stdlib.h>
#include <string.h>

#define PIXELS (GBA_WIDTH * GBA_HEIGHT)
#define FULL_VOLUME 0x100
// More than the 549 samples of a frame, and under half of mGBA's own buffer, its limit.
#define SOUND_PER_FRAME 2048

struct GbaHost {
	struct mCore* core;
	void* rom;
	size_t rom_size;
	color_t pixels[PIXELS];
	int16_t* sound; // left, right, left, right...
	size_t sound_length, sound_capacity;
};

// mGBA prints its log to stdout by default, where a host may be speaking a protocol.
static void quiet(struct mLogger* logger, int category, enum mLogLevel level, const char* format, va_list args) {
	(void) logger, (void) category, (void) level, (void) format, (void) args;
}

static struct mLogger s_quiet = { .log = quiet };

uint32_t gba_abi(void) {
	return GBA_HOST_ABI;
}

const char* gba_core_commit(void) {
	return MGBA_COMMIT;
}

static void drain_sound(GbaHost* host, int keep) {
	blip_t* left = host->core->getAudioChannel(host->core, 0);
	blip_t* right = host->core->getAudioChannel(host->core, 1);
	int ready = blip_samples_avail(left);
	if (!keep) {
		blip_clear(left);
		blip_clear(right);
		return;
	}
	size_t needed = host->sound_length + (size_t) ready;
	if (needed > host->sound_capacity) {
		int16_t* more = realloc(host->sound, needed * 2 * 2 * sizeof(int16_t));
		if (!more) abort();
		host->sound = more;
		host->sound_capacity = needed * 2;
	}
	int16_t* out = host->sound + host->sound_length * 2;
	blip_read_samples(left, out, ready, 1);
	blip_read_samples(right, out + 1, ready, 1);
	host->sound_length = needed;
}

static void switch_off(GbaHost* host) {
	if (!host->core) return;
	mCoreConfigDeinit(&host->core->config);
	host->core->deinit(host->core);
	host->core = NULL;
}

static int switch_on(GbaHost* host) {
	struct mCore* core = GBACoreCreate();
	if (!core) return 0;
	if (!core->init(core)) {
		free(core);
		return 0;
	}
	host->core = core;
	mCoreInitConfig(core, NULL);
	// Never look for a BIOS file or settings on this computer: the built-in one is the same everywhere.
	core->opts.useBios = false;
	core->opts.skipBios = true;
	core->opts.volume = FULL_VOLUME;
	core->setVideoBuffer(core, host->pixels, GBA_WIDTH);
	core->setAudioBufferSize(core, SOUND_PER_FRAME);

	struct VFile* file = VFileFromConstMemory(host->rom, host->rom_size);
	if (!file) return 0;
	if (!core->isROM(file) || !core->loadROM(core, file)) {
		file->close(file);
		return 0;
	}
	core->reloadConfigOption(core, NULL, NULL);
	core->reset(core);
	for (int channel = 0; channel < 2; channel++) {
		// In this order: clearing also sets the phase, which depends on the rate.
		blip_set_rates(core->getAudioChannel(core, channel), core->frequency(core), GBA_SOUND_RATE);
		blip_clear(core->getAudioChannel(core, channel));
	}
	return 1;
}

void gba_close(GbaHost* host) {
	if (!host) return;
	switch_off(host);
	free(host->sound);
	free(host->rom);
	free(host);
}

GbaHost* gba_open(const void* rom, size_t size) {
	mLogSetDefaultLogger(&s_quiet);
	GbaHost* host = calloc(1, sizeof(*host));
	if (!host) return NULL;
	host->rom = malloc(size);
	host->rom_size = size;
	if (!host->rom) {
		gba_close(host);
		return NULL;
	}
	memcpy(host->rom, rom, size);
	if (!switch_on(host)) {
		gba_close(host);
		return NULL;
	}
	return host;
}

// A new console every time: mGBA's own reset leaves traces in the sound.
void gba_reset(GbaHost* host) {
	switch_off(host);
	if (!switch_on(host)) abort(); // It worked before with the same ROM, so memory has run out.
	memset(host->pixels, 0, sizeof(host->pixels));
	host->sound_length = 0;
}

void gba_set_keys(GbaHost* host, uint32_t keys) {
	host->core->setKeys(host->core, keys);
}

void gba_run(GbaHost* host, uint32_t frames, int draw) {
	struct GBA* gba = host->core->board;
	host->sound_length = 0;
	for (uint32_t i = 0; i < frames; i++) {
		gba->video.frameskipCounter = draw ? 0 : 1;
		host->core->runFrame(host->core);
		drain_sound(host, 1);
	}
}

void gba_picture(GbaHost* host, uint8_t* rgb) {
	for (size_t i = 0; i < PIXELS; i++) {
		color_t pixel = host->pixels[i];
		*rgb++ = (uint8_t) pixel;
		*rgb++ = (uint8_t) (pixel >> 8);
		*rgb++ = (uint8_t) (pixel >> 16);
	}
}

size_t gba_sound_ready(GbaHost* host) {
	return host->sound_length;
}

void gba_sound(GbaHost* host, int16_t* left_right) {
	if (host->sound_length) memcpy(left_right, host->sound, host->sound_length * 2 * sizeof(int16_t));
}

void gba_read(GbaHost* host, uint32_t address, uint8_t* out, size_t size) {
	for (size_t i = 0; i < size; i++) out[i] = (uint8_t) host->core->busRead8(host->core, address + (uint32_t) i);
}

void gba_write(GbaHost* host, uint32_t address, const uint8_t* data, size_t size) {
	for (size_t i = 0; i < size; i++) host->core->busWrite8(host->core, address + (uint32_t) i, data[i]);
}

size_t gba_state_size(GbaHost* host) {
	return host->core->stateSize(host->core);
}

void gba_save_state(GbaHost* host, void* out) {
	host->core->saveState(host->core, out);
}

int gba_load_state(GbaHost* host, const void* state) {
	if (!host->core->loadState(host->core, state)) return 0;
	drain_sound(host, 0);
	host->sound_length = 0;
	return 1;
}
