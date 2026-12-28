// The control panel window: Launch, Install, Source library, Activity.
using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Data;
using System.Windows.Markup;
using System.Windows.Media;
using System.Windows.Threading;

[assembly: AssemblyTitle("Maistro Control Panel")]
[assembly: AssemblyProduct("Maistro and AI.Me")]
[assembly: System.Runtime.Versioning.TargetFramework(".NETFramework,Version=v4.8", FrameworkDisplayName = ".NET Framework 4.8")]

abstract class Row : INotifyPropertyChanged
{
    public event PropertyChangedEventHandler PropertyChanged;
    static Brush B(string c) { var b = (Brush)new BrushConverter().ConvertFromString(c); b.Freeze(); return b; }
    protected static readonly Brush Good = B("#74efd1"), Calm = B("#a4bcc7"), Warn = B("#ffd890");
    readonly Dictionary<string, object> now = new Dictionary<string, object>();
    protected void Set(string key, object value)
    {
        object old;
        if (now.TryGetValue(key, out old) && Equals(old, value)) return;
        now[key] = value;
        if (PropertyChanged != null) PropertyChanged(this, new PropertyChangedEventArgs(key));
    }
    object Get(string key) { object v; now.TryGetValue(key, out v); return v; }
    static Visibility See(object text) { return string.IsNullOrEmpty(text as string) ? Visibility.Collapsed : Visibility.Visible; }
    void Both(string key, string text) { Set(key + "Text", text); Set(key + "Visible", See(text)); Set(key + "Name", text + ", " + Name); }

    public string Name { get; protected set; }
    public string Blurb { get; protected set; }
    public string Group { get; protected set; }
    public string SizeText { get { return (string)Get("SizeText") ?? ""; } }
    public string Status { get { return (string)Get("Status"); } }
    public Brush StatusColor { get { return (Brush)Get("StatusColor") ?? Calm; } }
    public double Fraction { get { return (double)(Get("Fraction") ?? 0.0); } }
    public Visibility BarVisible { get { return (Visibility)(Get("BarVisible") ?? Visibility.Collapsed); } }
    public string MainText { get { return (string)Get("MainText"); } }
    public string MainName { get { return (string)Get("MainName"); } }
    public Visibility MainVisible { get { return (Visibility)(Get("MainVisible") ?? Visibility.Collapsed); } }
    public string ExtraText { get { return (string)Get("ExtraText"); } }
    public string ExtraName { get { return (string)Get("ExtraName"); } }
    public Visibility ExtraVisible { get { return (Visibility)(Get("ExtraVisible") ?? Visibility.Collapsed); } }
    public string PageText { get { return (string)Get("PageText"); } }
    public string PageName { get { return (string)Get("PageName"); } }
    public string PageTip { get; protected set; }
    public Visibility PageVisible { get { return (Visibility)(Get("PageVisible") ?? Visibility.Collapsed); } }

    protected void Show(string status, Brush color, string main, string extra = "", string page = "", double fraction = -1)
    {
        Set("Status", status); Set("StatusColor", color);
        Both("Main", main); Both("Extra", extra); Both("Page", page);
        Set("BarVisible", fraction < 0 ? Visibility.Collapsed : Visibility.Visible); Set("Fraction", Math.Max(0, fraction));
    }
    public abstract void Refresh();
    public abstract void Click(string which);
}

class ItemRow : Row
{
    public readonly Item It; readonly Engine engine; readonly Panel panel;
    public ItemRow(Item it, Engine e, Panel p)
    {
        It = it; engine = e; panel = p; Name = it.Name; Group = it.Group;
        Blurb = it.Repo ? it.Area + (it.Short ? ", shortlisted for Maistro" : "") + ". " + it.Blurb : it.Blurb;
        PageTip = (it.Licence.Length > 0 ? "Licence: " + it.Licence + "\n" : "") + it.Page;
        Refresh();
    }
    public override void Refresh()
    {
        string page = It.Page.Length > 0 ? "Page" : "", folder = It.Kind == "files" || It.Kind == "repo" || It.Kind == "payload" ? "Folder" : "";
        Set("SizeText", It.Kind == "payload" || It.Bytes == 0 ? "" : "   " + (It.Repo ? "about " : "") + Size.Text(It.Bytes));
        long done = Interlocked.Read(ref It.Done), total = It.Total;
        switch (It.State)
        {
            case State.Installed:
                int hurt = It.Damaged.Count;
                Show(It.Found.Length > 0 ? It.Found : hurt > 0 ? hurt + (hurt == 1 ? " file is damaged" : " files are damaged") : It.Renew ? "A newer version is needed" : It.Kind == "payload" && panel.Old ? "An update is ready" : "Installed", hurt > 0 || It.Renew ? Warn : Good,
                    It.Kind == "files" && !It.Loose ? "Check files" : It.Kind == "payload" ? (panel.Old ? "Update" : "Repair") : It.Renew ? "Update" : "", hurt > 0 ? "Fetch damaged files" : folder, page); break;
            case State.Partial: if (It.Kind == "payload" && panel.Old) { Show("An update is ready", Warn, "Update", folder, page); break; }
                Show(It.Damaged.Count > 0 ? It.Found : It.Kind == "files" ? "Partly here, " + Size.Text(Math.Max(1, It.Have)) + " of " + Size.Text(It.Bytes) : "Some files are missing", Warn, "Finish", folder, page); break;
            case State.Queued: Show("Waiting", Calm, "Remove", "", page); break;
            case State.Working:
                bool bytes = total > 0 && It.Note.Length == 0;
                Show(bytes ? (It.Check ? "Checking " : "") + Size.Text(Math.Max(1, done)) + " of " + Size.Text(total) : It.Note.Length > 0 ? It.Note : "Working…", Good, "Stop", "", page, bytes ? Math.Min(1, (double)done / total) : -1); break;
            case State.Failed: Show(It.Note, Warn, "Try again", "", page); break;
            case State.Gone: Show("No longer on GitHub. It cannot be downloaded.", Warn, "", "", ""); break;
            case State.Unknown: Show("Looking…", Calm, "", "", page); break;
            default: Show("Not installed", Calm, "Install", "", page); break;
        }
    }
    public override void Click(string which)
    {
        if (which == "page") Panel.Browse(It.Page);
        else if (which == "extra")
        {
            if (It.Damaged.Count > 0 && It.State == State.Installed) panel.Again(It);
            else if (It.Id == "maistro-live" && engine.Live() != null) panel.Folder(System.IO.Path.GetDirectoryName(engine.Live()));
            else panel.Folder(engine.At(It.Kind == "repo" ? It.Folder : It.Kind == "payload" ? (It.Prefix == "" ? "Maistro" : "AI.Me") : Common(It)));
        }
        else if (It.State == State.Queued || It.State == State.Working) engine.Cancel(It);
        else if (It.State == State.Installed && It.Renew) panel.Again(It);
        else if (It.State == State.Installed && It.Kind == "files") engine.Examine(It);
        else if (It.Kind == "payload" && panel.Old && (It.State == State.Installed || It.State == State.Partial)) panel.UpdateFiles();
        else if (It.State == State.Installed && It.Kind == "payload") panel.Repair(It);
        else if (It.Damaged.Count > 0) panel.Again(It);
        else panel.Install(new[] { It }, false);
        Refresh();
    }
    /// The deepest folder that holds all of its files.
    static string Common(Item it)
    {
        string dir = System.IO.Path.GetDirectoryName(it.Files[0].Path.Replace('/', '\\'));
        while (dir.Length > 0 && !it.Files.All(f => f.Path.Replace('/', '\\').StartsWith(dir + "\\"))) dir = System.IO.Path.GetDirectoryName(dir) ?? "";
        return dir;
    }
}

