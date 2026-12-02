using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.ServiceProcess;
using System.Text;
using System.Threading;

namespace WeingaertenServiceHost
{
    internal static class Program
    {
        private static int Main(string[] args)
        {
            if (args.Length >= 1 && string.Equals(args[0], "--check", StringComparison.OrdinalIgnoreCase))
            {
                return RunSelfCheck();
            }

            if (args.Length < 2)
            {
                Console.Error.WriteLine("Usage: weingaerten_service.exe <homeDir> <pythonExe> [port]");
                return 1;
            }

            string homeDir = args[0];
            string pythonExe = args[1];
            string port = args.Length >= 3 && !string.IsNullOrWhiteSpace(args[2]) ? args[2] : "8008";
            string dataHome = args.Length >= 4 && !string.IsNullOrWhiteSpace(args[3])
                ? args[3]
                : Path.Combine(homeDir, "homes", "original");

            ServiceBase.Run(new WeingaertenService(homeDir, pythonExe, port, dataHome));
            return 0;
        }

        private static int RunSelfCheck()
        {
            IntPtr job = IntPtr.Zero;
            try
            {
                job = JobObjectNative.CreateKillOnCloseJob();
                if (job == IntPtr.Zero)
                {
                    Console.Error.WriteLine("JobObject creation failed: Win32 error " + Marshal.GetLastWin32Error());
                    return 1;
                }
                Console.WriteLine("OK");
                return 0;
            }
            catch (Exception ex)
            {
                Console.Error.WriteLine("Self-check failed: " + ex.Message);
                return 1;
            }
            finally
            {
                if (job != IntPtr.Zero)
                {
                    JobObjectNative.CloseHandle(job);
                }
            }
        }
    }

    internal sealed class WeingaertenService : ServiceBase
    {
        private const string ServiceId = "WeingaertenWeb";

        private readonly string _homeDir;
        private readonly string _pythonExe;
        private readonly string _port;
        private readonly string _dataHome;
        private readonly object _sync = new object();

        private Process _child;
        private IntPtr _jobHandle = IntPtr.Zero;
        private StreamWriter _logWriter;
        private volatile bool _stopping;

        public WeingaertenService(string homeDir, string pythonExe, string port, string dataHome)
        {
            ServiceName = ServiceId;
            CanStop = true;
            CanShutdown = true;
            AutoLog = true;

            _homeDir = homeDir;
            _pythonExe = pythonExe;
            _port = port;
            _dataHome = dataHome;
        }

        protected override void OnStart(string[] args)
        {
            _stopping = false;
            OpenLog();
            Log("Starting WeingaertenWeb (project=" + _homeDir + ", dataHome=" + _dataHome + ", python=" + _pythonExe + ", port=" + _port + ")");

            string entryPoint = Path.Combine(_homeDir, "code", "weingaerten_web", "__main__.py");
            if (!File.Exists(_pythonExe))
            {
                string msg = "Python executable not found: " + _pythonExe;
                Log("ERROR: " + msg);
                throw new FileNotFoundException(msg, _pythonExe);
            }
            if (!File.Exists(entryPoint))
            {
                string msg = "Server entry point not found: " + entryPoint;
                Log("ERROR: " + msg);
                throw new FileNotFoundException(msg, entryPoint);
            }

            _jobHandle = JobObjectNative.CreateKillOnCloseJob();
            if (_jobHandle == IntPtr.Zero)
            {
                Log("WARNING: CreateJobObject failed with Win32 error " + Marshal.GetLastWin32Error());
            }

            string serverDir = Path.Combine(_homeDir, "code", "weingaerten_web");
            var psi = new ProcessStartInfo
            {
                FileName = _pythonExe,
                Arguments = string.Format("\"{0}\" {1}", serverDir, _port),
                WorkingDirectory = _homeDir,
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                StandardOutputEncoding = Encoding.UTF8,
                StandardErrorEncoding = Encoding.UTF8
            };
            psi.EnvironmentVariables["WEINGAERTEN_HOME"] = _dataHome;
            psi.EnvironmentVariables["PYTHONUNBUFFERED"] = "1";
            psi.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";

            var proc = new Process
            {
                StartInfo = psi,
                EnableRaisingEvents = true
            };
            proc.OutputDataReceived += (sender, e) =>
            {
                if (!string.IsNullOrEmpty(e.Data))
                {
                    Log("[stdout] " + e.Data);
                }
            };
            proc.ErrorDataReceived += (sender, e) =>
            {
                if (!string.IsNullOrEmpty(e.Data))
                {
                    Log("[stderr] " + e.Data);
                }
            };
            proc.Exited += OnChildExited;

            if (!proc.Start())
            {
                throw new InvalidOperationException("Failed to start Python web server process.");
            }

            _child = proc;

            if (_jobHandle != IntPtr.Zero && !JobObjectNative.AssignProcessToJobObject(_jobHandle, proc.Handle))
            {
                Log("WARNING: AssignProcessToJobObject failed with Win32 error " + Marshal.GetLastWin32Error());
            }

            proc.BeginOutputReadLine();
            proc.BeginErrorReadLine();

            Thread.Sleep(600);
            if (proc.HasExited)
            {
                int code = proc.ExitCode;
                Log("ERROR: Python web server exited immediately with exit code " + code);
                CleanupHandles();
                throw new InvalidOperationException("Web server exited immediately with code " + code);
            }

            Log("WeingaertenWeb child process started (PID " + proc.Id + ")");
        }

