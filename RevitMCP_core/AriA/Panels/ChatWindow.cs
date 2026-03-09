using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.ComponentModel;
using System.Net.Http;
using System.Runtime.CompilerServices;
using System.Text;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Threading;
using AriA.WebSocket;
using Newtonsoft.Json;

namespace AriA.Panels
{
    /// <summary>
    /// Chat window for AriA - created entirely in code
    /// </summary>
    public enum ChatProvider
    {
        OpenClaw,
        McpServer
    }

    public class ChatWindow : Window, INotifyPropertyChanged
    {
        private GatewayClient _client;
        private HttpClient _httpClient;
        private Dispatcher _dispatcher;
        private StringBuilder _streamBuilder;
        private TextBox _inputTextBox;
        private ItemsControl _messagesControl;
        private ScrollViewer _scrollViewer;
        private ComboBox _providerCombo;
        private TextBlock _statusBlock;

        private ChatProvider _currentProvider = ChatProvider.OpenClaw;
        private List<Dictionary<string, string>> _chatHistory = new List<Dictionary<string, string>>();

        public ObservableCollection<ChatMessage> Messages { get; set; }

        // Provider options for combo box
        public List<ProviderOption> Providers { get; set; } = new List<ProviderOption>
        {
            new ProviderOption { Name = "OpenClaw (AriA)", Value = ChatProvider.OpenClaw },
            new ProviderOption { Name = "MCP Server", Value = ChatProvider.McpServer }
        };

        public ChatProvider CurrentProvider
        {
            get { return _currentProvider; }
            set
            {
                _currentProvider = value;
                RaisePropertyChanged();
                SwitchProvider(value);
            }
        }

        public string ConnectionStatus
        {
            get { return _statusBlock != null ? _statusBlock.Text : "Unknown"; }
            set
            {
                if (_statusBlock != null)
                {
                    _statusBlock.Text = value;
                    RaisePropertyChanged();
                }
            }
        }

        public ChatWindow()
        {
            InitializeComponent();
            _dispatcher = Dispatcher.CurrentDispatcher;
            _streamBuilder = new StringBuilder();

            Messages = new ObservableCollection<ChatMessage>();
            DataContext = this;

            InitializeClient();
        }

        private void InitializeComponent()
        {
            this.Title = "AriA - AI Assistant";
            this.Width = 400;
            this.Height = 600;
            this.WindowStartupLocation = WindowStartupLocation.CenterScreen;
            this.Background = new SolidColorBrush(Color.FromRgb(30, 30, 30));
            this.ResizeMode = ResizeMode.CanResizeWithGrip;

            // Main grid
            Grid mainGrid = new Grid();
            mainGrid.RowDefinitions.Add(new RowDefinition { Height = GridLength.Auto });
            mainGrid.RowDefinitions.Add(new RowDefinition { Height = new GridLength(1, GridUnitType.Star) });
            mainGrid.RowDefinitions.Add(new RowDefinition { Height = GridLength.Auto });

            // Header with provider selector
            Border headerBorder = new Border
            {
                Background = new SolidColorBrush(Color.FromRgb(45, 45, 48)),
                Padding = new Thickness(10, 8, 10, 8)
            };

            Grid headerGrid = new Grid();
            headerGrid.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
            headerGrid.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto });

            TextBlock headerText = new TextBlock
            {
                Text = "AriA - AI Assistant",
                Foreground = Brushes.White,
                FontWeight = FontWeights.SemiBold,
                FontSize = 14,
                VerticalAlignment = VerticalAlignment.Center
            };
            headerGrid.Children.Add(headerText);
            Grid.SetColumn(headerText, 0);

            // Provider selector
            _providerCombo = new ComboBox
            {
                Width = 140,
                Height = 26,
                FontSize = 11,
                Background = new SolidColorBrush(Color.FromRgb(60, 60, 60)),
                Foreground = Brushes.White,
                BorderThickness = new Thickness(1),
                BorderBrush = new SolidColorBrush(Color.FromRgb(100, 100, 100)),
                Padding = new Thickness(5, 0, 5, 0),
                VerticalAlignment = VerticalAlignment.Center,
                DisplayMemberPath = "Name",
                SelectedValuePath = "Value"
            };
            _providerCombo.ItemsSource = Providers;
            _providerCombo.SelectedIndex = 0;
            _providerCombo.SelectionChanged += OnProviderChanged;
            headerGrid.Children.Add(_providerCombo);
            Grid.SetColumn(_providerCombo, 1);