class LaunchRow : Row
{
    readonly Panel panel; readonly string[] need; readonly Func<bool> running; readonly Action start, stop; readonly string verb, on;
    public volatile string Message = "";
    public volatile bool Busy, Bad;
    public LaunchRow(Panel p, string name, string blurb, string verb, string[] need, Action start, Func<bool> running = null, string on = "Running", Action stop = null)
    {
        panel = p; Name = name; Blurb = blurb; this.verb = verb; this.need = need; this.start = start; this.stop = stop; this.running = running; this.on = on;
        Refresh();
    }
    List<Item> Missing { get { return need.Select(n => panel.Engine.Find(n)).Where(i => !i.Ready).ToList(); } }
    public override void Refresh()
    {
        var miss = Missing;
        if (miss.Count > 0)
        {
            bool coming = miss.All(i => i.State == State.Queued || i.State == State.Working), unknown = miss.Any(i => i.State == State.Unknown);
            Show(unknown ? "Looking…" : coming ? "Being installed" : "Needs " + string.Join(" and ", miss.Select(i => i.Name)), Calm, unknown || coming ? "" : "Install");
            return;
        }
        bool up = running != null && running();
        Show(Message.Length > 0 ? Message : up ? on : running != null ? "Not running" : "Ready", Bad ? Warn : up || Message.Length > 0 ? Good : Calm, Busy ? "" : up ? (stop != null ? "Stop" : "") : verb);
    }
    public override void Click(string which)
    {
        var miss = Missing;
        if (miss.Count > 0) { panel.Install(miss, false); return; }
        bool up = running != null && running();
        Run(up ? stop : start, up ? "Stopping…" : "Starting…");
    }
    /// Do slow work away from the window and show how it went.
    public void Run(Action what, string saying)
    {
        if (what == null || Busy) return;
        Busy = true; Bad = false; Message = saying; Refresh();
        Task.Run(() =>
        {
            try { what(); if (Message == saying) Message = ""; }
            catch (Exception e) { Bad = true; Message = e.Message; panel.Engine.Say(Name + ": " + e.Message); }
            finally { Busy = false; }
        });
    }
}

class Panel
{
    const string AppEvent = Engine.AppEvent;
    public readonly Engine Engine;
    public readonly Window W;
    readonly List<ItemRow> itemRows, libraryRows;
    readonly List<LaunchRow> launchRows = new List<LaunchRow>();
    LaunchRow maistro, skydive;
    volatile bool appUp, ollamaUp, extraUp, liveUp, closed, starting;
    readonly object launching = new object();
    volatile string startMessage = "";
    bool fresh, busyBefore;
    public volatile bool Old;           // The app files are older than this program.
    readonly Updates updates;
    bool welcomed; int logSeen = -1;
    double speed; long lastDone; Item lastItem; DateTime lastTime = DateTime.UtcNow;

    T Get<T>(string name) where T : class { return (T)W.FindName(name); }