        private void OnChildExited(object sender, EventArgs e)
        {
            if (_stopping)
            {
                return;
            }

            int code = 1;
            try
            {
                var proc = sender as Process;
                if (proc != null)
                {
                    code = proc.ExitCode;
                }
            }
            catch
            {
                code = 1;
            }

            Log("ERROR: Child process exited unexpectedly with code " + code);
            ExitCode = code != 0 ? code : 1;
            try
            {
                Stop();
            }
            catch (Exception ex)
            {
                Log("ERROR calling Stop(): " + ex.Message);
            }
        }

        protected override void OnStop()
        {
            _stopping = true;
            Log("Stopping WeingaertenWeb...");
            StopChildProcess();
            CloseLog();
        }

        protected override void OnShutdown()
        {
            _stopping = true;
            Log("System shutdown: stopping WeingaertenWeb...");
            StopChildProcess();
            CloseLog();
        }

        private void StopChildProcess()
        {
            Process proc = _child;
            if (proc != null)
            {
                try
                {
                    if (!proc.HasExited)
                    {
                        RunTaskKill(proc.Id);
                        if (!proc.WaitForExit(3000))
                        {
                            proc.Kill();
                            proc.WaitForExit(2000);
                        }
                    }
                }
                catch (Exception ex)
                {
                    Log("WARNING stopping child process: " + ex.Message);
                }
            }

            CleanupHandles();
            Log("WeingaertenWeb stopped.");
        }

        private void RunTaskKill(int pid)
        {
            try
            {
                var psi = new ProcessStartInfo
                {
                    FileName = "taskkill.exe",
                    Arguments = "/PID " + pid + " /T /F",
                    UseShellExecute = false,
                    CreateNoWindow = true,
                    RedirectStandardOutput = true,
                    RedirectStandardError = true
                };
                using (Process tk = Process.Start(psi))
                {
                    if (tk != null)
                    {
                        tk.WaitForExit(5000);
                    }
                }
            }
            catch (Exception ex)
            {
                Log("WARNING taskkill failed: " + ex.Message);
            }
        }

        private void CleanupHandles()
        {
            if (_jobHandle != IntPtr.Zero)
            {
                try
                {
                    JobObjectNative.TerminateJobObject(_jobHandle, 0);
                }
                catch
                {
                }
                JobObjectNative.CloseHandle(_jobHandle);
                _jobHandle = IntPtr.Zero;
            }

            if (_child != null)
            {
                try
                {
                    _child.Dispose();
                }
                catch
                {
                }
                _child = null;
            }
        }

