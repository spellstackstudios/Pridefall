# Read-only control list for the Skydive pilot. JSON lines on stdin/stdout.
# One cached UI Automation query per window keeps large pages fast. Never invokes anything.
$ErrorActionPreference='Stop'
[Console]::InputEncoding=[Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes,WindowsBase
Add-Type -ReferencedAssemblies UIAutomationClient,UIAutomationTypes,WindowsBase -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Text;
using System.Windows;
using System.Windows.Automation;
public static class Eyes {
    static readonly ControlType[] Kinds = {
        ControlType.Button, ControlType.Edit, ControlType.Document, ControlType.MenuItem, ControlType.Hyperlink,
        ControlType.CheckBox, ControlType.RadioButton, ControlType.TabItem, ControlType.ListItem, ControlType.ComboBox,
        ControlType.TreeItem, ControlType.SplitButton, ControlType.DataItem, ControlType.Slider, ControlType.Text };
    static CacheRequest cache;
    static Condition filter;
    static void Setup() {
        cache = new CacheRequest();
        cache.AutomationElementMode = AutomationElementMode.None;
        cache.TreeFilter = Automation.RawViewCondition;
        foreach (var p in new AutomationProperty[] { AutomationElement.NameProperty, AutomationElement.ControlTypeProperty,
            AutomationElement.BoundingRectangleProperty, AutomationElement.IsPasswordProperty,
            AutomationElement.HasKeyboardFocusProperty, ValuePattern.ValueProperty, ValuePattern.IsReadOnlyProperty,
            TogglePattern.ToggleStateProperty, SelectionItemPattern.IsSelectedProperty })
            cache.Add(p);
        var any = new List<Condition>();
        foreach (var k in Kinds) any.Add(new PropertyCondition(AutomationElement.ControlTypeProperty, k));
        filter = new AndCondition(new OrCondition(any.ToArray()),
            new PropertyCondition(AutomationElement.IsOffscreenProperty, false),
            new PropertyCondition(AutomationElement.IsEnabledProperty, true));
    }
    static string Clean(object raw, int max) {
        var s = raw as string;
        if (s == null) return "";
        var b = new StringBuilder();
        foreach (var c in s) {
            if (b.Length >= max) break;
            if (char.IsControl(c) || (c >= 0x202a && c <= 0x202e) || (c >= 0x2066 && c <= 0x2069)) {
                if (b.Length > 0 && b[b.Length-1] != ' ') b.Append(' ');
            } else b.Append(c);
        }
        return b.ToString().Trim();
    }
    static string Json(string s) {
        var b = new StringBuilder("\"");
        foreach (var c in s) {
            if (c == '"' || c == '\\') b.Append('\\').Append(c);
            else if (c < 0x20 || c > 0x7e) b.AppendFormat("\\u{0:x4}", (int)c);
            else b.Append(c);
        }
        return b.Append('"').ToString();
    }
    static string Row(AutomationElement e) {
        var r = (Rect)e.GetCachedPropertyValue(AutomationElement.BoundingRectangleProperty);
        if (r.IsEmpty || r.Width < 2 || r.Height < 2 || double.IsInfinity(r.Width)) return null;
        var kind = ((ControlType)e.GetCachedPropertyValue(AutomationElement.ControlTypeProperty)).ProgrammaticName.Substring(12);
        bool password = (bool)e.GetCachedPropertyValue(AutomationElement.IsPasswordProperty);
        var name = Clean(e.GetCachedPropertyValue(AutomationElement.NameProperty), 120);
        string value = null;
        if (!password && (kind == "Edit" || kind == "Document" || kind == "ComboBox")) {
            var v = e.GetCachedPropertyValue(ValuePattern.ValueProperty, true);
            if (v is string) value = Clean(v, 200);
        }
        string href = "";
        if (kind == "Hyperlink") href = Clean(e.GetCachedPropertyValue(ValuePattern.ValueProperty, true) as string, 300);
        if (name == "" && kind != "Edit" && kind != "Document") return null;
        var state = "";
        var t = e.GetCachedPropertyValue(TogglePattern.ToggleStateProperty, true);
        if (t is ToggleState) state = t.ToString();
        var s = e.GetCachedPropertyValue(SelectionItemPattern.IsSelectedProperty, true);
        if (s is bool && (bool)s) state = "selected";
        var ro = e.GetCachedPropertyValue(ValuePattern.IsReadOnlyProperty, true);
        return "{\"kind\":" + Json(kind) + ",\"name\":" + Json(name) + ",\"box\":\"" + (int)r.X + "," + (int)r.Y + "," + (int)r.Width + "," + (int)r.Height
            + "\",\"state\":" + Json(state) + ",\"value\":" + (value == null ? "null" : Json(value))
            + ",\"href\":" + Json(href) + ",\"password\":" + (password ? "true" : "false") + ",\"readonly\":" + (ro is bool && (bool)ro ? "true" : "false")
            + ",\"focus\":" + ((bool)e.GetCachedPropertyValue(AutomationElement.HasKeyboardFocusProperty) ? "true" : "false") + "}";
    }
    public static string Scan(long[] handles, int limit) {
        if (cache == null) Setup();
        var rows = new List<string>();
        var errors = 0;
        foreach (var h in handles) {
            try {
                var root = AutomationElement.FromHandle(new IntPtr(h));
                AutomationElementCollection all;
                using (cache.Activate()) all = root.FindAll(TreeScope.Descendants, filter);
                foreach (AutomationElement e in all) {
                    if (rows.Count >= limit) break;
                    try { var row = Row(e); if (row != null) rows.Add(row); } catch (InvalidOperationException) { }
                }
            } catch (Exception) { errors++; }
        }
        return "{\"items\":[" + string.Join(",", rows) + "],\"errors\":" + errors + "}";
    }
    static string Prose(string s) {
        // Keep line breaks. Drop placeholders for pictures and marks that change reading direction.
        var b = new StringBuilder();
        foreach (var c in s) {
            if (c == '\n' || c == '\r') b.Append('\n');
            else if (c == '\ufffc' || char.IsControl(c)) b.Append(' ');
            else if ((c >= 0x202a && c <= 0x202e) || (c >= 0x2066 && c <= 0x2069)) { }
            else b.Append(c);
        }
        return b.ToString();
    }
    public static string Page(long h, int limit) {
        var root = AutomationElement.FromHandle(new IntPtr(h));
        var docs = root.FindAll(TreeScope.Descendants, new AndCondition(
            new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Document),
            new PropertyCondition(AutomationElement.IsOffscreenProperty, false)));
        AutomationElement page = null; double size = 0; string url = "";
        foreach (AutomationElement d in docs) {
            object v;
            if (!d.TryGetCurrentPattern(ValuePattern.Pattern, out v)) continue;
            var at = ((ValuePattern)v).Current.Value ?? "";
            var r = d.Current.BoundingRectangle;
            if (!at.StartsWith("http") || r.IsEmpty || r.Width * r.Height <= size) continue;
            size = r.Width * r.Height; page = d; url = at;
        }
        if (page == null) return "{\"page\":null}";
        bool password = page.FindFirst(TreeScope.Descendants, new PropertyCondition(AutomationElement.IsPasswordProperty, true)) != null;
        object t; string text = "";
        if (!password && page.TryGetCurrentPattern(TextPattern.Pattern, out t))
            text = Prose(((TextPattern)t).DocumentRange.GetText(limit) ?? "");
        return "{\"page\":{\"title\":" + Json(Clean(page.Current.Name, 200)) + ",\"url\":" + Json(Clean(url, 600))
            + ",\"password\":" + (password ? "true" : "false") + ",\"text\":" + Json(text) + "}}";
    }
    public static string Focused() {
        var e = AutomationElement.FocusedElement;
        if (e == null) return "{\"focus\":null}";
        var kind = e.Current.ControlType.ProgrammaticName.Substring(12);
        object v; string value = null;
        bool password = e.Current.IsPassword;
        if (!password && e.TryGetCurrentPattern(ValuePattern.Pattern, out v)) value = Clean(((ValuePattern)v).Current.Value, 200);
        return "{\"focus\":{\"kind\":" + Json(kind) + ",\"name\":" + Json(Clean(e.Current.Name, 120)) + ",\"value\":" + (value == null ? "null" : Json(value))
            + ",\"password\":" + (password ? "true" : "false") + ",\"pid\":" + e.Current.ProcessId + "}}";
    }
}
'@
[Console]::WriteLine('{"ready":true}')
while ($null -ne ($line=[Console]::ReadLine())) {
    try {
        $req=$line | ConvertFrom-Json
        if($req.action -eq 'focused'){[Console]::WriteLine([Eyes]::Focused())}
        elseif($req.action -eq 'page'){[Console]::WriteLine([Eyes]::Page([long]$req.handle,[int]$req.limit))}
        else{[Console]::WriteLine([Eyes]::Scan([long[]]@($req.handles),[int]$req.limit))}
    }catch{
        [Console]::WriteLine((@{error=[string]$_.Exception.Message}|ConvertTo-Json -Compress))
    }
}