    public Panel(Engine e)
    {
        Engine = e; fresh = !Engine.HasApp(e.Root); Old = e.Outdated; updates = new Updates(e, App.Me);
        using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream("ui.xaml")) W = (Window)XamlReader.Load(s);
        W.Icon = Icon();
        // Never larger than the screen. A window that is would hide its own title bar.
        var room = SystemParameters.WorkArea;
        W.MinWidth = Math.Min(W.MinWidth, room.Width); W.MinHeight = Math.Min(W.MinHeight, room.Height);
        W.Width = Math.Min(W.Width, room.Width); W.Height = Math.Min(W.Height, room.Height);
        itemRows = e.Items.Select(i => new ItemRow(i, e, this)).ToList();
        libraryRows = e.Library.Select(i => new ItemRow(i, e, this)).OrderBy(r => r.It.Short ? 0 : 1).ThenBy(r => r.Name, StringComparer.OrdinalIgnoreCase).ToList();
        MakeLaunchers();
        var view = new ListCollectionView(itemRows); view.GroupDescriptions.Add(new PropertyGroupDescription("Group"));
        Get<ListBox>("items").ItemsSource = view;
        var books = new ListCollectionView(libraryRows);
        Get<ListBox>("library").ItemsSource = books;
        Get<ListBox>("launchers").ItemsSource = launchRows;
        foreach (var l in new[] { "items", "library", "launchers" })
            Get<ListBox>(l).AddHandler(System.Windows.Controls.Primitives.ButtonBase.ClickEvent, new RoutedEventHandler((o, a) =>
            {
                var b = a.OriginalSource as Button; var row = b == null ? null : b.DataContext as Row;
                if (row != null) Try(() => row.Click((string)b.Tag));
            }));
        var search = Get<TextBox>("search");
        search.TextChanged += (o, a) =>
        {
            Get<TextBlock>("searchHint").Visibility = search.Text.Length > 0 ? Visibility.Collapsed : Visibility.Visible;
            var words = search.Text.Split(new[] { ' ' }, StringSplitOptions.RemoveEmptyEntries);
            books.Filter = x => { var r = (ItemRow)x; string all = r.Name + " " + r.Blurb; return words.All(q => all.IndexOf(q, StringComparison.OrdinalIgnoreCase) >= 0); };
        };
        foreach (var t in new[] { "Launch", "Install", "Library", "Log" }) { string name = t; Get<RadioButton>("tab" + t).Checked += (o, a) => Page(name); }
        On("startAll", StartAll); On("stopAll", StopAll);
        On("installCore", () => Install(e.Items.Where(i => i.Core), false));
        On("installAll", () => Install(e.Items.Concat(e.Library), true));
        On("installShort", () => Install(e.Library.Where(i => i.Short), false));
        On("installLibrary", () => Install(e.Library, false));
        On("cancel", () => e.Cancel(null));
        On("openFolder", () => Folder(e.Root)); On("changeFolder", ChangeFolder);
        On("update", UpdateClick);
        On("copyLog", () => Clipboard.SetText(Engine.Log() + " "));
        Page(fresh ? "Install" : "Launch"); Get<RadioButton>(fresh ? "tabInstall" : "tabLaunch").IsChecked = true;
        W.Closing += Closing;
        W.Closed += (o, a) => closed = true;
        var timer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(400) };
        timer.Tick += (o, a) => Refresh();
        timer.Start();
        Task.Run(() => { Engine.DetectAll(); });
        Task.Run(() => { Updates.Tidy(App.Me); if (Updates.Linked) updates.Check(); });
        new Thread(Watch) { IsBackground = true }.Start();
        Refresh();
    }

    static ImageSource Icon()
    {
        // The Maistro sphere, drawn here so that there is no picture file to carry.
        var d = new DrawingGroup();
        using (var c = d.Open())
        {
            c.DrawRoundedRectangle(new SolidColorBrush(Color.FromRgb(13, 25, 33)), null, new Rect(0, 0, 64, 64), 14, 14);
            c.DrawEllipse(new RadialGradientBrush(Color.FromRgb(194, 255, 230), Color.FromRgb(12, 120, 96)) { GradientOrigin = new Point(.35, .3) }, null, new Point(32, 32), 21, 21);
        }
        var v = new DrawingVisual(); using (var c = v.RenderOpen()) c.DrawDrawing(d);
        var b = new System.Windows.Media.Imaging.RenderTargetBitmap(64, 64, 96, 96, PixelFormats.Pbgra32); b.Render(v); b.Freeze();
        return b;
    }

    void On(string name, Action act) { Get<Button>(name).Click += (o, a) => Try(act); }
    void Try(Action act) { try { act(); } catch (Exception e) { Engine.Say(e.ToString()); Tell(e.Message); } }
    void Tell(string text) { MessageBox.Show(W, text, "Maistro Control Panel", MessageBoxButton.OK, MessageBoxImage.Information); }
    bool Sure(string text) { return MessageBox.Show(W, text, "Maistro Control Panel", MessageBoxButton.OKCancel, MessageBoxImage.Question) == MessageBoxResult.OK; }
    public static void Browse(string url) { if (url.StartsWith("https://")) Process.Start(new ProcessStartInfo(url) { UseShellExecute = true }); }
    public void Folder(string path)
    {
        while (path.Length > 3 && !Directory.Exists(path)) path = System.IO.Path.GetDirectoryName(path);
        Process.Start(new ProcessStartInfo("explorer.exe", "\"" + path + "\"") { UseShellExecute = false });
    }

    public void Page(string name)
    {
        foreach (var p in new[] { "Launch", "Install", "Library", "Log" }) Get<DockPanel>("page" + p).Visibility = p == name ? Visibility.Visible : Visibility.Collapsed;
        logSeen = -1;
    }

    // ------------------------------------------------------------ installing

    public void Install(IEnumerable<Item> wanted, bool everything)
    {
        string bad = Engine.Unusable(Engine.Root);
        if (bad != null) { Tell(bad); return; }
        var plan = Engine.Plan(wanted);
        if (plan.Count == 0) { Tell("All of this is already installed."); return; }
        string full = Engine.Space(plan);
        if (full != null) { Tell(full + "\n\nChoose another folder at the bottom left, or install fewer parts one by one."); return; }
        if (everything && !Sure("This downloads " + Size.Text(Engine.Need(plan)) + " to " + Engine.Root + ". That can take many hours. You can stop at any time and continue later.\n\n" +
            "Some models have their own licence, for example for personal use only. The Page button beside each one shows it.\n\nDownload the complete suite?")) return;
        Engine.Enqueue(plan);
    }

    /// Fetch damaged files, or a newer version of a program, for something that is installed.
    public void Again(Item it)
    {
        int n = it.Damaged.Count;
        string full = Engine.Space(new[] { it });
        if (full != null) { Tell(full); return; }
        if (n > 0 && !Sure("Fetch " + (n == 1 ? "1 file" : n + " files") + " of " + it.Name + " again, " + Size.Text(Engine.Need(new[] { it })) + "?\n\nThe present ones stay until the new ones have arrived. Then they move to the Backups folder. Delete them there when you no longer need them.")) return;
        Engine.Again(it);
    }

    public void Repair(Item it)
    {
        string no = Engine.NoRepair();
        if (no != null) { Tell(no); return; }
        if (appUp) { Tell("Stop Maistro on the Launch page first."); return; }
        if (!Sure("Put back the files of " + it.Name + " as they came with this installer?\n\nFiles that were changed are copied to the Backups folder first. Settings, memory and the portrait are not touched.")) return;
        int n = Engine.Unpack(it, true);
        Engine.Detect(it);
        Tell(n == 0 ? "All files are already as delivered." : n + " files were put back. The earlier versions are in the Backups folder.");
    }

    void UpdateClick()
    {
        if (updates.Busy) return;
        if (!updates.Ready) { Task.Run(() => updates.Check()); return; }
        if (Engine.Workshop) { Browse(updates.Page); return; }        // This is where updates are made.
        if (Engine.Busy) { Tell("Wait for the downloads, or stop them, before you update."); return; }
        if (!Sure("Update to version " + updates.Latest + " from GitHub?\n\nThe control panel restarts, and the app files are updated after that. Models, settings and memory stay as they are." + (Engine.OwnsExtra ? " Open chats with the additional models will stop." : ""))) return;
        Task.Run(() =>
        {
            try { updates.Install(); Engine.StopExtra(); W.Dispatcher.BeginInvoke((Action)(() => Application.Current.Shutdown())); }
            catch (Exception e) { updates.Message = e.Message; Engine.Say("Update: " + e); }
        });
    }

    /// Bring AI.Me and the Maistro pages to the version inside this program.
    public void UpdateFiles()
    {
        if (!Sure("Update AI.Me and Maistro to version " + Build.Version + "?" + (appUp ? "\n\nMaistro is open and will be closed first." : "") + "\n\nFiles that change are copied to the Backups folder. Settings, memory, models and the portrait stay as they are.")) return;
        startMessage = "Updating the app files…";
        Task.Run(() =>
        {
            try
            {
                StopApp(); int n = 0;
                foreach (var i in Engine.Items.Where(i => i.Kind == "payload").Reverse()) n += Engine.Unpack(i, true);       // AI.Me last: it carries the version.
                Old = Engine.Outdated;
                foreach (var i in Engine.Items) Engine.Detect(i);
                // The copy in the app folder is what the Start menu and AI.Me's own menu open.
                try { App.Copy(Engine.Root); } catch (Exception e) { Engine.Say("The control panel in the app folder was not updated: " + e.Message); }
                var packs = Engine.Find("packages");
                if (packs.State != State.Installed) Engine.Enqueue(Engine.Plan(new[] { packs }));        // This version needs other ones.
                startMessage = "Updated to version " + Build.Version + ". " + n + " files changed. The earlier ones are in the Backups folder.";
            }
            catch (Exception e) { startMessage = "The update stopped: " + e.Message; Engine.Say(e.ToString()); }
        });
    }

    void ChangeFolder()
    {
        if (Engine.Busy) { Tell("Stop the downloads before you change the folder."); return; }
        using (var d = new System.Windows.Forms.FolderBrowserDialog { Description = "Choose where Maistro, its models and downloads go. An existing Maistro folder is recognised.", SelectedPath = Engine.Root })
        {
            if (d.ShowDialog() != System.Windows.Forms.DialogResult.OK) return;
            string path = System.IO.Path.GetFullPath(d.SelectedPath);
            // Never spread files over a folder that is used for something else.
            if (!Engine.HasApp(path) && (path.Length < 4 || Directory.EnumerateFileSystemEntries(path).Any()) && !File.Exists(System.IO.Path.Combine(path, "maistro-setup.log"))) path = System.IO.Path.Combine(path, "Maistro");
            string bad = Engine.Unusable(path);
            if (bad != null) { Tell(bad); return; }
            Engine.StopExtra();        // It serves the models of the folder that is being left.
            Engine.Root = path; App.Remember(path); Old = Engine.Outdated; fresh = !Engine.HasApp(path); welcomed = false;
            foreach (var i in Engine.Items.Concat(Engine.Library)) { i.State = State.Unknown; i.Found = ""; i.Got = 0; lock (i.Damaged) i.Damaged.Clear(); }
            Task.Run(() => Engine.DetectAll());
        }
    }

    // ------------------------------------------------------------ launching

    static bool Signal(string name)
    {
        EventWaitHandle h;
        if (!EventWaitHandle.TryOpenExisting(name, out h)) return false;
        using (h) h.Set();
        return true;
    }
    static bool Exists(string name)
    {
        EventWaitHandle h;
        try { if (!EventWaitHandle.TryOpenExisting(name, out h)) return false; } catch (UnauthorizedAccessException) { return true; }
        h.Dispose(); return true;
    }

    void Watch()
    {
        while (!closed)
        {
            appUp = Exists(AppEvent); ollamaUp = Engine.Open(11434); extraUp = Engine.Open(11439); liveUp = Engine.Open(8787);
            Thread.Sleep(1500);
        }
    }

    ProcessStartInfo AppCommand(string exe, string args)
    {
        var s = new ProcessStartInfo(Engine.At("AI.Me/.lite/Scripts/" + exe), args) { WorkingDirectory = Engine.At("AI.Me"), UseShellExecute = false };
        Engine.Quiet(s);
        return s;
    }

    void StartApp(string option)
    {
        Process.Start(AppCommand("pythonw.exe", "-B -X utf8 AimeePhotoTest\\standalone.py " + option)).Dispose();
        // An open session is replaced, which can take a while.
        for (int i = 0; i < 60; i++) { Thread.Sleep(500); if (i > 5 && Exists(AppEvent)) { appUp = true; return; } }
        throw new Trouble("It did not start. Use “AI.Me with a console” to see why.");
    }

    void OpenSkydive()
    {
        lock (launching)        // A second click waits here, finds Maistro open and only signals it.
        {
            if (Signal(AppEvent + ".Skydive")) return;
            if (Exists(AppEvent)) throw new Trouble("The open AI.Me was started before this update. Stop it once, then open Skydive again.");
            StartApp("--skydive");
        }
    }

    void OpenLive()
    {
        string exe = Engine.Live();
        if (exe == null) throw new Trouble("Maistro Live is not where it was. Install it again.");
        using (Process.Start(new ProcessStartInfo(exe) { UseShellExecute = true, WorkingDirectory = System.IO.Path.GetDirectoryName(exe) })) { }
    }

    void StopApp()
    {
        Signal(AppEvent);
        for (int i = 0; i < 50 && Exists(AppEvent); i++) Thread.Sleep(400);
        appUp = Exists(AppEvent);
        if (appUp) throw new Trouble("It is still closing. Close any question it has open.");
    }

    void StartAll()
    {
        var core = Engine.Items.Where(i => i.Core).ToList();
        if (core.Any(i => !i.Ready && i.State != State.Unknown)) { Install(core, false); Get<RadioButton>("tabInstall").IsChecked = true; return; }
        if (starting) return;
        starting = true; startMessage = "Starting Ollama…";
        Task.Run(() =>
        {
            try
            {
                Engine.Serve(false, CancellationToken.None);
                // Before Skydive, so that its window does not come up over Skydive. A problem with it does not hold up the rest.
                string live = "";
                if (!Engine.Open(8787)) try { startMessage = "Opening Maistro Live…"; OpenLive(); } catch (Exception e) { live = "Maistro Live did not open: " + e.Message; Engine.Say(live); }
                startMessage = "Starting Maistro. Skydive opens when everything is loaded, usually within a minute."; OpenSkydive(); Thread.Sleep(9000); startMessage = live;
            }
            catch (Exception e) { startMessage = e.Message; Engine.Say(e.ToString()); }
            finally { starting = false; }
        });
    }

    void StopAll()
    {
        startMessage = "Stopping…";
        Task.Run(() =>
        {
            try { StopApp(); Engine.StopExtra(); startMessage = "Stopped. Maistro Live stays open. Close it in its own window. Ollama stays ready in the background. Quit it from its icon beside the clock if you want the memory back."; }
            catch (Exception e) { startMessage = e.Message; }
        });
    }

    void Chat(Item it)
    {
        int port = Engine.Serve(it.Own, CancellationToken.None);
        string exe = System.IO.Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), @"Programs\Ollama\ollama.exe");
        if (!File.Exists(exe)) exe = "ollama";
        var s = new ProcessStartInfo("cmd.exe", "/s /c \"title " + it.Name + " & echo Type a message. /bye closes the chat. & \"" + exe + "\" run " + it.Tag + " || pause\"") { UseShellExecute = false };
        s.EnvironmentVariables["OLLAMA_HOST"] = "127.0.0.1:" + port;
        s.EnvironmentVariables["OLLAMA_NO_CLOUD"] = "1";
        Process.Start(s).Dispose();
    }

    void MakeLaunchers()
    {
        var app = new[] { "app", "packages" };
        launchRows.Add(maistro = new LaunchRow(this, "Maistro and AI.Me", "The chat window and the companion on your desktop.", "Start", app, () => { lock (launching) if (!Exists(AppEvent)) StartApp(""); }, () => appUp, "Running", StopApp));
        launchRows.Add(skydive = new LaunchRow(this, "Skydive", "Talk and let Maistro work in your apps. Starts Maistro if it is closed, and opens when everything is loaded.", "Open", app.Concat(new[] { "parakeet3", "ollama", "qwen3-vl-4b" }).ToArray(), OpenSkydive));
        launchRows.Add(new LaunchRow(this, "Companion only", "Just the sphere, without the chat window. An open Maistro is restarted.", "Start", app, () => { lock (launching) StartApp("--orb"); }));
        launchRows.Add(new LaunchRow(this, "Maistro Live", "Builds in Unreal and Unity projects. It opens its own window. Close it there.", "Open", new[] { "maistro-live" }, OpenLive, () => liveUp));
        launchRows.Add(new LaunchRow(this, "Ollama", "Runs the language models. Maistro needs it.", "Start", new[] { "ollama" }, () => { Engine.Serve(false, CancellationToken.None); ollamaUp = true; }, () => ollamaUp));
        launchRows.Add(new LaunchRow(this, "Extra model server", "Makes the additional Qwen and Gemma models available. Maistro starts it by itself when it needs it.", "Start", new[] { "ollama" },
            () => { Engine.Serve(true, CancellationToken.None); extraUp = true; }, () => extraUp, "Running", StopExtra));
        foreach (var i in Engine.Items.Where(i => i.Kind == "ollama"))
        {
            var it = i;
            launchRows.Add(new LaunchRow(this, "Chat with " + it.Name, "Opens a plain text chat with this model in its own window.", "Open", new[] { it.Id }, () => Chat(it)));
        }
        LaunchRow voice = null, ear = null;
        launchRows.Add(voice = new LaunchRow(this, "Voice", "Speaks a short sentence with the Zonos voice Maistro uses.", "Play", new[] { "packages", "zonos" }, () =>
        {
            voice.Message = "Making the sentence. The first time takes a little longer…";
            string wav = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "maistro-voice-" + Guid.NewGuid().ToString("N") + ".wav");
            try
            {
                Engine.Tool(Engine.At("AI.Me/.lite/Scripts/python.exe"), "-B -X utf8 check_voice.py \"" + wav + "\"", new CancellationTokenSource(180000).Token, null, null, Engine.At("AI.Me"));
                voice.Message = "Playing…";
                using (var p = new System.Media.SoundPlayer(wav)) p.PlaySync();
                voice.Message = "The voice works.";
            }
            finally { File.Delete(wav); }
        }));
        launchRows.Add(ear = new LaunchRow(this, "Speech recognition", "Lets Parakeet write down a recorded sentence. Your microphone stays off.", "Check", new[] { "packages", "parakeet3" }, () =>
        {
            ear.Message = "Loading Parakeet. This takes up to a minute…";
            string text = Engine.Tool(Engine.At("AI.Me/.aime-speech/Scripts/python.exe"), "-B -X utf8 check_speech.py", new CancellationTokenSource(240000).Token, null, null, Engine.At("AI.Me"));
            ear.Message = "It works. It heard: “" + text.Split('\n').Last().Trim() + "”";
        }));
        foreach (var x in new[] {
            new[] { "Maistro plan", "What Maistro is meant to become and where each idea comes from.", "Maistro/Start.html" },
            new[] { "Maistro project guide", "All 332 related projects with purpose and licence.", "Maistro/Library.html" },
            new[] { "Local assistants guide", "Other assistants that run on your own PC.", "Jarvis/Local.html" },
            new[] { "Downloads and tutorial videos", "The Pridefall overview page.", "Index.html" } })
        {
            string file = x[2];
            launchRows.Add(new LaunchRow(this, x[0], x[1], "Open", new[] { "maistro" }, () => Process.Start(new ProcessStartInfo(Engine.At(file)) { UseShellExecute = true })));
        }
        foreach (var x in new[] {
            new[] { "Practice window: guide", "A harmless window to try “Guide me to the New button” on.", "Phase2" }, new[] { "Practice windows: tasks", "Temporary windows for the Tasks panel.", "Phase3" },
            new[] { "Practice window: agent", "A temporary window for the Agent.", "Phase5" }, new[] { "Practice window: desktop", "A temporary window for Desktop tasks.", "Phase6" } })
        {
            string dir = x[2];
            launchRows.Add(new LaunchRow(this, x[0], x[1], "Open", app, () => { var s = new ProcessStartInfo("cmd.exe", "/c Demo.cmd") { WorkingDirectory = Engine.At("AI.Me/" + dir), UseShellExecute = false, CreateNoWindow = true }; Engine.Quiet(s); Process.Start(s).Dispose(); }));
        }
        launchRows.Add(new LaunchRow(this, "AI.Me with a console", "Shows error messages in a black window. For finding out why something does not start.", "Start", app, () =>
        {
            // cmd keeps the window open after an error, so that it can be read.
            var s = new ProcessStartInfo("cmd.exe", "/s /c \"\"" + Engine.At("AI.Me/.lite/Scripts/python.exe") + "\" -B -X utf8 AimeePhotoTest\\standalone.py || pause\"") { WorkingDirectory = Engine.At("AI.Me"), UseShellExecute = false };
            Engine.Quiet(s); Process.Start(s).Dispose();
        }));
        LaunchRow links = null;
        launchRows.Add(links = new LaunchRow(this, "Shortcuts", "Puts this control panel on the desktop and in the Start menu.", "Add", new[] { "app" }, () => { App.Shortcuts(Engine.Root, true); links.Message = "Added."; }));
    }

    void StopExtra()
    {
        if (!Engine.OwnsExtra) throw new Trouble("Maistro started this one. It stops together with Maistro.");
        Engine.StopExtra(); extraUp = false;
    }

    // ------------------------------------------------------------ keeping the window up to date

    static void Text(TextBlock t, string s) { if (t.Text != s) t.Text = s; }

    void Refresh()
    {
        if (busyBefore && !Engine.Busy) Old = Engine.Outdated;
        busyBefore = Engine.Busy;
        foreach (var r in itemRows) r.Refresh();
        foreach (var r in libraryRows) r.Refresh();
        foreach (var r in launchRows) r.Refresh();
        Text(Get<TextBlock>("folder"), "Folder: " + Engine.Root);
        Text(Get<TextBlock>("version"), "Version " + Build.Version + (updates.Message.Length > 0 ? "\n" + updates.Message : ""));
        var up = Get<Button>("update"); object say = updates.Ready ? (Engine.Workshop ? "See it on GitHub" : "Update now") : "Check for updates";
        if (!Equals(up.Content, say)) up.Content = say;
        up.IsEnabled = !updates.Busy; up.Visibility = Updates.Linked ? Visibility.Visible : Visibility.Collapsed;

        var core = Engine.Items.Where(i => i.Core).ToList(); var all = Engine.Items.Concat(Engine.Library).Where(i => !i.Gone).ToList();
        Suite("installCore", "coreText", core, "Install Maistro", "Everything Maistro uses: the app, Maistro Live, Python, speech, voice, Ollama and its language model.");
        Suite("installAll", "allText", all, "Install the complete suite", "Every model, voice, installer and source project on these pages, including ones Maistro does not use.");
        bool looking = core.Any(i => i.State == State.Unknown), ready = core.All(i => i.Ready);
        Text(Get<TextBlock>("launchTitle"), appUp ? "Maistro is running" : looking ? "Looking at your installation…" : ready ? "Ready to start" : "Maistro is not complete yet");
        Text(Get<TextBlock>("launchText"), startMessage.Length > 0 ? startMessage : ready || looking ? "Starts Ollama, Maistro Live and Maistro, then opens Skydive." : "Still needed: " + string.Join(", ", core.Where(i => !i.Ready).Select(i => i.Name)) + ".");
        var go = Get<Button>("startAll"); object label = ready || looking ? "Start everything" : "Install what is missing";
        if (!Equals(go.Content, label)) go.Content = label;
        go.IsEnabled = !looking && !starting && !(Engine.Busy && !ready);
        Get<Button>("stopAll").IsEnabled = appUp || Engine.OwnsExtra;

        int have = Engine.Library.Count(i => i.State == State.Installed);
        Text(Get<TextBlock>("libraryText"), "The " + Engine.Library.Count + " open-source projects in the Maistro guide, each in the exact version that was studied. " + have + " are on this PC. They are source code to read or build. Nothing in them is started for you.");
        var s1 = Engine.Library.Where(i => i.Short && !i.Gone && i.State != State.Installed).ToList(); var s2 = Engine.Library.Where(i => !i.Gone && i.State != State.Installed).ToList();
        Label("installShort", s1, "Install shortlist"); Label("installLibrary", s2, "Install all");
        Footer();
        if (Get<DockPanel>("pageLog").IsVisible && logSeen != Engine.LogCount) { logSeen = Engine.LogCount; var box = Get<TextBox>("log"); box.Text = logSeen == 0 ? "Nothing has happened yet." : Engine.Log(); box.ScrollToEnd(); }

        if (fresh && !welcomed && Engine.Find("app").State == State.Installed && Engine.HasApp(Engine.Root))
        {
            welcomed = true;
            Try(() => App.Settle(Engine.Root));
        }
    }

    void Label(string button, List<Item> left, string text)
    {
        var b = Get<Button>(button); int n = left.Count(i => i.State != State.Queued && i.State != State.Working);
        object label = left.Count == 0 ? "All installed" : text + " (" + left.Count + ", " + Size.Text(left.Sum(i => i.Left)) + ")";
        if (!Equals(b.Content, label)) b.Content = label;
        b.IsEnabled = n > 0 && left.All(i => i.State != State.Unknown);
    }

    void Suite(string button, string text, List<Item> list, string label, string blurb)
    {
        var b = Get<Button>(button); var left = list.Where(i => !i.Ready).ToList();
        bool looking = left.Any(i => i.State == State.Unknown), going = left.Count > 0 && left.All(i => i.State == State.Queued || i.State == State.Working);
        string size = Size.Text(left.Where(i => i.Kind != "payload").Sum(i => i.Left));
        object say = looking ? "Looking…" : left.Count == 0 ? "All installed" : going ? "Installing…" : (left.Count == list.Count ? label : "Install the missing " + (left.Count == 1 ? "part" : left.Count + " parts")) + (size.Length > 0 ? ", " + size : "");
        if (!Equals(b.Content, say)) b.Content = say;
        b.IsEnabled = !looking && !going && left.Count > 0;
        Text(Get<TextBlock>(text), blurb);
    }

    void Footer()
    {
        var foot = Get<Border>("footer"); var it = Engine.Now;
        if (it == null) { foot.Visibility = Visibility.Collapsed; speed = 0; lastItem = null; return; }
        foot.Visibility = Visibility.Visible;
        long done = Interlocked.Read(ref it.Done), total = it.Total; var t = DateTime.UtcNow;
        double secs = (t - lastTime).TotalSeconds;
        if (it != lastItem || done < lastDone) { lastItem = it; lastDone = done; lastTime = t; }
        else if (secs >= 1) { double v = (done - lastDone) / secs; speed = speed == 0 ? v : speed * .8 + v * .2; lastDone = done; lastTime = t; }
        int waiting = Engine.Waiting;
        Text(Get<TextBlock>("working"), it.Name + (waiting > 0 ? "   ·   " + waiting + " more waiting" : ""));
        string text = it.Note;
        if (total > 0 && it.Note.Length == 0)
        {
            text = Size.Text(Math.Max(1, done)) + " of " + Size.Text(total);
            if (speed > 50000)
            {
                double left = (total - done + Engine.Items.Concat(Engine.Library).Where(i => i.State == State.Queued && i.Kind != "payload").Sum(i => i.Left)) / speed;
                text += "   ·   " + (speed / 1e6).ToString("0.0") + " MB/s   ·   " + (left < 90 ? "about a minute left" : left < 5400 ? (int)Math.Ceiling(left / 60) + " min left" : Math.Round(left / 3600, 1) + " hours left");
            }
        }
        Text(Get<TextBlock>("speed"), text);
        Get<ProgressBar>("bar").Value = total > 0 ? Math.Min(1, (double)done / total) : 0;
    }

    void Closing(object o, CancelEventArgs a)
    {
        if (Engine.Busy && !Sure("Something is still being installed. Close anyway?\n\nDownloads continue where they left off next time.")) { a.Cancel = true; return; }
        if (Engine.OwnsExtra && !Sure("Open chats with the additional models will stop. Close anyway?")) { a.Cancel = true; return; }
        Engine.Cancel(null);
        Engine.StopExtra();
    }
}

