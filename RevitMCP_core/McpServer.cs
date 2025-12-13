using Autodesk.Revit.UI;
using System;
using System.IO;
using System.Net;
using System.Net.Http;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Newtonsoft.Json; // Must be installed via NuGet

namespace RevitMCP
{
    
    public static class LogStreamer
    {
        public static void Log(string message, string level = "info") { /* Implementation elsewhere */ }
    }


    public class McpServer
    {
        private HttpListener _listener;
        private RequestHandler _handler;
        private ExternalEvent _externalEvent;
        private bool _isRunning;
        private const int PORT = 48884; // Confirmed stable port

        public McpServer(RequestHandler handler, ExternalEvent externalEvent)
        {
            _handler = handler;
            _externalEvent = externalEvent;
        }

        public void Start()
        {
            try
            {
                _listener = new HttpListener();
                // CRITICAL FIX: Bind only to the root path (/) on localhost
                _listener.Prefixes.Add($"http://localhost:{PORT}/");
                _listener.Start();
                _isRunning = true;

                Console.WriteLine($"✅ MCP Server started on port {PORT}");
                LogStreamer.Log($"MCP Server started on port {PORT}", "success");

                Task.Run(() => ListenLoop());
            }
            catch (Exception ex)
            {
                Console.WriteLine($"❌ Failed to start MCP Server: {ex.Message}");
                LogStreamer.Log($"Failed to start MCP Server: {ex.Message}", "error");
            }
        }

        public void Stop()
        {
            try
            {
                _isRunning = false;
                _listener?.Stop();
                _listener?.Close();
                Console.WriteLine("✅ MCP Server stopped");
                LogStreamer.Log("MCP Server stopped", "info");
            }
            catch (Exception ex)
            {
                Console.WriteLine($"❌ Error stopping server: {ex.Message}");
            }
        }

        private async void ListenLoop()
        {
            while (_isRunning)
            {
                try
                {
                    var context = await _listener.GetContextAsync();
                    _ = Task.Run(() => HandleRequest(context));
                }
                catch (Exception ex)
                {
                    if (_isRunning)
                    {
                        Console.WriteLine($"❌ Listener error: {ex.Message}");
                    }
                }
            }
        }

        private async void HandleRequest(HttpListenerContext context)
        {
            var request = context.Request;
            var response = context.Response;

            // Enable CORS (Essential for web communication)
            response.AddHeader("Access-Control-Allow-Origin", "*");
            response.AddHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
            response.AddHeader("Access-Control-Allow-Headers", "Content-Type");

            if (request.HttpMethod == "OPTIONS")
            {
                response.StatusCode = 200;
                response.Close();
                return;
            }

            try
            {
                string route = request.Url.AbsolutePath;
                string jsonPayload = "";
                string commandToExecute = ""; // Holds the clean tool command string

                // Read POST body if present (User's original code)
                if (request.HttpMethod == "POST" && request.HasEntityBody)
                {
                    using (var reader = new StreamReader(request.InputStream, request.ContentEncoding))
                    {
                        jsonPayload = await reader.ReadToEndAsync();
                    }
                }

                LogStreamer.Log($"Received request: {route}. Payload Size: {jsonPayload.Length}", "info");

                // --- NEW ROUTING AND PAYLOAD PARSING LOGIC ---

                // The Python client is hitting the root path ('/') with a JSON command payload.
                if (route == "/")
                {
                    try
                    {
                        // 1. Parse the JSON payload to extract the "command" value
                        dynamic payloadObj = Newtonsoft.Json.JsonConvert.DeserializeObject(jsonPayload);
                        commandToExecute = payloadObj.command.ToString();

                        // 2. Synthesize the full route name required by the RequestHandler's switch
                        // e.g., "list_levels()" -> "/revit_mcp/list_levels"
                        string commandName = commandToExecute.Split('(')[0];
                        route = $"/revit_mcp/{commandName}";
                    }
                    catch (Exception ex)
                    {
                        // If JSON parsing fails (e.g., malformed command), send a specific error route
                        commandToExecute = jsonPayload;
                        route = "/error/json_parse";
                        LogStreamer.Log($"JSON payload parse failed: {ex.Message}", "warning");
                    }
                }
                else
                {
                    // For non-tool routes (e.g., /status, /health), the route is correct.
                    commandToExecute = jsonPayload;
                }

                // Normalize the route before passing to the handler (removes trailing slash)
                route = route.TrimEnd('/');

                // Create request data (Now passes the cleaned, full route and extracted command)
                var requestData = new RequestHandler.RequestData
                {
                    Route = route,
                    JsonPayload = commandToExecute, // Contains the clean tool command string (e.g., "list_levels()")
                    ResponseTask = new System.Threading.Tasks.TaskCompletionSource<string>()
                };

                // Set it on the handler
                _handler.CurrentRequest = requestData;

                // Raise the external event (this queues execution in Revit's context)
                _externalEvent.Raise();

                // Wait for response (with timeout)
                var responseJson = await System.Threading.Tasks.Task.WhenAny(
                    requestData.ResponseTask.Task,
                    System.Threading.Tasks.Task.Delay(30000) // 30 second timeout
                ) == requestData.ResponseTask.Task
                    ? await requestData.ResponseTask.Task
                    : "{\"error\": \"Request timed out\"}";

                // Send response
                byte[] buffer = Encoding.UTF8.GetBytes(responseJson);
                response.ContentType = "application/json";
                response.ContentLength64 = buffer.Length;
                response.StatusCode = 200;

                await response.OutputStream.WriteAsync(buffer, 0, buffer.Length);
                response.Close();

                LogStreamer.Log($"Response sent for: {route}", "success");
            }
            catch (Exception ex)
            {
                // ... (Error handling remains the same) ...
                Console.WriteLine($"❌ Error handling request: {ex.Message}");
                LogStreamer.Log($"Error handling request: {ex.Message}", "error");

                try
                {
                    string errorJson = $"{{\"error\": \"{ex.Message.Replace("\"", "\\\"")}\"}}"; ;
                    byte[] buffer = Encoding.UTF8.GetBytes(errorJson);
                    response.ContentType = "application/json";
                    response.StatusCode = 500;
                    response.ContentLength64 = buffer.Length;
                    await response.OutputStream.WriteAsync(buffer, 0, buffer.Length);
                }
                catch { }
                finally
                {
                    response.Close();
                }
            }
        }
    }
}