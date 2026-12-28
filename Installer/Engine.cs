// Installer engine: what exists, what is missing, and how to get it. No window code here.
// Written for the C# 5 compiler that comes with Windows, so nothing extra is needed to build it.
using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net;
using System.Net.Sockets;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using Microsoft.Win32;

enum State { Unknown, Missing, Partial, Installed, Queued, Working, Failed, Gone }

class FileSpec { public string Path, Url, Hash; public long Size; }

class Item
{
    public string Id, Group, Name, Blurb, Kind, Tag, Run, Page = "", Licence = "", Prefix, Folder, Commit, Area;
    public long Bytes;
    public bool Core, Own, Admin, Short, Gone, Loose;     // Loose: the program updates itself, so any version of it counts.
    public string[] Need = new string[0], Lite, Speech;
    public List<FileSpec> Files = new List<FileSpec>();
    public Dictionary<string, string> Write = new Dictionary<string, string>();
    public volatile State State = State.Unknown;
    public volatile string Note = "", Found = "";      // Found: the result of the last file check.
    public volatile bool Check;                         // Queued to be checked, not installed.
    public List<FileSpec> Damaged = new List<FileSpec>();
    public long Done, Total, Have, Got;     // Bytes of the running job, bytes on disk, and bytes Ollama has fetched so far.
    public volatile bool Renew;             // Installed, but too old for something that needs it.
    /// Usable now. A check of an installed item changes nothing about it.
    public bool Ready { get { return State == State.Installed || Check && (State == State.Queued || State == State.Working); } }
    public bool Repo { get { return Kind == "repo"; } }
    public long Left { get { return Math.Max(0, Bytes - Have); } }
}

class Stop : Exception { public Stop() : base("Stopped. Start it again to continue where it left off.") { } }
class Trouble : Exception { public Trouble(string s) : base(s) { } }

static class Size
{
    public static string Text(long n)
    {
        if (n >= 100000000000) return (n / 1e9).ToString("0", CultureInfo.CurrentCulture) + " GB";
        if (n >= 1000000000) return (n / 1e9).ToString("0.0", CultureInfo.CurrentCulture) + " GB";
        if (n >= 1000000) return (n / 1e6).ToString("0", CultureInfo.CurrentCulture) + " MB";
        if (n > 0) return "under 1 MB";
        return "";
    }
}

/// Child programs that must not outlive this one, such as pip, tar and the extra model server.
static class Job
{
    [StructLayout(LayoutKind.Sequential)]
    struct Basic { public long a, b; public uint Flags; public UIntPtr c, d; public uint e; public UIntPtr f; public uint g, h; }
    [StructLayout(LayoutKind.Sequential)]
    struct Extended { public Basic Basic; public ulong a, b, c, d, e, f; public UIntPtr g, h, i, j; }
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] static extern IntPtr CreateJobObject(IntPtr a, string name);
    [DllImport("kernel32.dll")] static extern bool SetInformationJobObject(IntPtr job, int kind, ref Extended info, int size);
    [DllImport("kernel32.dll")] static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);
    static readonly IntPtr handle = Make();
    static IntPtr Make()
    {
        IntPtr h = CreateJobObject(IntPtr.Zero, null);
        var x = new Extended();
        x.Basic.Flags = 0x2000;     // Close everything in the job when this program ends.
        SetInformationJobObject(h, 9, ref x, Marshal.SizeOf(typeof(Extended)));
        return h;
    }
    public static void Add(Process p) { try { AssignProcessToJobObject(handle, p.Handle); } catch (InvalidOperationException) { } }
}

class Engine
{
    [DllImport("kernel32.dll")] static extern uint SetThreadExecutionState(uint flags);

    public readonly List<Item> Items = new List<Item>();        // In the order they should be installed.
    public readonly List<Item> Library = new List<Item>();
    public string Root;
    public volatile Item Now;
    public volatile bool Busy;
    readonly List<Item> queue = new List<Item>();
    readonly object gate = new object();
    CancellationTokenSource cancel = new CancellationTokenSource();
    readonly Queue<string> log = new Queue<string>();
    public int LogCount;
    Process extra;

    public Engine(string root)
    {
        ServicePointManager.SecurityProtocol = (SecurityProtocolType)(3072 | 12288);
        ServicePointManager.DefaultConnectionLimit = 16;
        ServicePointManager.Expect100Continue = false;
        Load();
        Root = root;
    }

    // ------------------------------------------------------------ catalogue

    static Stream Resource(string name) { return Assembly.GetExecutingAssembly().GetManifestResourceStream(name); }
    static string Str(IDictionary<string, object> d, string k) { object v; return d.TryGetValue(k, out v) && v != null ? Convert.ToString(v, CultureInfo.InvariantCulture) : ""; }
    static bool Yes(IDictionary<string, object> d, string k) { object v; return d.TryGetValue(k, out v) && v is bool && (bool)v; }
    static string[] List(IDictionary<string, object> d, string k)
    {
        object v;
        return d.TryGetValue(k, out v) ? ((System.Collections.IEnumerable)v).Cast<object>().Select(o => (string)o).ToArray() : new string[0];
    }

    void Load()
    {
        string text;
        using (var r = new StreamReader(Resource("catalog.json"), Encoding.UTF8)) text = r.ReadToEnd();
        var js = new JavaScriptSerializer { MaxJsonLength = int.MaxValue };
        var all = (Dictionary<string, object>)js.DeserializeObject(text);
        foreach (Dictionary<string, object> d in (object[])all["items"])
        {
            var it = new Item
            {
                Id = Str(d, "id"), Group = Str(d, "group"), Name = Str(d, "name"), Blurb = Str(d, "blurb"), Kind = Str(d, "kind"), Tag = Str(d, "tag"),
                Run = Str(d, "run"), Page = Str(d, "page"), Licence = Str(d, "licence"), Prefix = Str(d, "prefix"), Bytes = Convert.ToInt64(d["bytes"]),
                Core = Yes(d, "core"), Own = Yes(d, "own"), Admin = Yes(d, "admin"), Loose = Yes(d, "loose"), Need = List(d, "need"), Lite = List(d, "lite"), Speech = List(d, "speech")
            };
            if (d.ContainsKey("files"))
                foreach (object[] f in (object[])d["files"])
                    it.Files.Add(new FileSpec { Path = (string)f[0], Url = (string)f[1], Size = Convert.ToInt64(f[2]), Hash = (string)f[3] });
            if (d.ContainsKey("write"))
                foreach (var w in (Dictionary<string, object>)d["write"]) it.Write[w.Key] = (string)w.Value;
            Items.Add(it);
        }
        foreach (object[] r in (object[])all["library"])
            Library.Add(new Item
            {
                Id = "repo:" + r[0], Kind = "repo", Group = "Source library", Name = (string)r[0], Area = (string)r[1], Short = (bool)r[2], Blurb = (string)r[3],
                Licence = (string)r[4], Folder = (string)r[5], Commit = (string)r[6], Bytes = Convert.ToInt64(r[7]), Gone = (bool)r[8],
                Page = "https://github.com/" + r[0] + ((bool)r[8] ? "" : "/tree/" + r[6])
            });
    }

