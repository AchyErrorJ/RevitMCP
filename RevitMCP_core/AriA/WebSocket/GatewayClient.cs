using System;
using System.Collections.Generic;
using System.Net.WebSockets;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace AriA.WebSocket
{
    /// <summary>
    /// WebSocket client for connecting to OpenClaw Gateway
    /// </summary>
    public class GatewayClient : IDisposable
    {
        private ClientWebSocket _webSocket;
        private CancellationTokenSource _cancellationToken;
        private bool _isConnected;
        private string _serverUrl;
        private string _authToken;

        public event Action<string> OnMessageReceived;
        public event Action<string> OnStreamChunk;
        public event Action<string, string> OnToolCall; // tool name, status
        public event Action OnConnected;
        public event Action<string> OnDisconnected;
        public event Action<string> OnError;

        private string _sessionId;

        public GatewayClient(string serverUrl = "ws://localhost:18789", string sessionId = "aria-revit", string authToken = "")
        {
            _serverUrl = serverUrl;
            _sessionId = sessionId;
            _authToken = authToken;
            _webSocket = new ClientWebSocket();
        }

        public void SetAuthToken(string token)
        {
            _authToken = token;
        }

        public async Task ConnectAsync()
        {
            try
            {
                _cancellationToken = new CancellationTokenSource();

                // Add auth token to headers if provided
                if (!string.IsNullOrEmpty(_authToken))
                {
                    _webSocket.Options.SetRequestHeader("Authorization", $"Bearer {_authToken}");
                }

                // Connect to gateway
                await _webSocket.ConnectAsync(new Uri(_serverUrl), _cancellationToken.Token);

                _isConnected = true;
                OnConnected?.Invoke();

                // Start receiving messages
                _ = ReceiveMessagesAsync();
            }
            catch (Exception ex)
            {
                OnError?.Invoke($"Connection failed: {ex.Message}");
                _isConnected = false;
            }
        }

        public async Task DisconnectAsync()
        {
            try
            {
                if (_webSocket?.State == WebSocketState.Open)
                {
                    await _webSocket.CloseAsync(
                        WebSocketCloseStatus.NormalClosure,
                        "Disconnecting",
                        CancellationToken.None);
                }
            }
            catch { }

            _isConnected = false;
            _cancellationToken?.Cancel();
            OnDisconnected?.Invoke("Disconnected");
        }

        public async Task SendMessageAsync(string content)
        {
            if (!_isConnected || _webSocket?.State != WebSocketState.Open)
            {
                OnError?.Invoke("Not connected to server");
                return;
            }

            try
            {
                var message = new
                {
                    type = "chat",
                    content = content,
                    session_id = _sessionId
                };

                string json = JsonSerializer.Serialize(message);
                byte[] bytes = Encoding.UTF8.GetBytes(json);

                await _webSocket.SendAsync(
                    new ArraySegment<byte>(bytes),
                    WebSocketMessageType.Text,
                    true,
                    _cancellationToken.Token);
            }
            catch (Exception ex)
            {
                OnError?.Invoke($"Send failed: {ex.Message}");
            }
        }

        private async Task ReceiveMessagesAsync()
        {
            var buffer = new byte[8192];
            var messageBuilder = new StringBuilder();

            try
            {
                while (_webSocket?.State == WebSocketState.Open && !_cancellationToken.IsCancellationRequested)
                {
                    var result = await _webSocket.ReceiveAsync(
                        new ArraySegment<byte>(buffer),
                        _cancellationToken.Token);

                    if (result.MessageType == WebSocketMessageType.Close)
                    {
                        await DisconnectAsync();
                        break;
                    }

                    string chunk = Encoding.UTF8.GetString(buffer, 0, result.Count);
                    messageBuilder.Append(chunk);

                    if (result.EndOfMessage)
                    {
                        string fullMessage = messageBuilder.ToString();
                        messageBuilder.Clear();
                        ProcessMessage(fullMessage);
                    }
                }
            }
            catch (OperationCanceledException)
            {
                // Normal disconnection
            }
            catch (Exception ex)
            {
                OnError?.Invoke($"Receive error: {ex.Message}");
                _isConnected = false;
                OnDisconnected?.Invoke($"Connection lost: {ex.Message}");
            }
        }

        private void ProcessMessage(string json)
        {
            try
            {
                using var doc = JsonDocument.Parse(json);
                var root = doc.RootElement;
                string type = root.GetProperty("type").GetString();

                switch (type)
                {
                    case "message":
                    case "response":
                        string content = root.GetProperty("content").GetString();
                        OnMessageReceived?.Invoke(content);
                        break;

                    case "stream_start":
                        // Stream starting, could show typing indicator
                        break;

                    case "stream_chunk":
                        string chunk = root.GetProperty("content").GetString();
                        OnStreamChunk?.Invoke(chunk);
                        break;

                    case "stream_end":
                        // Stream complete
                        break;

                    case "tool_call":
                        string toolName = root.GetProperty("tool").GetString();
                        string status = root.TryGetProperty("status", out var statusEl)
                            ? statusEl.GetString()
                            : "running";
                        OnToolCall?.Invoke(toolName, status);
                        break;

                    case "tool_result":
                        string tool = root.GetProperty("tool").GetString();
                        string resultStatus = root.TryGetProperty("status", out var resStatusEl)
                            ? resStatusEl.GetString()
                            : "complete";
                        OnToolCall?.Invoke(tool, resultStatus);
                        break;

                    case "error":
                        string error = root.TryGetProperty("message", out var errorEl)
                            ? errorEl.GetString()
                            : "Unknown error";
                        OnError?.Invoke(error);
                        break;

                    default:
                        // Unknown message type, just pass through
                        OnMessageReceived?.Invoke(json);
                        break;
                }
            }
            catch (JsonException)
            {
                // Not valid JSON, treat as plain text
                OnMessageReceived?.Invoke(json);
            }
        }

        public bool IsConnected => _isConnected;

        public void Dispose()
        {
            _cancellationToken?.Cancel();
            _webSocket?.Dispose();
        }
    }
}