            // Status block
            _statusBlock = new TextBlock
            {
                Text = "Disconnected",
                Foreground = new SolidColorBrush(Color.FromRgb(200, 100, 100)),
                FontSize = 10,
                Margin = new Thickness(0, 4, 0, 0),
                HorizontalAlignment = HorizontalAlignment.Left
            };

            StackPanel headerStack = new StackPanel();
            headerStack.Children.Add(headerGrid);
            headerStack.Children.Add(_statusBlock);

            headerBorder.Child = headerStack;
            mainGrid.Children.Add(headerBorder);
            Grid.SetRow(headerBorder, 0);

            // Messages area
            _scrollViewer = new ScrollViewer
            {
                Background = new SolidColorBrush(Color.FromRgb(37, 37, 38)),
                VerticalScrollBarVisibility = ScrollBarVisibility.Auto,
                Content = (_messagesControl = new ItemsControl())
            };
            _messagesControl.ItemsSource = Messages;
            mainGrid.Children.Add(_scrollViewer);
            Grid.SetRow(_scrollViewer, 1);

            // Input area
            Border inputBorder = new Border
            {
                Background = new SolidColorBrush(Color.FromRgb(45, 45, 48)),
                Padding = new Thickness(10, 0, 0, 0)
            };
            inputBorder.Child = CreateInputArea();
            mainGrid.Children.Add(inputBorder);
            Grid.SetRow(inputBorder, 2);

