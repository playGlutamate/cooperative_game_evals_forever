// Carrot Count Sheep for the Game Boy Advance, without a library. The rules follow carrot_count_sheep/engine.py.
#include <stddef.h>
#include <stdint.h>

#define DISPCNT (*(volatile uint16_t *)0x04000000)
#define VCOUNT (*(volatile uint16_t *)0x04000006)
#define KEYS (*(volatile uint16_t *)0x04000130)
#define SCREEN ((volatile uint16_t *)0x06000000)

enum { SIDE = 8, CELLS = SIDE * SIDE, TILE = 20, WIDTH = 240, HEIGHT = 160, BOARD = 160, MAX_UNDO = 2048 };
enum { OUTSIDE, GRASS, WALL, WATER, PEN };                                        // ground
enum { T_GRASS, T_WALL, T_WATER, T_PEN, T_CARROT, T_WON = 25, T_LOST, T_BLACK };  // tiles.bin; sheep n is 4 + n
enum { PLAYING, WON, LOST };
enum { A = 1, B = 2, SELECT = 4, START = 8, RIGHT = 16, LEFT = 32, UP = 64, DOWN = 128 };
enum { NEXT_X = 190, NEXT_Y = 60 };

typedef struct {
    uint8_t sheep[CELLS];
    uint8_t carrot, needed, status, unused;
} State;

extern const uint16_t tiles[][TILE * TILE], panel[];
extern const volatile char level[];  // another level may be written into the finished ROM

static uint8_t ground[CELLS], shown[CELLS + 1];
static State first, now, history[MAX_UNDO];
static int oldest, saved;  // a ring, so that a very long game only forgets its beginning

// The compiler calls this to copy a State.
void *memcpy(void *to, const void *from, size_t size) {
    for (size_t i = 0; i < size; i++) ((uint8_t *)to)[i] = ((const uint8_t *)from)[i];
    return to;
}

static void load_level(void) {
    int x = 0, y = 0;
    first.needed = 3;
    for (const volatile char *c = level; *c; c++) {
        if (*c == ';') {
            for (; *c && *c != '\n'; c++)
                if (*c >= '1' && *c <= '9') first.needed = (uint8_t)(*c - '0');
            if (!*c) break;
        } else if (*c == '\n') {
            if (x) y++;
            x = 0;
        } else {
            const char kind = *c++;
            const int cell = y * SIDE + x++;
            ground[cell] = kind == '#' ? WALL : kind == '~' ? WATER : kind == 'P' ? PEN : GRASS;
            if (kind == '@') first.carrot = (uint8_t)cell;
            if (kind == 's') first.sheep[cell] = (uint8_t)(*c - '0');
        }
    }
}

// The next cell that way, or -1 if it is solid.
static int beside(int cell, int dx, int dy) {
    const int x = cell % SIDE + dx, y = cell / SIDE + dy;
    if (x < 0 || x >= SIDE || y < 0 || y >= SIDE) return -1;
    cell = y * SIDE + x;
    return ground[cell] == GRASS || ground[cell] == PEN ? cell : -1;
}

static void remember(void) {
    history[(oldest + saved) % MAX_UNDO] = now;
    if (saved < MAX_UNDO) saved++;
    else oldest = (oldest + 1) % MAX_UNDO;
}

static void move(int dx, int dy) {
    const int target = beside(now.carrot, dx, dy);
    if (now.status != PLAYING || target < 0) return;
    if (now.sheep[target]) {
        int line[SIDE], length = 0, front = target;
        for (; front >= 0 && now.sheep[front]; front = beside(front, dx, dy)) line[length++] = front;
        if (front < 0 && length < 2) return;
        remember();
        int left = length - 1;
        const uint8_t last = now.sheep[line[left]];
        if (front < 0) {
            now.sheep[line[left]] = (uint8_t)(last + now.sheep[line[left - 1]]);
            left--;
        } else if (ground[front] == PEN && last == now.needed) {
            now.needed--;
        } else {
            now.sheep[front] = last;
            if (ground[front] == PEN) now.status = LOST;
        }
        for (; left > 0; left--) now.sheep[line[left]] = now.sheep[line[left - 1]];
        now.sheep[target] = 0;
    } else {
        if (ground[target] == PEN && now.needed) return;
        remember();
        if (ground[target] == PEN) now.status = WON;
    }
    now.carrot = (uint8_t)target;
}

static void undo(void) {
    if (saved) now = history[(oldest + --saved) % MAX_UNDO];
}

static void restart(void) {
    now = first;
    saved = 0;
}

static void draw_tile(int left, int top, int tile) {
    for (int y = 0; y < TILE; y++)
        for (int x = 0; x < TILE; x++)
            SCREEN[(top + y) * WIDTH + left + x] = tile == T_BLACK ? 0 : tiles[tile][y * TILE + x];
}

static void show(int place, int left, int top, int tile) {
    if (shown[place] == tile + 1) return;  // 0 is nothing yet
    shown[place] = (uint8_t)(tile + 1);
    draw_tile(left, top, tile);
}

static void draw(void) {
    static const uint8_t grounds[] = {T_BLACK, T_GRASS, T_WALL, T_WATER, T_PEN};
    for (int cell = 0; cell < CELLS; cell++) {
        const int tile = cell == now.carrot ? T_CARROT : now.sheep[cell] ? 4 + now.sheep[cell] : grounds[ground[cell]];
        show(cell, cell % SIDE * TILE, cell / SIDE * TILE, tile);
    }
    const int next = now.status == WON ? T_WON : now.status == LOST ? T_LOST : now.needed ? 4 + now.needed : T_PEN;
    show(CELLS, NEXT_X, NEXT_Y, next);
}

int main(void) {
    DISPCNT = 0x0403;  // mode 3: one 240 by 160 picture, 15 bits a pixel
    for (int y = 0; y < HEIGHT; y++)
        for (int x = BOARD; x < WIDTH; x++) SCREEN[y * WIDTH + x] = panel[y * (WIDTH - BOARD) + x - BOARD];
    load_level();
    restart();
    for (int before = 0;;) {
        draw();
        while (VCOUNT >= HEIGHT) {}
        while (VCOUNT < HEIGHT) {}
        const int held = ~KEYS & 0x3FF, pressed = held & ~before;
        before = held;
        if (pressed & UP) move(0, -1);
        else if (pressed & DOWN) move(0, 1);
        else if (pressed & LEFT) move(-1, 0);
        else if (pressed & RIGHT) move(1, 0);
        else if (pressed & B) undo();
        else if (pressed & START) restart();
    }
}