static class App
{
    [DllImport("kernel32.dll")] static extern bool AttachConsole(int pid);
    const string ExeName = "Maistro Control Panel.exe";
    public static string Me { get { return Assembly.GetExecutingAssembly().Location; } }
    static string Note { get { return System.IO.Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), @"Maistro Control Panel\folder.txt"); } }

    public static void Remember(string root) { Directory.CreateDirectory(System.IO.Path.GetDirectoryName(Note)); File.WriteAllText(Note, root); }

    static string Last()
    {
        try { return File.ReadAllText(Note).Trim(); } catch (IOException) { return ""; } catch (UnauthorizedAccessException) { return ""; }
    }

    /// The last folder used, the one this program sits in, or the drive with the most room.
    static string FindRoot()
    {
        string last = Last(); bool usable = last.Length > 0 && Engine.Unusable(last) == null;
        if (usable && (Engine.HasApp(last) || File.Exists(System.IO.Path.Combine(last, "maistro-setup.log")))) return last;
        string dir = System.IO.Path.GetDirectoryName(Me);
        for (int i = 0; i < 2 && dir != null; i++, dir = System.IO.Path.GetDirectoryName(dir)) if (Engine.HasApp(dir)) return dir;
        if (usable && Directory.Exists(System.IO.Path.GetPathRoot(last))) return last;
        string home = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), system = System.IO.Path.GetPathRoot(home);
        var best = DriveInfo.GetDrives().Where(d => d.DriveType == DriveType.Fixed && d.IsReady && d.DriveFormat == "NTFS").OrderByDescending(d => d.AvailableFreeSpace).FirstOrDefault();
        if (best != null && !best.Name.Equals(system, StringComparison.OrdinalIgnoreCase)) return best.Name + "Maistro";
        return Engine.Unusable(home + @"\Maistro") == null ? home + @"\Maistro" : system + "Maistro";
    }

    /// Keep a copy of this program beside the app.
    public static void Copy(string root)
    {
        string to = System.IO.Path.Combine(root, ExeName);
        if (!Me.Equals(to, StringComparison.OrdinalIgnoreCase)) File.Copy(Me, to, true);
    }

    /// After a first install: a copy beside the app, and one entry in the Start menu.
    public static void Settle(string root)
    {
        Copy(root);
        Remember(root);
        Shortcuts(root, false);
    }

    public static void Shortcuts(string root, bool desktop)
    {
        string exe = System.IO.Path.Combine(root, ExeName);
        if (!File.Exists(exe)) exe = Me;
        var places = new List<string> { Environment.GetFolderPath(Environment.SpecialFolder.Programs) };
        if (desktop) places.Add(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory));
        dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        foreach (var p in places) { dynamic l = shell.CreateShortcut(System.IO.Path.Combine(p, "Maistro Control Panel.lnk")); l.TargetPath = exe; l.WorkingDirectory = root; l.Description = "Install, start and stop Maistro and AI.Me"; l.Save(); }
    }

    static string Option(string[] a, string name) { int i = Array.IndexOf(a, name); return i >= 0 && i + 1 < a.Length ? a[i + 1] : null; }

    [STAThread]
    static int Main(string[] a)
    {
        string root = Option(a, "--root");
        var engine = new Engine(root != null ? System.IO.Path.GetFullPath(root) : FindRoot());
        if (a.Contains("--status") || a.Contains("--install") || a.Contains("--check") || a.Contains("--try") || a.Contains("--repair")) return Headless(engine, a);
        bool first; EventWaitHandle show = new EventWaitHandle(false, EventResetMode.AutoReset, "MaistroControlPanel.Show", out first);
        for (int i = 0; i < 40 && !first && a.Contains("--updated"); i++)
        {
            // The version that was just replaced is still closing.
            show.Dispose(); Thread.Sleep(500);
            show = new EventWaitHandle(false, EventResetMode.AutoReset, "MaistroControlPanel.Show", out first);
        }
        if (!first) { show.Set(); return 0; }
        var app = new Application();
        app.DispatcherUnhandledException += (o, e) => { engine.Say(e.Exception.ToString()); MessageBox.Show(e.Exception.Message, "Maistro Control Panel"); e.Handled = true; };
        var panel = new Panel(engine);
        new Thread(() => { while (show.WaitOne()) panel.W.Dispatcher.BeginInvoke((Action)(() => { if (panel.W.WindowState == WindowState.Minimized) panel.W.WindowState = WindowState.Normal; panel.W.Activate(); })); }) { IsBackground = true }.Start();
#if PICTURE
        if (Option(a, "--picture") != null) { Picture(panel, Option(a, "--picture"), Option(a, "--page") ?? "Launch"); return 0; }
#endif
        if (a.Contains("--updated")) panel.W.ContentRendered += (o, e) => { if (panel.Old) panel.UpdateFiles(); };
        app.Run(panel.W);
        return 0;
    }