    public Item Find(string id) { return Items.Concat(Library).FirstOrDefault(i => i.Id == id); }

    // ------------------------------------------------------------ paths

    public string At(string relative) { return Path.Combine(Root, relative.Replace('/', '\\')); }
    /// Windows' long form, so that deep project folders over 260 characters work.
    static string Long(string path) { return path.StartsWith(@"\\") ? path : @"\\?\" + path; }
    static string Home { get { return Environment.GetFolderPath(Environment.SpecialFolder.UserProfile); } }

    public static bool HasApp(string folder) { return File.Exists(Path.Combine(folder, @"AI.Me\AimeePhotoTest\standalone.py")); }

    /// Why a folder cannot be used, or null.
    public static string Unusable(string folder)
    {
        string full;
        try { full = Path.GetFullPath(folder); } catch (Exception) { return "That is not a folder Windows can use."; }
        if (full.StartsWith(@"\\")) return "Choose a folder on this PC, not on the network.";
        if (full.Length < 4) return "Choose a folder, not a whole drive. For example " + full + "Maistro";
        if (full.Any(c => c > 126)) return "The voice program needs a folder path with plain English letters. For example C:\\Maistro";
        if (full.Length > 90) return "That path is too long. Choose a shorter one.";
        foreach (var bad in new[] { Environment.SpecialFolder.Windows, Environment.SpecialFolder.ProgramFiles, Environment.SpecialFolder.ProgramFilesX86 })
            if ((full + "\\").StartsWith(Environment.GetFolderPath(bad) + "\\", StringComparison.OrdinalIgnoreCase)) return "Windows protects that folder. Choose another one.";
        return null;
    }

    static string OllamaExe()
    {
        string p = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), @"Programs\Ollama\ollama.exe");
        if (File.Exists(p)) return p;
        foreach (var dir in (Environment.GetEnvironmentVariable("PATH") ?? "").Split(';'))
            try { if (dir.Length > 0 && File.Exists(Path.Combine(dir.Trim('"'), "ollama.exe"))) return Path.Combine(dir.Trim('"'), "ollama.exe"); }
            catch (ArgumentException) { }
        return null;
    }

    string Store(Item it)
    {
        if (it.Own) return At("Models/Ollama");
        return Environment.GetEnvironmentVariable("OLLAMA_MODELS", EnvironmentVariableTarget.User) ?? Environment.GetEnvironmentVariable("OLLAMA_MODELS") ?? Path.Combine(Home, @".ollama\models");
    }

    string Python()
    {
        string own = At("Runtime/python/python.exe");
        if (File.Exists(own)) return own;
        // An AI.Me that was set up by hand uses the Python already on the PC. That is fine while it is complete.
        var p = Find("packages");
        return Has(".lite", p.Lite) && Has(".aime-speech", p.Speech) ? VenvHome(".lite") : null;
    }

    /// The python.exe an AI.Me environment was made from, if both still exist.
    string VenvHome(string venv)
    {
        try
        {
            if (!File.Exists(At("AI.Me/" + venv + "/Scripts/python.exe"))) return null;
            foreach (var line in File.ReadAllLines(At("AI.Me/" + venv + "/pyvenv.cfg")))
                if (line.StartsWith("home = ")) { string p = Path.Combine(line.Substring(7).Trim(), "python.exe"); return File.Exists(p) ? p : null; }
        }
        catch (IOException) { }
        return null;
    }

    bool Has(string venv, IEnumerable<string> specs)
    {
        if (VenvHome(venv) == null) return false;
        string dir = At("AI.Me/" + venv + "/Lib/site-packages");
        if (!Directory.Exists(dir)) return false;
        if (File.Exists(Unfinished(venv))) return false;
        Func<string, string, string> key = (name, version) => name.ToLowerInvariant().Replace('-', '_').Replace('.', '_') + "=" + version;
        var found = new HashSet<string>();
        foreach (var d in Directory.GetDirectories(dir, "*.dist-info"))
        {
            string n = Path.GetFileNameWithoutExtension(d); int cut = n.LastIndexOf('-');
            if (cut > 0) found.Add(key(n.Substring(0, cut), n.Substring(cut + 1)));
        }
        return specs.All(s => { var p = s.Split(' ')[0].Split(new[] { "==" }, StringSplitOptions.None); return found.Contains(key(p[0], p[1])); });
    }

    /// There while packages are being written, and after one of them failed its test.
    string Unfinished(string venv) { return At("AI.Me/" + venv + "/unfinished.txt"); }

    /// Where the separate Maistro Live app is: where its owner keeps it, or our download. Null when it is not here.
    public string Live()
    {
        try
        {
            string file = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), @"Maistro\link.json");
            if (File.Exists(file))
            {
                string exe = Str((Dictionary<string, object>)new JavaScriptSerializer().DeserializeObject(File.ReadAllText(file)), "exe");
                if (Path.GetFileName(exe).Equals("Maistro.exe", StringComparison.OrdinalIgnoreCase) && File.Exists(exe)) return exe;
            }
        }
        catch (Exception e) { if (!(e is IOException || e is UnauthorizedAccessException || e is ArgumentException || e is InvalidOperationException || e is InvalidCastException)) throw; }
        string own = At(Find("maistro-live").Files[0].Path);
        return File.Exists(own) ? own : null;
    }

    // ------------------------------------------------------------ what is here already

    static bool Same(string path, long size) { var f = new FileInfo(Long(path)); return f.Exists && f.Length == size; }
    bool Here(Item it, FileSpec f) { return it.Loose ? File.Exists(Long(At(f.Path))) : Same(At(f.Path), f.Size); }
    static bool Bad(Item it, FileSpec f) { lock (it.Damaged) return it.Damaged.Contains(f); }
    static long Length(string path) { var f = new FileInfo(path); return f.Exists ? f.Length : 0; }

    IEnumerable<ZipArchiveEntry> Payload(ZipArchive zip, Item it)
    {
        return zip.Entries.Where(e => e.Name.Length > 0 && e.FullName.StartsWith("AI.Me/") == (it.Prefix == "AI.Me/"));
    }

    public void Detect(Item it)
    {
        if (it.State == State.Working || it.State == State.Queued) return;
        try { Look(it); }
        catch (Exception e) { it.State = State.Missing; it.Note = e.Message; }
    }

    void Look(Item it)
    {
        bool failed = it.State == State.Failed, ok = false, some = false;
        long have = 0;
        switch (it.Kind)
        {
            case "payload":
                using (var zip = new ZipArchive(Resource("payload.zip")))
                {
                    var all = Payload(zip, it).ToList();
                    if (it.Bytes == 0) it.Bytes = all.Sum(e => e.Length);
                    all.RemoveAll(e => e.FullName == "AI.Me/version.txt");       // Its absence only means "older".
                    int n = all.Count(e => File.Exists(At(e.FullName)));
                    ok = n == all.Count; some = n > 0;
                }
                break;
            case "python": ok = Python() != null; break;
            case "packages": ok = Has(".lite", it.Lite) && Has(".aime-speech", it.Speech); break;
            case "program": ok = it.Id == "ollama" ? OllamaExe() != null : Runtime14(); break;
            case "ollama": ok = Pulled(it); have = Interlocked.Read(ref it.Got); break;
            case "repo":
                string dir = At(it.Folder);
                ok = Directory.Exists(dir) && Directory.EnumerateFileSystemEntries(dir).Any();
                break;
            case "files":
                foreach (var f in it.Files)
                {
                    if (Here(it, f)) have += f.Size;
                    else { var part = new FileInfo(Long(At(f.Path) + ".part")); if (part.Exists) { have += Math.Min(part.Length, f.Size); } }
                }
                ok = it.Id == "maistro-live" && Live() != null || it.Files.All(f => Here(it, f)) && it.Write.Keys.All(w => File.Exists(At(w)));
                some = have > it.Bytes / 100 || have > 100000000;       // A shared readme alone does not count.
                break;
        }
        it.Have = ok ? it.Bytes : have;
        if (ok && !failed) { it.State = State.Installed; it.Note = ""; }      // A failure stays visible until the next try.
        else if (it.Gone) it.State = State.Gone;
        else if (!failed) it.State = some ? State.Partial : State.Missing;
    }

    static bool Runtime14()
    {
        using (var root = RegistryKey.OpenBaseKey(RegistryHive.LocalMachine, RegistryView.Registry64))
        using (var k = root.OpenSubKey(@"SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64"))
            return k != null && Convert.ToInt32(k.GetValue("Installed", 0)) == 1 && Convert.ToInt32(k.GetValue("Minor", 0)) >= 40;
    }

    bool Pulled(Item it)
    {
        string store = Store(it), name = it.Tag.Replace(':', '\\');
        foreach (var p in new[] { @"manifests\registry.ollama.ai\library\", @"manifests-v2\ollama.com\library\" })
        {
            string file = Path.Combine(store, p + name);
            if (!File.Exists(file)) continue;
            var layers = Regex.Matches(File.ReadAllText(file), "sha256:([0-9a-f]{64})").Cast<Match>().Select(m => m.Groups[1].Value).Distinct().ToList();
            if (layers.Count > 0 && layers.All(l => File.Exists(Path.Combine(store, @"blobs\sha256-" + l)))) return true;
        }
        return false;
    }

    public void DetectAll()
    {
        foreach (var it in Items) Detect(it);
        Parallel.ForEach(Library, new ParallelOptions { MaxDegreeOfParallelism = 6 }, Detect);
    }

    // ------------------------------------------------------------ queue

    public void Say(string text)
    {
        string line = DateTime.Now.ToString("HH:mm:ss") + "  " + text;
        lock (log)
        {
            log.Enqueue(line); LogCount++;
            while (log.Count > 400) log.Dequeue();
            try { if (Directory.Exists(Root)) File.AppendAllText(At("maistro-setup.log"), DateTime.Now.ToString("yyyy-MM-dd ") + line + "\r\n"); }
            catch (IOException) { } catch (UnauthorizedAccessException) { }
        }
    }
    public string Log() { lock (log) return string.Join("\r\n", log); }

    /// The items plus whatever they need, in install order, without what is already here.
    public List<Item> Plan(IEnumerable<Item> wanted)
    {
        var want = new HashSet<Item>();
        Action<Item> add = null;
        add = i => { if (i.Gone || !want.Add(i)) return; foreach (var n in i.Need) { var x = Find(n); if (!x.Ready) add(x); } };
        foreach (var i in wanted) if (!i.Ready) add(i);
        return Items.Concat(Library).Where(want.Contains).ToList();
    }

    /// Bytes still to fetch. A file that two items share counts once.
    public long Need(IEnumerable<Item> plan)
    {
        var seen = new HashSet<string>(); long n = 0;
        foreach (var i in plan)
            if (i.Kind == "files") { foreach (var f in i.Files) if ((!Here(i, f) || Bad(i, f)) && seen.Add(f.Path)) n += f.Size; }
            else if (i.State != State.Installed) n += i.Kind == "payload" ? 0 : i.Bytes;
        return n;
    }

    /// Null, or a sentence about the drive that is too full.
    public string Space(IEnumerable<Item> plan)
    {
        var drives = new Dictionary<string, long>(StringComparer.OrdinalIgnoreCase);
        Action<string, long> on = (path, n) => { string d = Path.GetPathRoot(path); long had; drives.TryGetValue(d, out had); drives[d] = had + n; };
        var seen = new HashSet<string>();
        Func<FileSpec, long> rest = f => Math.Max(0, f.Size - Length(Long(At(f.Path) + ".part")));
        // What is already waiting or running needs its room too.
        var coming = Items.Concat(Library).Where(i => !i.Check && (i.State == State.Queued || i.State == State.Working));
        foreach (var i in coming.Union(plan).ToList())
        {
            if (i.Ready && i.Damaged.Count == 0) continue;
            if (i.Kind == "ollama") on(Store(i), Math.Max(0, i.Bytes - Interlocked.Read(ref i.Got)));
            else if (i.Kind == "files") { foreach (var f in i.Files) if ((!Here(i, f) || Bad(i, f)) && seen.Add(f.Path)) on(Root, rest(f)); }
            else if (i.Id == "ollama") { on(Root, rest(i.Files[0])); on(Home, i.Bytes * 3); }
            else on(Root, i.Kind == "repo" ? i.Bytes * 3 / 2 : i.Bytes * 5);        // Packed downloads grow when they are unpacked.
        }
        foreach (var d in drives)
        {
            long free = new DriveInfo(d.Key).AvailableFreeSpace, need = d.Value + 3000000000;
            if (free < need) return "Drive " + d.Key.TrimEnd('\\') + " has " + Size.Text(free) + " free. This needs about " + Size.Text(need) + ".";
        }
        return null;
    }

    public void Enqueue(IEnumerable<Item> plan)
    {
        lock (gate)
        {
            foreach (var i in plan)
                if (i.State != State.Queued && i.State != State.Working && i.State != State.Installed && !i.Gone) { i.State = State.Queued; i.Note = ""; queue.Add(i); }
            var order = Items.Concat(Library).ToList();
            queue.Sort((a, b) => order.IndexOf(a).CompareTo(order.IndexOf(b)));
            if (Busy || queue.Count == 0) return;
            Busy = true;
            cancel = new CancellationTokenSource();
            new Thread(Work) { IsBackground = true, Name = "installer" }.Start();
        }
    }

    /// Queue a full check of the files of an item that is installed.
    public void Examine(Item it)
    {
        lock (gate)
        {
            if (it.State != State.Installed) return;
            it.Check = true; it.State = State.Queued; it.Found = it.Note = "";
            queue.Insert(0, it);
            if (Busy) return;
            Busy = true;
            cancel = new CancellationTokenSource();
            new Thread(Work) { IsBackground = true, Name = "installer" }.Start();
        }
    }

    /// Install something again that is here: files the last check found damaged, or a program that is too old.
    /// Nothing is removed before its replacement has arrived and is correct.
    public void Again(Item it)
    {
        lock (gate) { if (it.State == State.Queued || it.State == State.Working) return; it.Found = ""; it.State = State.Partial; }
        Enqueue(Plan(new[] { it }));
    }

    /// Stop one item, or everything when it is null. Finished parts stay on disk.
    public void Cancel(Item it)
    {
        lock (gate)
        {
            if (it == null || it.State == State.Queued)
                foreach (var i in (it == null ? queue.ToList() : new List<Item> { it })) { queue.Remove(i); i.Check = false; i.State = State.Unknown; Task.Run(() => Detect(i)); }
            if (it == null || it == Now) cancel.Cancel();
        }
    }

    public int Waiting { get { lock (gate) return queue.Count; } }

    void Work()
    {
        SetThreadExecutionState(0x80000001);        // Keep the PC awake while something is downloading.
        for (;;)
        {
            Item it; CancellationToken stop;
            lock (gate)
            {
                if (queue.Count == 0) { Now = null; Busy = false; break; }
                it = queue[0]; queue.RemoveAt(0);
                if (cancel.IsCancellationRequested) cancel = new CancellationTokenSource();
                stop = cancel.Token;
                it.State = State.Working; it.Done = it.Total = 0; Now = it;
            }
            State end; string note = "";
            if (it.Check)
            {
                try { it.Found = Verify(it, stop); Say(it.Name + ": " + it.Found); }
                catch (Exception e) { it.Found = stop.IsCancellationRequested ? "" : "The check stopped: " + e.Message; }
                it.Check = false; it.State = State.Unknown;
                Detect(it);
                continue;
            }
            it.Found = "";
            try
            {
                foreach (var n in it.Need) { var x = Find(n); if (!x.Ready) throw new Trouble(x.Name + " is needed first and is not ready. Start it again."); }
                Say(it.Name + ": started");
                Install(it, stop);
                end = State.Installed; it.Renew = false;
                Say(it.Name + ": done");
            }
            catch (Exception e)
            {
                if (stop.IsCancellationRequested) { end = State.Unknown; Say(it.Name + ": stopped"); }
                else { end = State.Failed; note = Plain(e); Say(it.Name + ": FAILED. " + e); }
            }
            it.Note = note; it.State = end; it.Done = it.Total = 0;
            Detect(it);
            if (end == State.Installed && it.State != State.Installed) { it.State = State.Failed; it.Note = "It finished, but some parts are still missing. Try again, or open Activity."; Say(it.Name + ": not complete after installing"); }
        }
        SetThreadExecutionState(0x80000000);
    }

    static string Plain(Exception e)
    {
        var many = e as AggregateException;
        if (many != null) e = many.Flatten().InnerExceptions.First();
        var web = e as WebException;
        if (web != null)
        {
            var r = web.Response as HttpWebResponse;
            if (r != null) return r.StatusCode == HttpStatusCode.NotFound ? "The download is no longer there (404)." : "The website answered with an error (" + (int)r.StatusCode + "). Try again later.";
            return "No connection to the download. Check the internet and try again. What is already downloaded is kept.";
        }
        if (e is Win32Exception && ((Win32Exception)e).NativeErrorCode == 1223) return "Windows asked for permission and it was not given. Try again and choose Yes.";
        return e.Message;
    }

    // ------------------------------------------------------------ installing

    void Install(Item it, CancellationToken stop)
    {
        Directory.CreateDirectory(Root);
        switch (it.Kind)
        {
            case "payload": Unpack(it, false); break;
            case "files":
                GetAll(it, stop);
                foreach (var w in it.Write) { Directory.CreateDirectory(Path.GetDirectoryName(At(w.Key))); File.WriteAllText(At(w.Key), w.Value, new UTF8Encoding(false)); }
                break;
            case "program": Program(it, stop); break;
            case "python": InstallPython(it, stop); break;
            case "packages": Packages(it, stop); break;
            case "ollama": Pull(it, stop); break;
            case "repo": Project(it, stop); break;
        }
    }

    /// Writes missing app files. With repair, files that differ are saved to Backups and replaced.
    public int Unpack(Item it, bool repair)
    {
        int changed = 0;
        bool mixed = !repair && (Workshop || Differs());
        string backup = At("Backups/" + (it.Prefix == "" ? "Maistro" : "AI.Me") + "_" + DateTime.Now.ToString("yyyy-MM-dd_HHmmss") + "_before-repair");
        using (var zip = new ZipArchive(Resource("payload.zip")))
            foreach (var e in Payload(zip, it))
            {
                string to = At(e.FullName);
                byte[] data;
                using (var s = e.Open()) using (var m = new MemoryStream()) { s.CopyTo(m); data = m.ToArray(); }
                if (File.Exists(to))
                {
                    if (!repair || File.ReadAllBytes(to).SequenceEqual(data)) continue;
                    string keep = Path.Combine(backup, e.FullName.Replace('/', '\\'));
                    Directory.CreateDirectory(Path.GetDirectoryName(keep));
                    File.Copy(to, keep);
                }
                if (mixed && e.FullName == "AI.Me/version.txt") continue;      // Older files stay, so this is not the new version yet.
                Directory.CreateDirectory(Path.GetDirectoryName(to));
                File.WriteAllBytes(to + ".new", data);
                if (File.Exists(to)) File.Replace(to + ".new", to, null); else File.Move(to + ".new", to);
                changed++;
            }
        if (repair) Say(it.Name + ": " + (changed == 0 ? "all files are as delivered" : changed + " files restored. The earlier ones are in " + backup));
        return changed;
    }

    /// Whether any app file that is here is not the one inside this program.
    bool Differs()
    {
        using (var zip = new ZipArchive(Resource("payload.zip")))
            foreach (var e in zip.Entries.Where(e => e.Name.Length > 0 && File.Exists(At(e.FullName))))
                using (var s = e.Open()) using (var m = new MemoryStream()) { s.CopyTo(m); if (!File.ReadAllBytes(At(e.FullName)).SequenceEqual(m.ToArray())) return true; }
        return false;
    }

    /// Why the app files must not be put back to the ones inside this program, or null.
    public string NoRepair()
    {
        if (Workshop) return "This is the folder the installer is made from. Repair would replace your own files with the published ones.";
        try { if (Updates.Newer(File.ReadAllText(At("AI.Me/version.txt")).Trim(), Build.Version)) return "The app files are newer than this control panel. Update the control panel first."; }
        catch (IOException) { }
        return null;
    }

    /// A folder with the installer's own source is being worked on. Updates never write over it.
    public bool Workshop { get { return File.Exists(At("Installer/make_catalog.py")); } }

    /// The app files are older than the ones inside this program.
    public bool Outdated
    {
        get
        {
            if (Workshop || !HasApp(Root)) return false;
            try { return Updates.Newer(Build.Version, File.ReadAllText(At("AI.Me/version.txt")).Trim()); }
            catch (IOException) { return true; }
        }
    }

    void GetAll(Item it, CancellationToken stop)
    {
        it.Total = it.Files.Sum(f => f.Size);
        var wrong = new List<Exception>();
        Parallel.ForEach(System.Collections.Concurrent.Partitioner.Create(it.Files, System.Collections.Concurrent.EnumerablePartitionerOptions.NoBuffering), new ParallelOptions { MaxDegreeOfParallelism = 4 }, f =>
        {
            if (stop.IsCancellationRequested) return;
            try { Get(f, it, stop); }
            catch (Exception e) { lock (wrong) wrong.Add(e); if (!(e is Stop)) Say(it.Name + ": " + f.Path + ": " + e.Message); }
        });
        if (stop.IsCancellationRequested) throw new Stop();
        if (wrong.Count > 0) throw new AggregateException(wrong);
    }

    /// Download one file, continue a partial one, and accept it only if its checksum is right.
    void Get(FileSpec f, Item it, CancellationToken stop)
    {
        string to = Long(At(f.Path)), part = to + ".part";
        if (Here(it, f) && (!Bad(it, f) || Right(f, it, stop))) { lock (it.Damaged) it.Damaged.Remove(f); Interlocked.Add(ref it.Done, f.Size); return; }
        Directory.CreateDirectory(Path.GetDirectoryName(to));
        long best = Length(part);
        for (int tries = 1, offline = 0; ; tries++)
        {
            long counted = 0;
            try
            {
                using (HashAlgorithm hash = f.Hash.Length == 64 ? (HashAlgorithm)SHA256.Create() : SHA1.Create())
                using (var file = new FileStream(part, FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.Read, 1 << 20))
                {
                    if (file.Length > f.Size) file.SetLength(0);
                    var buffer = new byte[1 << 18]; int n;
                    Action start = () => { hash.Initialize(); if (f.Hash.Length == 40) { var h = Encoding.ASCII.GetBytes("blob " + f.Size + "\0"); hash.TransformBlock(h, 0, h.Length, h, 0); } };
                    Action<int> count = c => { hash.TransformBlock(buffer, 0, c, buffer, 0); counted += c; Interlocked.Add(ref it.Done, c); };
                    start();
                    while ((n = file.Read(buffer, 0, buffer.Length)) > 0) { if (stop.IsCancellationRequested) throw new Stop(); count(n); }
                    if (file.Length < f.Size)
                    {
                        var ask = Ask(f.Url);
                        if (file.Length > 0) ask.AddRange(file.Length);
                        using (stop.Register(ask.Abort))
                        using (var answer = (HttpWebResponse)ask.GetResponse())
                        using (var body = answer.GetResponseStream())
                        {
                            if (file.Length > 0 && !(answer.StatusCode == HttpStatusCode.PartialContent && (answer.Headers["Content-Range"] ?? "").StartsWith("bytes " + file.Length + "-")))
                            {
                                Say(it.Name + ": the server sent " + Path.GetFileName(f.Path) + " from the start again");
                                if (answer.StatusCode != HttpStatusCode.OK) throw new Trouble("The server could not continue this download.");
                                file.SetLength(0); start(); Interlocked.Add(ref it.Done, -counted); counted = 0;
                            }
                            while ((n = body.Read(buffer, 0, buffer.Length)) > 0)
                            {
                                if (stop.IsCancellationRequested) throw new Stop();
                                file.Write(buffer, 0, n); count(n);
                                if (file.Length > f.Size) break;
                            }
                        }
                    }
                    if (file.Length < f.Size) throw new IOException("The connection closed early.");
                    hash.TransformFinalBlock(new byte[0], 0, 0);
                    string got = BitConverter.ToString(hash.Hash).Replace("-", "").ToLowerInvariant();
                    if (got != f.Hash) { file.SetLength(0); throw new Trouble("The downloaded file does not match its published checksum, so it was thrown away: " + Path.GetFileName(f.Path)); }
                }
                if (File.Exists(to))
                {
                    // Changed or damaged. It may be somebody's own work, so it is kept.
                    string keep = At("Backups/" + DateTime.Now.ToString("yyyy-MM-dd_HHmmss") + "_replaced/" + f.Path);
                    Directory.CreateDirectory(Path.GetDirectoryName(Long(keep)));
                    File.Move(to, Long(keep));
                    Say(it.Name + ": the earlier " + Path.GetFileName(f.Path) + " is now " + keep);
                }
                Settle(() => File.Move(part, to));
                lock (it.Damaged) it.Damaged.Remove(f);
                return;
            }
            catch (Exception e)
            {
                Interlocked.Add(ref it.Done, -counted);
                if (stop.IsCancellationRequested) throw new Stop();
                var web = e as WebException; var r = web == null ? null : web.Response as HttpWebResponse;
                bool final = r != null && (r.StatusCode == HttpStatusCode.NotFound || r.StatusCode == HttpStatusCode.Unauthorized || r.StatusCode == HttpStatusCode.Forbidden);
                bool full = e is IOException && (e.HResult & 0xffff) == 112;
                if (final || full) throw;
                long now = Length(part);
                if (!(e is Trouble) && now > best) { best = now; tries = offline = 0; }     // It is getting somewhere.
                // Without any answer the internet is probably away. Wait for it, for about an hour.
                bool away = web != null && web.Response == null && web.Status != WebExceptionStatus.TrustFailure;
                if (away) { tries--; offline++; }
                if (tries >= 6 || offline >= 60) throw;
                if (offline > 1) it.Note = "No connection. Trying again…";
                bool stopped = stop.WaitHandle.WaitOne(TimeSpan.FromSeconds(offline > 4 ? 60 : Math.Min(30, 2 << (tries + offline))));
                it.Note = "";
                if (stopped) throw new Stop();
            }
        }
    }

    /// Whether the file on disk has the published checksum.
    bool Right(FileSpec f, Item it, CancellationToken stop, bool count = false)
    {
        using (HashAlgorithm hash = f.Hash.Length == 64 ? (HashAlgorithm)SHA256.Create() : SHA1.Create())
        using (var file = new FileStream(Long(At(f.Path)), FileMode.Open, FileAccess.Read, FileShare.ReadWrite, 1 << 20))
        {
            var b = new byte[1 << 20]; int n;
            if (f.Hash.Length == 40) { var h = Encoding.ASCII.GetBytes("blob " + f.Size + "\0"); hash.TransformBlock(h, 0, h.Length, h, 0); }
            while ((n = file.Read(b, 0, b.Length)) > 0) { if (stop.IsCancellationRequested) throw new Stop(); hash.TransformBlock(b, 0, n, b, 0); if (count) it.Done += n; }
            hash.TransformFinalBlock(b, 0, 0);
            return BitConverter.ToString(hash.Hash).Replace("-", "").ToLowerInvariant() == f.Hash;
        }
    }

    public static HttpWebRequest Ask(string url)
    {
        var r = (HttpWebRequest)WebRequest.Create(url);
        r.UserAgent = "MaistroSetup/" + Build.Version;
        r.Timeout = r.ReadWriteTimeout = 60000;
        return r;
    }

    void Program(Item it, CancellationToken stop)
    {
        GetAll(it, stop);
        string exe = At(it.Files[0].Path);
        it.Total = 0; it.Note = it.Admin ? "Waiting for Windows permission…" : "Installing…";
        // Not part of our job object: Ollama keeps running after its installer and after this window closes.
        using (var p = Process.Start(new ProcessStartInfo(exe, it.Run) { UseShellExecute = true, Verb = it.Admin ? "runas" : "" }))
        {
            if (p != null)
            {
                p.WaitForExit();        // An installer is never cut off half way.
                if (p.ExitCode != 0 && p.ExitCode != 1638 && p.ExitCode != 3010) throw new Trouble(it.Name + " did not install. Its installer ended with code " + p.ExitCode + ".");
            }
        }
        for (int i = 0; i < 40 && it.Id == "ollama" && OllamaExe() == null; i++) Thread.Sleep(500);
        TryDelete(exe);
    }

    static void TryDelete(string file) { try { File.Delete(file); } catch (IOException) { } catch (UnauthorizedAccessException) { } }

    /// End a program of ours together with the ones it started. pip, for example, works in a second process.
    static void KillTree(Process p)
    {
        try
        {
            if (p.HasExited) return;
            using (var k = Process.Start(new ProcessStartInfo("taskkill.exe", "/PID " + p.Id + " /T /F") { UseShellExecute = false, CreateNoWindow = true })) k.WaitForExit(8000);
            if (!p.WaitForExit(3000)) p.Kill();
        }
        catch (InvalidOperationException) { } catch (Win32Exception) { }
    }

    /// Run a program without a window and return what it printed.
    public string Tool(string exe, string args, CancellationToken stop, Action<string> line = null, string input = null, string dir = null)
    {
        var s = new ProcessStartInfo(exe, args) { UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, RedirectStandardError = true, RedirectStandardInput = true,
            StandardOutputEncoding = Encoding.UTF8, StandardErrorEncoding = Encoding.UTF8, WorkingDirectory = dir ?? Root };
        Quiet(s);
        var text = new StringBuilder();
        using (var p = new Process { StartInfo = s })
        {
            DataReceivedEventHandler got = (o, e) => { if (e.Data == null) return; lock (text) text.AppendLine(e.Data); if (line != null) line(e.Data); };
            p.OutputDataReceived += got; p.ErrorDataReceived += got;
            p.Start(); Job.Add(p);
            p.BeginOutputReadLine(); p.BeginErrorReadLine();
            if (input != null) p.StandardInput.Write(input);
            p.StandardInput.Close();
            while (!p.WaitForExit(200)) if (stop.IsCancellationRequested) { KillTree(p); throw new Stop(); }
            p.WaitForExit();
            string all; lock (text) all = text.ToString().Trim();
            if (p.ExitCode != 0)
            {
                Say(Path.GetFileName(exe) + " ended with code " + p.ExitCode + "\r\n" + all);
                string last = all.Split('\n').Select(x => x.Trim()).LastOrDefault(x => x.Length > 0);
                throw new Trouble(last ?? Path.GetFileName(exe) + " ended with code " + p.ExitCode);
            }
            return all;
        }
    }

    /// The same private settings as Start.cmd, and none of the PC's own Python settings.
    public static void Quiet(ProcessStartInfo s)
    {
        foreach (var k in s.EnvironmentVariables.Keys.Cast<string>().ToList())
            if (k.StartsWith("PIP_", StringComparison.OrdinalIgnoreCase) || k.StartsWith("PYTHON", StringComparison.OrdinalIgnoreCase) || k.Equals("AIME_THREAD", StringComparison.OrdinalIgnoreCase)) s.EnvironmentVariables.Remove(k);
        s.EnvironmentVariables["PYTHONNOUSERSITE"] = "1";
        s.EnvironmentVariables["PYTHONUTF8"] = "1";
        s.EnvironmentVariables["HF_HUB_OFFLINE"] = "1";
        s.EnvironmentVariables["OLLAMA_NO_CLOUD"] = "1";
        s.EnvironmentVariables["PSExecutionPolicyPreference"] = "RemoteSigned";
    }

    static string Q(string s) { return "\"" + s + "\""; }

    void InstallPython(Item it, CancellationToken stop)
    {
        GetAll(it, stop);
        it.Total = 0; it.Note = "Unpacking…";
        string temp = At("Runtime/unpacking"), to = At("Runtime/python");
        if (Directory.Exists(temp)) Directory.Delete(temp, true);       // Left over from a stopped run of ours.
        Directory.CreateDirectory(temp);
        Tool(Path.Combine(Environment.SystemDirectory, "tar.exe"), "-xf " + Q(At(it.Files[0].Path)) + " -C " + Q(temp), stop);
        if (!File.Exists(Path.Combine(temp, @"python\python.exe"))) throw new Trouble("The Python download has an unexpected layout.");
        if (Directory.Exists(to)) Directory.Move(to, to + "-old-" + DateTime.Now.ToString("yyyyMMddHHmmss"));
        Settle(() => Directory.Move(Path.Combine(temp, "python"), to));
        Directory.Delete(temp, true);
        TryDelete(At(it.Files[0].Path));
    }

    /// Virus scanners can hold new files for a moment.
    static void Settle(Action move)
    {
        for (int i = 0; ; i++)
            try { move(); return; }
            catch (IOException) { if (i > 20) throw; Thread.Sleep(500); }
            catch (UnauthorizedAccessException) { if (i > 20) throw; Thread.Sleep(500); }
    }

    void Packages(Item it, CancellationToken stop)
    {
        string py = Python(), list = At("Downloads/packages.txt");
        Directory.CreateDirectory(At("Downloads"));
        foreach (var env in new[] { new { Name = ".lite", Specs = it.Lite, Test = "import tkinter,numpy,PIL.ImageTk" }, new { Name = ".aime-speech", Specs = it.Speech, Test = "import numpy,onnx_asr,onnxruntime,sounddevice" } })
        {
            string venv = At("AI.Me/" + env.Name), inside = venv + @"\Scripts\python.exe", mark = Unfinished(env.Name);
            if (!Has(env.Name, env.Specs))
            {
                it.Note = "Preparing…";
                bool there = VenvHome(env.Name) != null, redo = File.Exists(mark);
                if (there && AppOpen) throw new Trouble("Maistro is using these packages. Stop it on the Launch page, then try again.");
                if (!there) Tool(py, "-I -m venv --without-pip " + Q(venv), stop);
                File.WriteAllLines(list, env.Specs);
                File.WriteAllText(mark, "The packages here are not complete yet.");
                int n = 0;
                // Exact versions with checksums, ready-built packages only, nothing taken from this PC's pip settings.
                Tool(py, "-m pip --isolated --disable-pip-version-check --no-input --no-cache-dir --python " + Q(inside) + " install " + (redo ? "--force-reinstall " : "") + "--no-deps --require-hashes --only-binary :all: -r " + Q(list), stop,
                     s => { if (s.StartsWith("Collecting ")) it.Note = "Package " + ++n + " of " + env.Specs.Length + "…"; else if (s.StartsWith("Installing ")) it.Note = "Unpacking packages…"; });
            }
            it.Note = "Checking…";
            try { Tool(inside, "-I -c " + Q(env.Test), stop); }
            catch (Trouble) { File.WriteAllText(mark, "A package here did not work."); throw; }       // The next try fetches them again.
            File.Delete(mark);
        }
        TryDelete(list);
    }

    // ------------------------------------------------------------ Ollama

    public static bool Open(int port)
    {
        using (var c = new TcpClient())
            try { var t = c.ConnectAsync(IPAddress.Loopback, port); return t.Wait(400) && c.Connected; }
            catch (AggregateException) { return false; }
    }

    public const string AppEvent = "PridefallAImePhase1";
    /// Whether AI.Me is running, from any folder.
    public static bool AppOpen
    {
        get
        {
            EventWaitHandle h;
            try { if (!EventWaitHandle.TryOpenExisting(AppEvent, out h)) return false; } catch (UnauthorizedAccessException) { return true; }
            h.Dispose(); return true;
        }
    }

    /// Start a server for Models\Ollama of this folder.
    Process Private(int port)
    {
        string exe = OllamaExe();
        if (exe == null) throw new Trouble("Ollama is not installed.");
        Directory.CreateDirectory(At("Models/Ollama/manifests"));
        var s = new ProcessStartInfo(exe, "serve") { UseShellExecute = false, CreateNoWindow = true };
        s.EnvironmentVariables["OLLAMA_HOST"] = "127.0.0.1:" + port;
        s.EnvironmentVariables["OLLAMA_MODELS"] = At("Models/Ollama");
        s.EnvironmentVariables["OLLAMA_NO_CLOUD"] = "1";
        s.EnvironmentVariables["OLLAMA_NOPRUNE"] = "1";
        s.EnvironmentVariables["OLLAMA_MAX_LOADED_MODELS"] = "1";
        s.EnvironmentVariables["OLLAMA_ORIGINS"] = "http://127.0.0.1";
        var p = Process.Start(s); Job.Add(p);
        return p;
    }

    static void Await(int port, Process started, CancellationToken stop)
    {
        for (int i = 0; i < 120; i++)
        {
            if (Open(port)) return;
            if (started != null && started.HasExited) break;
            if (stop.WaitHandle.WaitOne(500)) throw new Stop();
        }
        throw new Trouble("Ollama did not start. Restart the PC and try again.");
    }

    /// Make sure a model server answers. The usual one is Ollama itself; the other serves Models\Ollama.
    public int Serve(bool own, CancellationToken stop)
    {
        int port = own ? 11439 : 11434;
        if (Open(port)) return port;
        string exe = OllamaExe();
        if (exe == null) throw new Trouble("Ollama is not installed.");
        string tray = Path.Combine(Path.GetDirectoryName(exe), "ollama app.exe");
        Process started = null;
        if (!own && File.Exists(tray)) Process.Start(new ProcessStartInfo(tray) { UseShellExecute = true });
        else
        {
            if (own) extra = started = Private(port);
            else started = Process.Start(new ProcessStartInfo(exe, "serve") { UseShellExecute = false, CreateNoWindow = true });
        }
        Await(port, started, stop);
        return port;
    }

    public bool OwnsExtra { get { try { return extra != null && !extra.HasExited; } catch (InvalidOperationException) { return false; } } }
    public void StopExtra()
    {
        var p = extra; extra = null;
        if (p != null) KillTree(p);      // Ollama's helper processes go with it.
    }

    void Pull(Item it, CancellationToken stop)
    {
        for (int tries = 1; ; tries++)
            try { PullOnce(it, stop); return; }
            catch (Exception e)
            {
                if (stop.IsCancellationRequested) throw new Stop();
                if (e is Trouble || tries >= 5) throw;
                Say(it.Name + ": " + e.Message + " Trying again.");
                if (stop.WaitHandle.WaitOne(4000 * tries)) throw new Stop();
            }
    }

    void PullOnce(Item it, CancellationToken stop)
    {
        it.Note = "Starting Ollama…";
        if (it.Own && !OwnsExtra && Open(11439))
        {
            // Somebody else's server answers there, and it may belong to another folder. Use one that is surely ours.
            var free = new TcpListener(IPAddress.Loopback, 0); free.Start(); int other = ((IPEndPoint)free.LocalEndpoint).Port; free.Stop();
            var server = Private(other);
            try { Await(other, server, stop); PullFrom(other, it, stop); } finally { KillTree(server); }
        }
        else PullFrom(Serve(it.Own, stop), it, stop);
    }

    void PullFrom(int port, Item it, CancellationToken stop)
    {
        var ask = Ask("http://127.0.0.1:" + port + "/api/pull");
        ask.Method = "POST"; ask.ContentType = "application/json"; ask.Proxy = null;
        ask.Timeout = 120000; ask.ReadWriteTimeout = 900000;        // Checking a large file is silent for minutes.
        var js = new JavaScriptSerializer();
        using (stop.Register(ask.Abort))
        {
            using (var w = new StreamWriter(ask.GetRequestStream())) w.Write(js.Serialize(new { model = it.Tag, stream = true }));
            var done = new Dictionary<string, long>();
            bool success = false;
            using (var answer = ask.GetResponse())
            using (var r = new StreamReader(answer.GetResponseStream(), Encoding.UTF8))
            {
                string line;
                while ((line = r.ReadLine()) != null)
                {
                    if (line.Trim().Length == 0) continue;
                    var d = (Dictionary<string, object>)js.DeserializeObject(line);
                    if (d.ContainsKey("error"))
                    {
                        string why = Str(d, "error");
                        if (why.IndexOf("newer version", StringComparison.OrdinalIgnoreCase) < 0) throw new IOException("Ollama: " + why);
                        Find("ollama").Renew = true;
                        throw new Trouble("This model needs a newer Ollama. Choose Update beside Ollama, then try again.");
                    }
                    string status = Str(d, "status"), digest = Str(d, "digest");
                    if (d.ContainsKey("completed") && digest != "") { done[digest] = Convert.ToInt64(d["completed"]); it.Total = it.Bytes; it.Done = Math.Min(it.Bytes, done.Values.Sum()); it.Got = Math.Max(it.Got, it.Done); it.Note = ""; }
                    else if (status.StartsWith("verifying")) it.Note = "Checking…";
                    if (status == "success") success = true;
                }
            }
            if (!success) throw new IOException("Ollama stopped before the model was complete.");
        }
    }

    // ------------------------------------------------------------ source projects

    static readonly Regex Reserved = new Regex(@"^(con|prn|aux|nul|com\d|lpt\d)(\.|$)", RegexOptions.IgnoreCase);

    void Project(Item it, CancellationToken stop)
    {
        string to = At(it.Folder), temp = to + ".unpacking", zipfile = At("Downloads/" + it.Name.Replace('/', '_') + ".zip");
        Directory.CreateDirectory(At("Downloads"));
        for (int tries = 1; ; tries++)
        {
            it.Done = 0;
            try
            {
                var ask = Ask("https://codeload.github.com/" + it.Name + "/zip/" + it.Commit);
                using (stop.Register(ask.Abort))
                using (var answer = ask.GetResponse())
                using (var body = answer.GetResponseStream())
                using (var file = new FileStream(zipfile, FileMode.Create, FileAccess.ReadWrite))
                {
                    var buffer = new byte[1 << 17]; int n;
                    while ((n = body.Read(buffer, 0, buffer.Length)) > 0) { file.Write(buffer, 0, n); it.Done += n; it.Note = Size.Text(it.Done) + " downloaded"; }
                }
                using (var zip = ZipFile.OpenRead(zipfile)) if (zip.Entries.Count == 0) throw new IOException("Empty download.");
                break;
            }
            catch (Exception e)
            {
                if (stop.IsCancellationRequested) { TryDelete(zipfile); throw new Stop(); }
                var web = e as WebException; var r = web == null ? null : web.Response as HttpWebResponse;
                if (r != null && r.StatusCode == HttpStatusCode.NotFound || tries >= 5) { TryDelete(zipfile); throw; }
                if (stop.WaitHandle.WaitOne(3000 * tries * tries)) throw new Stop();       // GitHub asks for a pause after many downloads.
            }
        }
        it.Note = "Unpacking…";
        if (Directory.Exists(Long(temp))) Directory.Delete(Long(temp), true);
        int skipped = 0;
        string inside = Path.GetFullPath(temp) + "\\";
        using (var zip = ZipFile.OpenRead(zipfile))
            foreach (var e in zip.Entries)
            {
                if (stop.IsCancellationRequested) throw new Stop();
                int cut = e.FullName.IndexOf('/');
                string name = cut < 0 ? "" : e.FullName.Substring(cut + 1);
                if (name.Length == 0) continue;
                var parts = name.TrimEnd('/').Split('/');
                // Names Windows cannot store, and anything that points outside the folder.
                if (parts.Any(p => p.Length == 0 || p == "." || p == ".." || p.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0 || p.EndsWith(" ") || p.EndsWith(".") || Reserved.IsMatch(p))) { skipped++; continue; }
                string path = inside + string.Join("\\", parts);
                if (e.Name.Length == 0) { Directory.CreateDirectory(Long(path)); continue; }
                Directory.CreateDirectory(Long(Path.GetDirectoryName(path)));
                if (File.Exists(Long(path))) { skipped++; continue; }        // Two names that differ only in capitals.
                using (var s = e.Open()) using (var o = new FileStream(Long(path), FileMode.CreateNew)) s.CopyTo(o);
            }
        File.WriteAllText(Long(inside + "MAISTRO-SOURCE.txt"), "Downloaded from https://github.com/" + it.Name + "\r\nVersion " + it.Commit + "\r\n" + (skipped > 0 ? skipped + " files have names that Windows cannot store and were left out.\r\n" : ""));
        if (Directory.Exists(to) && !Directory.EnumerateFileSystemEntries(to).Any()) Directory.Delete(to);
        Settle(() => Directory.Move(Long(temp), Long(to)));
        TryDelete(zipfile);
        if (skipped > 0) Say(it.Name + ": " + skipped + " files have names that Windows cannot store and were left out");
    }

    // ------------------------------------------------------------ checking

    /// Ask for the first bytes of every download without keeping anything. Shows that each one starts and has the right size.
    public int Try(IEnumerable<Item> list, Action<string> say)
    {
        int bad = 0;
        foreach (var it in list)
        {
            if (it.Gone || it.Kind == "payload" || it.Kind == "packages") continue;
            var links = new List<FileSpec>(it.Files);
            if (it.Repo) links.Add(new FileSpec { Path = it.Name, Url = "https://codeload.github.com/" + it.Name + "/zip/" + it.Commit, Size = -1 });
            if (it.Kind == "ollama") links.Add(new FileSpec { Path = it.Tag, Url = "https://registry.ollama.ai/v2/library/" + it.Tag.Replace(":", "/manifests/"), Size = -1 });
            var wrong = new List<string>();
            Parallel.ForEach(links, new ParallelOptions { MaxDegreeOfParallelism = 12 }, f =>
            {
                for (int tries = 1; ; tries++)
                    try
                    {
                        var ask = Ask(f.Url);
                        if (f.Size > 0) ask.AddRange(0L, Math.Min(f.Size, 65536L) - 1);
                        using (var a = (HttpWebResponse)ask.GetResponse()) using (var s = a.GetResponseStream())
                        {
                            var b = new byte[4096]; int n = s.Read(b, 0, b.Length);
                            string range = a.Headers["Content-Range"] ?? "";
                            long size = range.Contains("/") ? long.Parse(range.Substring(range.LastIndexOf('/') + 1)) : a.ContentLength;
                            if (n == 0 && f.Size != 0) throw new Trouble("nothing arrived");
                            if (f.Size >= 0 && size != f.Size) throw new Trouble("size is " + size + ", expected " + f.Size);
                            ask.Abort();
                        }
                        return;
                    }
                    catch (Exception e) { if (tries < 3 && !(e is Trouble)) { Thread.Sleep(1500 * tries); continue; } lock (wrong) wrong.Add(f.Path + ": " + e.Message); return; }
            });
            if (wrong.Count > 0) bad++;
            if (wrong.Count > 0 || !it.Repo) say((wrong.Count == 0 ? "starts   " : "PROBLEM  ") + it.Id + ", " + links.Count + (links.Count == 1 ? " download" : " downloads") + string.Concat(wrong.Take(5).Select(w => "\r\n         " + w)));
        }
        return bad;
    }

    /// Read every file of an item again and compare checksums. Returns a sentence.
    string Verify(Item it, CancellationToken stop)
    {
        var bad = new List<FileSpec>();
        it.Total = it.Files.Sum(f => f.Size); it.Done = 0;
        try
        {
            foreach (var f in it.Files)
            {
                if (!Same(At(f.Path), f.Size)) { bad.Add(f); it.Done += f.Size; continue; }
                if (!Right(f, it, stop, true)) bad.Add(f);
            }
        }
        finally { it.Done = it.Total = 0; }
        lock (it.Damaged) { it.Damaged.Clear(); it.Damaged.AddRange(bad); }
        if (bad.Count == 0) return it.Files.Count + " files checked. All are correct.";
        Say(it.Name + ": damaged or missing: " + string.Join(", ", bad.Select(f => f.Path)));
        return bad.Count + " of " + it.Files.Count + " files are damaged or missing.";
    }
}