            this.Content = mainGrid;
        }

        private UIElement CreateInputArea()
        {
            Grid grid = new Grid();
            grid.RowDefinitions.Add(new RowDefinition { Height = new GridLength(1, GridUnitType.Star) });
            grid.RowDefinitions.Add(new RowDefinition { Height = GridLength.Auto });

            _inputTextBox = new TextBox
            {
                Background = new SolidColorBrush(Color.FromRgb(60, 60, 60)),
                Foreground = Brushes.White,
                BorderThickness = new Thickness(0),
                Padding = new Thickness(10),
                FontSize = 13,
                VerticalContentAlignment = VerticalAlignment.Center
            };
            _inputTextBox.KeyDown += OnInputKeyDown;
            grid.Children.Add(_inputTextBox);
            Grid.SetRow(_inputTextBox, 0);

            StackPanel buttonPanel = new StackPanel
            {
                Orientation = Orientation.Horizontal,
                HorizontalAlignment = HorizontalAlignment.Right,
                Margin = new Thickness(0, 8, 0, 0)
            };

            Button sendButton = new Button
            {
                Content = "Send",
                Background = new SolidColorBrush(Color.FromRgb(0, 122, 204)),
                Foreground = Brushes.White,
                BorderThickness = new Thickness(0),
                Padding = new Thickness(20, 8, 20, 8),
                FontWeight = FontWeights.SemiBold,
                Margin = new Thickness(0, 0, 10, 0)
            };
            sendButton.Click += OnSendClick;
            buttonPanel.Children.Add(sendButton);

            Button clearButton = new Button
            {
                Content = "Clear",
                Background = Brushes.Transparent,
                Foreground = new SolidColorBrush(Color.FromRgb(128, 128, 128)),
                BorderBrush = new SolidColorBrush(Color.FromRgb(128, 128, 128)),
                BorderThickness = new Thickness(1),
                Padding = new Thickness(15, 8, 15, 8)
            };
            clearButton.Click += OnClearClick;
            buttonPanel.Children.Add(clearButton);

            grid.Children.Add(buttonPanel);
            Grid.SetRow(buttonPanel, 1);

            return grid;
        }

        private void InitializeClient()
        {
            _httpClient = new HttpClient();
            _httpClient.Timeout = TimeSpan.FromSeconds(120);

            var settings = Settings.Load();
            _client = new GatewayClient(settings.GatewayUrl, settings.SessionId, settings.GatewayToken);

            _client.OnConnected += () => _dispatcher.Invoke(new Action(() =>
            {
                UpdateConnectionStatus(true);
            }));

            _client.OnDisconnected += (reason) => _dispatcher.Invoke(new Action(() =>
            {
                UpdateConnectionStatus(false);
            }));

            _client.OnMessageReceived += (msg) => _dispatcher.Invoke(new Action(() =>
            {
                Messages.Add(new ChatMessage
                {
                    Role = "assistant",
                    Content = msg,
                    Timestamp = DateTime.Now.ToString("HH:mm:ss")
                });
                ScrollToBottom();
            }));

            _client.OnStreamChunk += (chunk) => _dispatcher.Invoke(new Action(() =>
            {
                if (_streamBuilder.Length == 0)
                {
                    Messages.Add(new ChatMessage
                    {
                        Role = "assistant",
                        Content = "",
                        Timestamp = DateTime.Now.ToString("HH:mm:ss")
                    });
                }
                _streamBuilder.Append(chunk);
                Messages[Messages.Count - 1].Content = _streamBuilder.ToString();
                ScrollToBottom();
            }));

            _client.OnError += (err) => _dispatcher.Invoke(new Action(() =>
            {
                Messages.Add(new ChatMessage
                {
                    Role = "system",
                    Content = "Error: " + err,
                    Timestamp = DateTime.Now.ToString("HH:mm:ss")
                });
                ScrollToBottom();
            }));

            if (settings.AutoConnect)
            {
                _client.ConnectAsync();
            }
        }

        private void UpdateConnectionStatus(bool connected)
        {
            if (_statusBlock != null)
            {
                if (_currentProvider == ChatProvider.OpenClaw)
                {
                    _statusBlock.Text = connected ? "OpenClaw: Connected" : "OpenClaw: Disconnected";
                    _statusBlock.Foreground = new SolidColorBrush(connected ?
                        Color.FromRgb(100, 200, 100) : Color.FromRgb(200, 100, 100));
                }
                else
                {
                    _statusBlock.Text = "MCP Server: Ready";
                    _statusBlock.Foreground = new SolidColorBrush(Color.FromRgb(100, 200, 100));
                }
            }
        }

        private void OnProviderChanged(object sender, SelectionChangedEventArgs e)
        {
            if (_providerCombo?.SelectedItem is ProviderOption selected)
            {
                CurrentProvider = selected.Value;
            }
        }

        private void SwitchProvider(ChatProvider provider)
        {
            if (provider == ChatProvider.OpenClaw)
            {
                // Disconnect HTTP, connect WebSocket
                UpdateConnectionStatus(_client != null && _client.IsConnected);
                if (_client != null && !_client.IsConnected)
                {
                    _client.ConnectAsync();
                }
            }
            else
            {
                // Disconnect WebSocket, use HTTP
                _client?.DisconnectAsync();
                UpdateConnectionStatus(true);
            }
        }

        private async void SendToMcpServer(string message)
        {
            try
            {
                var settings = Settings.Load();
                var payload = new
                {
                    message = message,
                    history = _chatHistory
                };

                var content = new StringContent(
                    JsonConvert.SerializeObject(payload),
                    Encoding.UTF8,
                    "application/json");

                _statusBlock.Text = "MCP: Sending...";
                _statusBlock.Foreground = new SolidColorBrush(Color.FromRgb(200, 200, 100));

                var response = await _httpClient.PostAsync(settings.RevitMcpUrl, content);

                if (response.IsSuccessStatusCode)
                {
                    var responseJson = await response.Content.ReadAsStringAsync();
                    var result = JsonConvert.DeserializeObject<dynamic>(responseJson);

                    string reply = result["reply"] ?? "No response";
                    Messages.Add(new ChatMessage
                    {
                        Role = "assistant",
                        Content = reply,
                        Timestamp = DateTime.Now.ToString("HH:mm:ss")
                    });

                    _chatHistory.Add(new Dictionary<string, string> { { "role", "user" }, { "content", message } });
                    _chatHistory.Add(new Dictionary<string, string> { { "role", "assistant" }, { "content", reply } });

                    UpdateConnectionStatus(true);
                }
                else
                {
                    Messages.Add(new ChatMessage
                    {
                        Role = "system",
                        Content = "HTTP Error: " + response.StatusCode,
                        Timestamp = DateTime.Now.ToString("HH:mm:ss")
                    });
                    UpdateConnectionStatus(false);
                }
            }
            catch (Exception ex)
            {
                Messages.Add(new ChatMessage
                {
                    Role = "system",
                    Content = "MCP Error: " + ex.Message,
                    Timestamp = DateTime.Now.ToString("HH:mm:ss")
                });
                UpdateConnectionStatus(false);
            }

            ScrollToBottom();
        }

        private void OnInputKeyDown(object sender, KeyEventArgs e)
        {
            if (e.Key == Key.Enter && !Keyboard.Modifiers.HasFlag(ModifierKeys.Shift))
            {
                e.Handled = true;
                SendMessage();
            }
        }

        private void OnSendClick(object sender, RoutedEventArgs e)
        {
            SendMessage();
        }

        private void OnClearClick(object sender, RoutedEventArgs e)
        {
            Messages.Clear();
        }

        private void SendMessage()
        {
            string message = _inputTextBox.Text;

            if (string.IsNullOrWhiteSpace(message))
                return;

            Messages.Add(new ChatMessage
            {
                Role = "user",
                Content = message,
                Timestamp = DateTime.Now.ToString("HH:mm:ss")
            });

            _inputTextBox.Text = "";
            ScrollToBottom();

            if (_currentProvider == ChatProvider.OpenClaw)
            {
                if (_client != null && _client.IsConnected)
                {
                    _client.SendMessageAsync(message);
                }
                else
                {
                    Messages.Add(new ChatMessage
                    {
                        Role = "system",
                        Content = "Not connected to OpenClaw. Reconnecting...",
                        Timestamp = DateTime.Now.ToString("HH:mm:ss")
                    });
                    _client?.ConnectAsync();
                }
            }
            else
            {
                // MCP Server via HTTP
                SendToMcpServer(message);
            }
        }

        private void ScrollToBottom()
        {
            if (_scrollViewer != null)
            {
                _scrollViewer.ScrollToEnd();
            }
        }

        public event PropertyChangedEventHandler PropertyChanged;

        protected void RaisePropertyChanged([CallerMemberName] string propertyName = null)
        {
            PropertyChangedEventHandler handler = PropertyChanged;
            if (handler != null)
                handler(this, new PropertyChangedEventArgs(propertyName));
        }
    }

    /// <summary>
    /// Chat message model
    /// </summary>
    public class ChatMessage : INotifyPropertyChanged
    {
        private string _role;
        private string _content;
        private string _timestamp;

        public string Role
        {
            get { return _role; }
            set { _role = value; RaisePropertyChanged(); }
        }

        public string Content
        {
            get { return _content; }
            set { _content = value; RaisePropertyChanged(); }
        }

        public string Timestamp
        {
            get { return _timestamp; }
            set { _timestamp = value; RaisePropertyChanged(); }
        }

        public string RoleDisplay
        {
            get
            {
                switch (_role)
                {
                    case "user": return "You";
                    case "assistant": return "AriA";
                    case "system": return "System";
                    default: return _role;
                }
            }
        }

        public Brush BackgroundColor
        {
            get
            {
                switch (_role)
                {
                    case "user": return new SolidColorBrush(Color.FromRgb(0, 122, 204));
                    case "assistant": return new SolidColorBrush(Color.FromRgb(60, 60, 60));
                    case "system": return new SolidColorBrush(Color.FromRgb(139, 0, 0));
                    default: return new SolidColorBrush(Color.FromRgb(60, 60, 60));
                }
            }
        }

        public HorizontalAlignment HorizontalAlignment
        {
            get { return _role == "user" ? HorizontalAlignment.Right : HorizontalAlignment.Left; }
        }

        public event PropertyChangedEventHandler PropertyChanged;

        protected void RaisePropertyChanged([CallerMemberName] string propertyName = null)
        {
            PropertyChangedEventHandler handler = PropertyChanged;
            if (handler != null)
                handler(this, new PropertyChangedEventArgs(propertyName));
        }
    }

    /// <summary>
    /// Provider option for combo box
    /// </summary>
    public class ProviderOption
    {
        public string Name { get; set; }
        public ChatProvider Value { get; set; }
    }
}