#if PICTURE
    static void Picture(Panel p, string file, string page)
    {
        p.W.Left = p.W.Top = -5000; p.W.ShowActivated = false; p.W.ShowInTaskbar = false; p.W.WindowStartupLocation = WindowStartupLocation.Manual; p.W.Show(); p.Page(page);
        var frame = new DispatcherFrame(); var t = new DispatcherTimer { Interval = TimeSpan.FromSeconds(6) }; t.Tick += (o, e) => frame.Continue = false; t.Start(); Dispatcher.PushFrame(frame);
        var v = (FrameworkElement)p.W.Content;
        var b = new System.Windows.Media.Imaging.RenderTargetBitmap((int)v.ActualWidth, (int)v.ActualHeight, 96, 96, PixelFormats.Pbgra32);
        var back = new DrawingVisual(); using (var c = back.RenderOpen()) c.DrawRectangle(p.W.Background, null, new Rect(0, 0, v.ActualWidth, v.ActualHeight));
        b.Render(back); b.Render(v);
        var png = new System.Windows.Media.Imaging.PngBitmapEncoder(); png.Frames.Add(System.Windows.Media.Imaging.BitmapFrame.Create(b)); using (var s = File.Create(file)) png.Save(s);
    }
#endif

    /// For scripts: --status, --try, --repair, --install core|all|library|id,id  --check id   [--root folder]
    static int Headless(Engine e, string[] a)
    {
        if (!Console.IsOutputRedirected) AttachConsole(-1);
        var o = new StreamWriter(Console.OpenStandardOutput(), new System.Text.UTF8Encoding(false)) { AutoFlush = true };
        string bad = Engine.Unusable(e.Root);
        if (bad != null) { o.WriteLine(bad); return 2; }
        if (a.Contains("--repair"))
        {
            string no = e.NoRepair();
            if (no != null) { o.WriteLine(no); return 2; }
            int n = 0;
            foreach (var i in e.Items.Where(i => i.Kind == "payload").Reverse()) n += e.Unpack(i, true);
            o.WriteLine(n + " files put back. Changed ones are in the Backups folder.");
            return 0;
        }
        if (a.Contains("--try"))
        {
            int wrong = e.Try(e.Items.Concat(e.Library), o.WriteLine);
            o.WriteLine(wrong == 0 ? "Every download starts." : wrong + " with problems.");
            return wrong == 0 ? 0 : 1;
        }
        e.DetectAll();
        string what = Option(a, "--install") ?? Option(a, "--check");
        if (what == null)
        {
            o.WriteLine(e.Root);
            foreach (var i in e.Items) o.WriteLine("{0,-10} {1,-16} {2,8}  {3}", i.State, i.Id, Size.Text(i.Bytes), i.Name);
            o.WriteLine("Source library: " + e.Library.Count(i => i.State == State.Installed) + " of " + e.Library.Count);
            return 0;
        }
        var list = what == "core" ? e.Items.Where(i => i.Core).ToList() : what == "all" ? e.Items.Concat(e.Library).ToList() : what == "library" ? e.Library : what.Split(',').Select(e.Find).ToList();
        if (list.Contains(null)) { o.WriteLine("Unknown name in " + what + ". Use --status to list them."); return 2; }
        if (a.Contains("--check")) { foreach (var i in list) e.Examine(i); }
        else
        {
            foreach (var i in list.Where(i => i.Gone && i.State != State.Installed)) o.WriteLine(i.Name + ": no longer on GitHub, left out");
            var plan = e.Plan(list); string full = e.Space(plan);
            if (full != null) { o.WriteLine(full); return 3; }
            o.WriteLine(plan.Count + " parts, " + Size.Text(e.Need(plan)));
            e.Enqueue(plan);
        }
        int seen = 0;
        while (e.Busy || seen < e.LogCount)
        {
            var lines = e.Log().Split(new[] { "\r\n" }, StringSplitOptions.None); int n = e.LogCount;
            foreach (var l in lines.Skip(Math.Max(0, lines.Length - (n - seen)))) o.WriteLine(l);
            seen = n; Thread.Sleep(200);
        }
        e.StopExtra();
        return list.All(i => i.Gone || i.State == State.Installed && i.Damaged.Count == 0) ? 0 : 1;
    }
}
