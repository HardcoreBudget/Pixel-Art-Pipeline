// Studio bridge: lets the studio platform run Pixel Art Studio op lists in this editor.
// HTTP on 127.0.0.1 only. Requests are queued and run on the main thread through the plugin's own
// BatchRunner.Execute (internal; reached by reflection so the plugin copy stays untouched).
using System;
using System.Collections.Concurrent;
using System.IO;
using System.Net;
using System.Reflection;
using System.Text;
using System.Threading;
using UnityEditor;
using UnityEngine;

[InitializeOnLoad]
static class StudioBridge
{
    sealed class Job { public string Body; public string Result; public readonly ManualResetEventSlim Done = new ManualResetEventSlim(); }

    static readonly ConcurrentQueue<Job> Queue = new ConcurrentQueue<Job>();
    static HttpListener listener;
    static Thread thread;
    static MethodInfo execute;
    static MethodInfo discard;
    static readonly System.Text.RegularExpressions.Regex OpenPath =
        new System.Text.RegularExpressions.Regex("\"(?:open|path)\"\\s*:\\s*\"((?:[^\"\\\\]|\\\\.)*\\.pas)\"");

    static StudioBridge()
    {
        var runner = Type.GetType("PixelArtStudio.Editor.Scripting.BatchRunner, PixelArtStudio.Editor");
        execute = runner?.GetMethod("Execute", BindingFlags.Static | BindingFlags.NonPublic | BindingFlags.Public);
        if (execute == null) { Debug.LogError("[StudioBridge] BatchRunner.Execute not found; is Pixel Art Studio in this project?"); return; }
        discard = Type.GetType("PixelArtStudio.Editor.Scripting.StudioScript, PixelArtStudio.Editor")
            ?.GetMethod("Discard", BindingFlags.Static | BindingFlags.Public, null, new[] { typeof(string) }, null);
        string port = Environment.GetEnvironmentVariable("PAS_STUDIO_PORT") ?? "8765";
        try
        {
            listener = new HttpListener();
            listener.Prefixes.Add($"http://127.0.0.1:{port}/");
            listener.Start();
        }
        catch (Exception e) { Debug.LogError($"[StudioBridge] cannot listen on {port}: {e.Message}"); return; }
        thread = new Thread(Serve) { IsBackground = true, Name = "StudioBridge" };
        thread.Start();
        EditorApplication.update += Pump;
        AssemblyReloadEvents.beforeAssemblyReload += Stop;
        EditorApplication.quitting += Stop;
        Debug.Log($"[StudioBridge] listening on 127.0.0.1:{port}");
    }

    static void Stop()
    {
        EditorApplication.update -= Pump;
        try { listener?.Stop(); listener?.Close(); } catch (Exception) { }
        listener = null;
    }

    static void Serve()
    {
        while (listener != null && listener.IsListening)
        {
            HttpListenerContext ctx;
            try { ctx = listener.GetContext(); } catch (Exception) { return; }
            ThreadPool.QueueUserWorkItem(_ => Handle(ctx));
        }
    }

    static void Handle(HttpListenerContext ctx)
    {
        string reply; int code = 200;
        try
        {
            string path = ctx.Request.Url.AbsolutePath;
            if (ctx.Request.HttpMethod == "GET" && path == "/health")
                reply = "{\"ok\":true,\"unity\":\"" + Application.unityVersion + "\",\"project\":\"" +
                        Path.GetDirectoryName(Application.dataPath).Replace("\\", "/") + "\"}";
            else if (ctx.Request.HttpMethod == "POST" && path == "/ops")
            {
                string body;
                using (var r = new StreamReader(ctx.Request.InputStream, Encoding.UTF8)) body = r.ReadToEnd();
                var job = new Job { Body = body };
                Queue.Enqueue(job);
                if (!job.Done.Wait(TimeSpan.FromSeconds(170))) { code = 504; reply = "{\"exit\":2,\"error\":\"timed out waiting for the editor\",\"ops\":[]}"; }
                else reply = job.Result;
            }
            else { code = 404; reply = "{\"error\":\"unknown route\"}"; }
        }
        catch (Exception e) { code = 500; reply = "{\"exit\":2,\"error\":" + Quote(e.Message) + ",\"ops\":[]}"; }
        byte[] bytes = Encoding.UTF8.GetBytes(reply);
        try
        {
            ctx.Response.StatusCode = code; ctx.Response.ContentType = "application/json";
            ctx.Response.ContentLength64 = bytes.Length; ctx.Response.OutputStream.Write(bytes, 0, bytes.Length);
            ctx.Response.Close();
        }
        catch (Exception) { }
    }

    static void Pump()
    {
        while (Queue.TryDequeue(out Job job))
        {
            try
            {
                object[] args = { job.Body, null };
                int exit = (int)execute.Invoke(null, args);
                string result = ((string)args[1] ?? "{\"ops\":[]}").TrimEnd();
                // splice the exit code into BatchRunner's JSON object, before its one closing brace
                int close = result.LastIndexOf('}');
                job.Result = result.Substring(0, close) + ",\"exit\":" + exit + "}";
                if (exit != 0) DiscardOpened(job.Body);
            }
            catch (Exception e)
            {
                job.Result = "{\"exit\":2,\"error\":" + Quote((e.InnerException ?? e).Message) + ",\"ops\":[]}";
            }
            job.Done.Set();
        }
    }

    // A refused or failed op list leaves no unsaved edits behind: what it opened is dropped, so the next list reads
    // the file as last saved (the ops before the refusal would otherwise linger in the editor's copy).
    static void DiscardOpened(string body)
    {
        if (discard == null) return;
        foreach (System.Text.RegularExpressions.Match m in OpenPath.Matches(body ?? ""))
        {
            string path = m.Groups[1].Value.Replace("\\/", "/");
            if (!path.StartsWith("Assets/")) continue;
            try { discard.Invoke(null, new object[] { path }); }
            catch (Exception e) { Debug.LogWarning($"[StudioBridge] could not discard {path}: {(e.InnerException ?? e).Message}"); }
        }
    }

    static string Quote(string s) => "\"" + (s ?? "").Replace("\\", "\\\\").Replace("\"", "\\\"").Replace("\n", "\\n") + "\"";
}
