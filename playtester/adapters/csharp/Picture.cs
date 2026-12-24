// Part of the playtester adapter. https://github.com/playglutamate/cooperative_game_evals_forever, Apache-2.0
#nullable disable
using System;
using System.IO;
using System.IO.Compression;

namespace Playtester
{
    /// <summary>What was on the screen: three bytes for each pixel (red, green, blue), from the top left corner.</summary>
    public sealed class Picture
    {
        /// <summary>The longest side that the protocol allows.</summary>
        public const int LongestSide = 1280;

        public readonly int Width;
        public readonly int Height;
        public readonly byte[] Rgb;

        public Picture(int width, int height, byte[] rgb)
        {
            if (width < 1 || height < 1 || rgb.Length != width * height * 3)
                throw new ArgumentException("A picture needs three bytes for each pixel");
            Width = width;
            Height = height;
            Rgb = rgb;
        }

        /// <summary>From four bytes for each pixel, as graphics cards give them. Set bottomUp if the last row comes first.</summary>
        public static Picture FromRgba(int width, int height, byte[] rgba, bool bottomUp = false)
        {
            var rgb = new byte[width * height * 3];
            int to = 0;
            for (int y = 0; y < height; y++)
            {
                int from = (bottomUp ? height - 1 - y : y) * width * 4;
                for (int x = 0; x < width; x++, from += 4)
                {
                    rgb[to++] = rgba[from];
                    rgb[to++] = rgba[from + 1];
                    rgb[to++] = rgba[from + 2];
                }
            }
            return new Picture(width, height, rgb);
        }

        public bool SameAs(Picture other)
        {
            return Width == other.Width && Height == other.Height && Rgb.AsSpan().SequenceEqual(other.Rgb);
        }

        /// <summary>The same picture, made smaller if one side is longer than the protocol allows.</summary>
        public Picture Fit(int longest = LongestSide)
        {
            int side = Math.Max(Width, Height);
            if (side <= longest) return this;
            int width = Math.Max(1, (int)((long)Width * longest / side));
            int height = Math.Max(1, (int)((long)Height * longest / side));
            var small = new byte[width * height * 3];
            int to = 0;
            for (int y = 0; y < height; y++)
            {
                int top = (int)((long)y * Height / height), bottom = Math.Max(top + 1, (int)((long)(y + 1) * Height / height));
                for (int x = 0; x < width; x++)
                {
                    int left = (int)((long)x * Width / width), right = Math.Max(left + 1, (int)((long)(x + 1) * Width / width));
                    int red = 0, green = 0, blue = 0, count = (bottom - top) * (right - left);
                    for (int row = top; row < bottom; row++)
                    {
                        int from = (row * Width + left) * 3;
                        for (int column = left; column < right; column++)
                        {
                            red += Rgb[from++];
                            green += Rgb[from++];
                            blue += Rgb[from++];
                        }
                    }
                    small[to++] = (byte)(red / count);
                    small[to++] = (byte)(green / count);
                    small[to++] = (byte)(blue / count);
                }
            }
            return new Picture(width, height, small);
        }

        /// <summary>The picture as a PNG file. It needs no engine and no library, so it works the same everywhere.</summary>
        public byte[] ToPng()
        {
            var file = new MemoryStream();
            file.Write(new byte[] { 137, 80, 78, 71, 13, 10, 26, 10 }, 0, 8);
            var header = new byte[13];
            PutNumber(header, 0, (uint)Width);
            PutNumber(header, 4, (uint)Height);
            header[8] = 8; // bits for each colour
            header[9] = 2; // red, green, blue
            WriteChunk(file, "IHDR", header);
            WriteChunk(file, "IDAT", Zlib(FilterRows()));
            WriteChunk(file, "IEND", new byte[0]);
            return file.ToArray();
        }

        // Each row is written as the difference to the row above, or to the pixel on the left, whichever is smaller.
        byte[] FilterRows()
        {
            int stride = Width * 3;
            var rows = new byte[(stride + 1) * Height];
            for (int y = 0; y < Height; y++)
            {
                int from = y * stride, to = y * (stride + 1);
                long up = 0, left = 0;
                for (int i = 0; i < stride; i++)
                {
                    up += Math.Abs((int)(sbyte)(Rgb[from + i] - (y > 0 ? Rgb[from + i - stride] : 0)));
                    left += Math.Abs((int)(sbyte)(Rgb[from + i] - (i >= 3 ? Rgb[from + i - 3] : 0)));
                }
                bool useUp = up <= left;
                rows[to++] = (byte)(useUp ? 2 : 1);
                for (int i = 0; i < stride; i++)
                {
                    int before = useUp ? (y > 0 ? Rgb[from + i - stride] : 0) : (i >= 3 ? Rgb[from + i - 3] : 0);
                    rows[to++] = (byte)(Rgb[from + i] - before);
                }
            }
            return rows;
        }

        static byte[] Zlib(byte[] data)
        {
            var result = new MemoryStream();
            result.WriteByte(0x78);
            result.WriteByte(0x01);
            try
            {
                var packed = new MemoryStream();
                using (var deflate = new DeflateStream(packed, CompressionLevel.Fastest, true)) deflate.Write(data, 0, data.Length);
                packed.WriteTo(result);
            }
            catch (Exception)
            {
                // Some engine builds leave out the system's compression library. A larger picture is better than none.
                Store(result, data);
            }
            uint a = 1, b = 0;
            foreach (byte value in data)
            {
                a = (a + value) % 65521;
                b = (b + a) % 65521;
            }
            var sum = new byte[4];
            PutNumber(sum, 0, (b << 16) | a);
            result.Write(sum, 0, 4);
            return result.ToArray();
        }

        /// <summary>Writes the data without making it smaller, in the form that every PNG reader understands.</summary>
        internal static void Store(Stream result, byte[] data)
        {
            int at = 0;
            do
            {
                int size = Math.Min(65535, data.Length - at);
                result.WriteByte((byte)(at + size == data.Length ? 1 : 0));
                result.WriteByte((byte)size);
                result.WriteByte((byte)(size >> 8));
                result.WriteByte((byte)~size);
                result.WriteByte((byte)(~size >> 8));
                result.Write(data, at, size);
                at += size;
            } while (at < data.Length);
        }

        static void PutNumber(byte[] bytes, int at, uint value)
        {
            bytes[at] = (byte)(value >> 24);
            bytes[at + 1] = (byte)(value >> 16);
            bytes[at + 2] = (byte)(value >> 8);
            bytes[at + 3] = (byte)value;
        }

        static readonly uint[] CrcTable = MakeCrcTable();

        static uint[] MakeCrcTable()
        {
            var table = new uint[256];
            for (uint i = 0; i < 256; i++)
            {
                uint value = i;
                for (int bit = 0; bit < 8; bit++) value = (value & 1) != 0 ? 0xEDB88320 ^ (value >> 1) : value >> 1;
                table[i] = value;
            }
            return table;
        }

        static void WriteChunk(Stream file, string name, byte[] data)
        {
            var number = new byte[4];
            PutNumber(number, 0, (uint)data.Length);
            file.Write(number, 0, 4);
            uint crc = 0xFFFFFFFF;
            foreach (char c in name)
            {
                file.WriteByte((byte)c);
                crc = CrcTable[(crc ^ c) & 255] ^ (crc >> 8);
            }
            foreach (byte value in data) crc = CrcTable[(crc ^ value) & 255] ^ (crc >> 8);
            file.Write(data, 0, data.Length);
            PutNumber(number, 0, crc ^ 0xFFFFFFFF);
            file.Write(number, 0, 4);
        }
    }
}
