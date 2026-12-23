// Runs a ROM in unmodified mGBA and prints every write to the sound registers: record rom.gba frames
// It stands between the console and its memory, so it sees what the game's code and its DMA really write.
// A line is: address, bytes, value, clock, samples still queued in FIFO A before it, tone generators sounding.
#include <mgba/core/config.h>
#include <mgba/core/core.h>
#include <mgba/core/log.h>
#include <mgba/gba/core.h>
#include <mgba/internal/arm/arm.h>
#include <mgba/internal/gba/gba.h>

#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>

#define SOUND_START 0x04000060u
#define SOUND_END 0x040000A8u

static struct GBA* s_gba;
static struct ARMMemory s_real;

static int queued(const struct GBAAudioFIFO* fifo) {
	int words = (fifo->fifoWrite - fifo->fifoRead + GBA_AUDIO_FIFO_SIZE) % GBA_AUDIO_FIFO_SIZE;
	return words * 4 + fifo->internalRemaining;
}

static void note(uint32_t address, int bytes, uint32_t value) {
	if (address < SOUND_START || address >= SOUND_END) return;
	const struct GBAudio* tones = &s_gba->audio.psg;
	int sounding = tones->playingCh1 + tones->playingCh2 + tones->playingCh3 + tones->playingCh4;
	printf("%08" PRIx32 " %d %08" PRIx32 " %" PRIu32 " %d %d\n", address, bytes, value,
	       (uint32_t) mTimingCurrentTime(&s_gba->timing), queued(&s_gba->audio.chA), sounding);
}

static void store32(struct ARMCore* cpu, uint32_t address, int32_t value, int* cycles) {
	note(address, 4, (uint32_t) value);
	s_real.store32(cpu, address, value, cycles);
}

static void store16(struct ARMCore* cpu, uint32_t address, int16_t value, int* cycles) {
	note(address, 2, (uint16_t) value);
	s_real.store16(cpu, address, value, cycles);
}

static void store8(struct ARMCore* cpu, uint32_t address, int8_t value, int* cycles) {
	note(address, 1, (uint8_t) value);
	s_real.store8(cpu, address, value, cycles);
}

static void quiet(struct mLogger* logger, int category, enum mLogLevel level, const char* format, va_list args) {
	(void) logger, (void) category, (void) level, (void) format, (void) args;
}

int main(int argc, char** argv) {
	static struct mLogger logger = { .log = quiet };
	static color_t pixels[240 * 160];
	if (argc != 3) return 2;
	mLogSetDefaultLogger(&logger);
	struct mCore* core = GBACoreCreate();
	if (!core || !core->init(core)) return 1;
	mCoreInitConfig(core, NULL);
	core->opts.useBios = false;
	core->opts.skipBios = true;
	core->setVideoBuffer(core, pixels, 240);
	if (!mCoreLoadFile(core, argv[1])) return 1;
	core->reset(core);

	s_gba = core->board;
	struct ARMCore* cpu = core->cpu;
	s_real = cpu->memory;
	cpu->memory.store32 = store32;
	cpu->memory.store16 = store16;
	cpu->memory.store8 = store8;
	for (int frames = atoi(argv[2]); frames > 0; frames--) core->runFrame(core);
	return 0;
}