        private void OpenLog()
        {
            lock (_sync)
            {
                if (_logWriter != null)
                {
                    return;
                }
                try
                {
                    string logPath = Path.Combine(_homeDir, "server-service.log");
                    var stream = new FileStream(logPath, FileMode.Append, FileAccess.Write, FileShare.ReadWrite);
                    _logWriter = new StreamWriter(stream, new UTF8Encoding(false)) { AutoFlush = true };
                }
                catch
                {
                    _logWriter = null;
                }
            }
        }

        private void CloseLog()
        {
            lock (_sync)
            {
                if (_logWriter != null)
                {
                    try
                    {
                        _logWriter.Flush();
                        _logWriter.Dispose();
                    }
                    catch
                    {
                    }
                    _logWriter = null;
                }
            }
        }

        private void Log(string message)
        {
            lock (_sync)
            {
                if (_logWriter == null)
                {
                    return;
                }
                try
                {
                    _logWriter.WriteLine(DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss") + " " + message);
                }
                catch
                {
                }
            }
        }
    }

    internal static class JobObjectNative
    {
        private const int JobObjectExtendedLimitInformation = 9;
        private const uint JobObjectLimitKillOnJobClose = 0x00002000;

        [StructLayout(LayoutKind.Sequential)]
        private struct IO_COUNTERS
        {
            public ulong ReadOperationCount;
            public ulong WriteOperationCount;
            public ulong OtherOperationCount;
            public ulong ReadTransferCount;
            public ulong WriteTransferCount;
            public ulong OtherTransferCount;
        }

        [StructLayout(LayoutKind.Sequential)]
        private struct JOBOBJECT_BASIC_LIMIT_INFORMATION
        {
            public long PerProcessUserTimeLimit;
            public long PerJobUserTimeLimit;
            public uint LimitFlags;
            public UIntPtr MinimumWorkingSetSize;
            public UIntPtr MaximumWorkingSetSize;
            public uint ActiveProcessLimit;
            public UIntPtr Affinity;
            public uint PriorityClass;
            public uint SchedulingClass;
        }

        [StructLayout(LayoutKind.Sequential)]
        private struct JOBOBJECT_EXTENDED_LIMIT_INFORMATION
        {
            public JOBOBJECT_BASIC_LIMIT_INFORMATION BasicLimitInformation;
            public IO_COUNTERS IoInfo;
            public UIntPtr ProcessMemoryLimit;
            public UIntPtr JobMemoryLimit;
            public UIntPtr PeakProcessMemoryUsed;
            public UIntPtr PeakJobMemoryUsed;
        }

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        private static extern IntPtr CreateJobObject(IntPtr lpJobAttributes, string lpName);

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern bool SetInformationJobObject(
            IntPtr hJob,
            int infoType,
            IntPtr lpJobObjectInfo,
            uint cbJobObjectInfoLength);

        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);

        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern bool TerminateJobObject(IntPtr hJob, uint uExitCode);

        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern bool CloseHandle(IntPtr hObject);

        public static IntPtr CreateKillOnCloseJob()
        {
            IntPtr job = CreateJobObject(IntPtr.Zero, null);
            if (job == IntPtr.Zero)
            {
                return IntPtr.Zero;
            }

            var info = new JOBOBJECT_EXTENDED_LIMIT_INFORMATION();
            info.BasicLimitInformation.LimitFlags = JobObjectLimitKillOnJobClose;

            int length = Marshal.SizeOf(typeof(JOBOBJECT_EXTENDED_LIMIT_INFORMATION));
            IntPtr ptr = Marshal.AllocHGlobal(length);
            try
            {
                Marshal.StructureToPtr(info, ptr, false);
                if (!SetInformationJobObject(job, JobObjectExtendedLimitInformation, ptr, (uint)length))
                {
                    int err = Marshal.GetLastWin32Error();
                    CloseHandle(job);
                    throw new InvalidOperationException("SetInformationJobObject failed with Win32 error " + err);
                }
                return job;
            }
            finally
            {
                Marshal.FreeHGlobal(ptr);
            }
        }
    }
}
