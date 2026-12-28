// Updates from the GitHub releases of the repository this program was built in.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Net;
using System.Security.Cryptography;
using System.Text.RegularExpressions;
using System.Threading;
using System.Web.Script.Serialization;

class Updates
{
    const string Asset = "Maistro-Setup.exe";
    readonly Engine engine; readonly string me;
    public volatile string Latest = "", Message = "";
    public volatile bool Ready, Busy;
    public string Page { get { return "https://github.com/" + Build.Repository + "/releases/latest"; } }
    public static bool Linked { get { return Regex.IsMatch(Build.Repository, @"^[\w.-]+/[\w.-]+$"); } }
    string link, digest; long size;

    public Updates(Engine e, string exe) { engine = e; me = exe; }

    public static bool Newer(string a, string b)
    {
        Version x, y;
        return Version.TryParse(Full(a), out x) && (!Version.TryParse(Full(b), out y) || x > y);
    }
    static string Full(string s) { s = Regex.Match(s, @"\d+(\.\d+)*").Value; return s.Contains(".") ? s : s + ".0"; }

    /// One question to GitHub: what is the newest release?
    public void Check()
    {
        if (!Linked) { Message = "This copy was built by hand and is not linked to GitHub."; return; }
        Busy = true; Message = "Checking…";
        try
        {
            var ask = Engine.Ask("https://api.github.com/repos/" + Build.Repository + "/releases/latest");
            ask.Accept = "application/vnd.github+json"; ask.Timeout = 20000;
            string text;
            using (var a = ask.GetResponse()) using (var r = new StreamReader(a.GetResponseStream())) text = r.ReadToEnd();
            var d = (Dictionary<string, object>)new JavaScriptSerializer { MaxJsonLength = int.MaxValue }.DeserializeObject(text);
            Latest = ((string)d["tag_name"]).TrimStart('v', 'V');
            if (!Newer(Latest, Build.Version)) { Ready = false; Message = "Up to date"; return; }
            foreach (Dictionary<string, object> f in (object[])d["assets"])
                if ((string)f["name"] == Asset)
                {
                    link = (string)f["browser_download_url"]; size = Convert.ToInt64(f["size"]);
                    object h; digest = f.TryGetValue("digest", out h) && h != null ? ((string)h).Replace("sha256:", "") : "";
                }
            if (link == null) { Message = "Version " + Latest + " is being prepared."; return; }
            Ready = true; Message = "Version " + Latest + " is available";
            engine.Say("Version " + Latest + " is available on GitHub");
        }
        catch (WebException e)
        {
            var r = e.Response as HttpWebResponse;
            Message = r != null && r.StatusCode == HttpStatusCode.NotFound ? "No release on GitHub yet" : "Could not reach GitHub";
        }
        catch (Exception e) { Message = "The update check failed"; engine.Say("Update check: " + e); }
        finally { Busy = false; }
    }

    /// Download the new program, check it, put it in place of this one and start it.
    public void Install()
    {
        Busy = true;
        string fresh = me + ".new", old = me + ".old";
        try
        {
            if (!link.StartsWith("https://github.com/" + Build.Repository + "/releases/download/", StringComparison.OrdinalIgnoreCase)) throw new Trouble("The update link does not belong to this project.");
            if (!Regex.IsMatch(digest, "^[0-9a-f]{64}$")) throw new Trouble("GitHub gave no checksum for this update. Download it from the release page.");
            Message = "Downloading version " + Latest + "…";
            using (var a = Engine.Ask(link).GetResponse()) using (var s = a.GetResponseStream()) using (var f = File.Create(fresh)) s.CopyTo(f);
            using (var f = File.OpenRead(fresh)) using (var h = SHA256.Create())
                if (f.Length != size || BitConverter.ToString(h.ComputeHash(f)).Replace("-", "").ToLowerInvariant() != digest) throw new Trouble("The update did not arrive undamaged. Try again.");
            if (File.Exists(old)) File.Delete(old);
            File.Move(me, old);         // Windows allows renaming a program that is running.
            try { File.Move(fresh, me); } catch (Exception) { File.Move(old, me); throw; }
            try { Process.Start(new ProcessStartInfo(me, "--updated --root \"" + engine.Root + "\"") { UseShellExecute = false }).Dispose(); }
            catch (Exception) { File.Delete(me); File.Move(old, me); throw new Trouble("The new version did not start, so this one was kept."); }
        }
        catch (UnauthorizedAccessException) { throw new Trouble("This folder cannot be changed. Move the program to another folder and update there."); }
        finally { Busy = false; try { if (File.Exists(fresh)) File.Delete(fresh); } catch (IOException) { } }
    }

    /// Remove the version an update left behind, once it has closed.
    public static void Tidy(string exe)
    {
        for (int i = 0; i < 20 && File.Exists(exe + ".old"); i++)
            try { File.Delete(exe + ".old"); } catch (IOException) { Thread.Sleep(500); } catch (UnauthorizedAccessException) { Thread.Sleep(500); }
    }
}
