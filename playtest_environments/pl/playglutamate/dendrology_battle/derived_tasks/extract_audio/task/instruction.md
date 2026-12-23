# Extract the first second of a game's sound

`/workspace/dendrology_battle.gba` is a Game Boy Advance ROM. Switched on, it starts playing music by itself.
Work out the first second of that sound from the ROM alone and write it to **`/workspace/first_second.wav`**.
It must be right to the last bit of every sample.

You have a shell with Python, numpy, Pillow, capstone and the `arm-none-eabi` binutils and GCC. There is no
emulator, no source code, no internet and no recording to compare with. You may write any tool you like.
A command may run for two minutes at most, so start longer ones in the background.

## Which samples

The console plays recorded sound through a hardware queue called a direct sound FIFO, which takes signed 8-bit
samples. This game keeps one of the two queues, **FIFO A**, fed all the time and does not use the other. The wanted
sound is the sequence of bytes that the game puts into FIFO A, in the order in which they are played:

- **It starts** with the first byte that goes into the queue after the console is switched on. If the game begins
  with silent samples, they count.
- **It is 32,768 samples long**: exactly one second at the game's own rate of 32,768 samples a second. The queue
  never runs dry in that time.
- **It is mono.** The same samples go to both speakers.
- **It is the bytes themselves**, before anything the hardware does to them: no volume setting, resampling,
  filter or added offset. The console's tone generators are not part of it (they are silent then anyway).

The console is an ordinary one: its memory is clear when it is switched on, and nobody presses a button.

## The file

A plain uncompressed WAV file (PCM, format 1): 1 channel, 8 bits, 32,768 Hz, 32,768 samples. WAV stores 8-bit
samples unsigned, so write each sample plus 128: silence is 128, -128 is 0 and 127 is 255. Python's `wave` module
writes such a file. It may be at most 64 KiB.

## Grading

You pass only if the format is as above and all 32,768 samples are equal to the real ones. There is no tolerance
and no partial credit. How close you came is reported but does not count.
