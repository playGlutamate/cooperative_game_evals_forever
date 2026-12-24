// Part of the playtester adapter. https://github.com/playglutamate/cooperative_game_evals_forever, Apache-2.0
#nullable disable
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Net.Sockets;
using System.Text;
using System.Threading;

namespace Playtester
{
    /// <summary>
    /// The line between the game and the tester. A thread of its own reads whole messages and puts them in a queue. The game
    /// takes them out on its main thread, so no engine call ever happens anywhere else.
    /// </summary>
    public sealed class Connection : IDisposable
    {
        const int LongestMessage = 64 * 1024 * 1024;

        readonly TcpClient socket;
        readonly NetworkStream stream;
        readonly Queue<string> messages = new Queue<string>();
        bool closed;

        /// <summary>Connects to "host:port". Throws an IOException with a plain sentence if that fails within the time.</summary>
        public Connection(string address, int milliseconds = 10000)
        {
            int colon = address.LastIndexOf(':');
            if (address.StartsWith("ws", StringComparison.Ordinal) || colon < 1
                || !int.TryParse(address.Substring(colon + 1), NumberStyles.None, CultureInfo.InvariantCulture, out int port))
                throw new IOException("PLAYTESTER_ADDRESS must be host:port, such as 127.0.0.1:41873. It is " + address);
            string host = address.Substring(0, colon).Trim('[', ']');
            socket = host.IndexOf(':') >= 0 ? new TcpClient(AddressFamily.InterNetworkV6) : new TcpClient();
            try
            {
                if (!socket.ConnectAsync(host, port).Wait(milliseconds)) throw new IOException("nobody answered in time");
            }
            catch (Exception error)
            {
                socket.Close();
                Exception reason = error is AggregateException all ? all.GetBaseException() : error;
                throw new IOException("Cannot connect to the tester at " + address + ": " + reason.Message);
            }
            socket.NoDelay = true;
            stream = socket.GetStream();
            new Thread(ReadMessages) { IsBackground = true, Name = "playtester" }.Start();
        }

        /// <summary>True when the tester is gone and every message that came before has been taken.</summary>
        public bool Ended
        {
            get { lock (messages) return closed && messages.Count == 0; }
        }

        /// <summary>The next message, or null if there is none within the time. A negative time waits as long as it takes.</summary>
        public string Take(int milliseconds)
        {
            lock (messages)
            {
                if (messages.Count == 0 && !closed && milliseconds != 0)
                {
                    if (milliseconds > 0) Monitor.Wait(messages, milliseconds);
                    else while (messages.Count == 0 && !closed) Monitor.Wait(messages);
                }
                return messages.Count > 0 ? messages.Dequeue() : null;
            }
        }

        public void Send(string message)
        {
            byte[] bytes = Encoding.UTF8.GetBytes(message + "\n");
            try
            {
                stream.Write(bytes, 0, bytes.Length);
            }
            catch (Exception error) when (error is IOException || error is ObjectDisposedException)
            {
                Close();
            }
        }

        void ReadMessages()
        {
            var line = new MemoryStream();
            var chunk = new byte[65536];
            try
            {
                int size;
                while ((size = stream.Read(chunk, 0, chunk.Length)) > 0)
                {
                    int start = 0;
                    for (int end = Array.IndexOf(chunk, (byte)'\n', 0, size); end >= 0;
                         end = Array.IndexOf(chunk, (byte)'\n', start, size - start))
                    {
                        line.Write(chunk, start, end - start);
                        start = end + 1;
                        string message = Encoding.UTF8.GetString(line.GetBuffer(), 0, (int)line.Length);
                        line.SetLength(0);
                        if (message.Trim().Length == 0) continue;
                        lock (messages)
                        {
                            messages.Enqueue(message);
                            Monitor.PulseAll(messages);
                        }
                    }
                    line.Write(chunk, start, size - start);
                    if (line.Length > LongestMessage) break;
                }
            }
            catch (Exception error) when (error is IOException || error is ObjectDisposedException)
            {
                // The tester is gone. The game learns it from Ended.
            }
            Close();
        }

        void Close()
        {
            lock (messages)
            {
                closed = true;
                Monitor.PulseAll(messages);
            }
        }

        public void Dispose()
        {
            Close();
            socket.Close();
        }
    }
}
