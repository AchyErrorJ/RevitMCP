using Autodesk.Revit.UI;
using System;
using System.Collections.ObjectModel;
using System.ComponentModel;
using System.Runtime.CompilerServices;
using System.Windows;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Threading;
using AriA.WebSocket;
using AriA.Voice;

namespace AriA.Panels
{
    /// <summary>
    /// Dockable chat panel for AriA
    /// </summary>
    public partial class ChatPanelDockable : DockablePane, INotifyPropertyChanged
    {
        private GatewayClient _client;
        private VoiceInputService _voiceService;
        private Dispatcher _dispatcher;
        private StringBuilder _streamBuilder;

        public ObservableCollection<ChatMessage> Messages { get; set; }
        public ChatViewModel ViewModel { get; set; }

        public ChatPanelDockable()
        {
            InitializeComponent();
            _dispatcher = Dispatcher.CurrentDispatcher;
            _streamBuilder = new StringBuilder();

            Messages = new ObservableCollection<ChatMessage>();
            ViewModel = new ChatViewModel(this);
            DataContext = ViewModel;

            InitializeClient();
            InitializeVoice();
        }

        private void InitializeClient()
        {
            // Load settings
            var settings = Settings.Load();
            _client = new GatewayClient(settings.GatewayUrl, settings.SessionId, settings.GatewayToken);

            // Wire up events
            _client.OnConnected += () => _dispatcher.Invoke(() =>
            {
                ViewModel.ConnectionStatus = "Connected";
                ViewModel.ConnectionStatusColor = Brushes.LimeGreen;
                AddSystemMessage("Connected to AriA AI");
            });

            _client.OnDisconnected += (reason) => _dispatcher.Invoke(() =>
            {
                ViewModel.ConnectionStatus = "Disconnected";
                ViewModel.ConnectionStatusColor = Brushes.Red;
                AddSystemMessage($"Disconnected: {reason}");
            });

            _client.OnError += (error) => _dispatcher.Invoke(() =>
            {
                AddSystemMessage($"Error: {error}");
            });

            _client.OnMessageReceived += (message) => _dispatcher.Invoke(() =>
            {
                AddAiMessage(message);
            });

            _client.OnStreamChunk += (chunk) => _dispatcher.Invoke(() =>
            {
                _streamBuilder.Append(chunk);
                UpdateLastMessage(_streamBuilder.ToString());
            });

            _client.OnToolCall += (tool, status) => _dispatcher.Invoke(() =>
            {
                AddToolMessage(tool, status);
            });

            // Auto-connect
            _ = _client.ConnectAsync();
        }

        private void InitializeVoice()
        {
            _voiceService = new VoiceInputService();

            _voiceService.OnSpeechRecognized += (text) => _dispatcher.Invoke(() =>
            {
                ViewModel.InputText = text;
                // Auto-send after a brief delay
                _ = AutoSendAfterDelay(text);
            });

            _voiceService.OnSpeechHypothesized += (text) => _dispatcher.Invoke(() =>
            {
                ViewModel.VoiceStatus = $"Hearing: {text}";
            });

            _voiceService.OnListeningStarted += () => _dispatcher.Invoke(() =>
            {
                ViewModel.IsListening = true;
                ViewModel.VoiceStatus = "Listening...";
                ViewModel.VoiceStatusVisibility = Visibility.Visible;
                ViewModel.MicIconColor = Brushes.LimeGreen;
            });

            _voiceService.OnListeningStopped += () => _dispatcher.Invoke(() =>
            {
                ViewModel.IsListening = false;
                ViewModel.VoiceStatus = "";
                ViewModel.VoiceStatusVisibility = Visibility.Collapsed;
                ViewModel.MicIconColor = Brushes.White;
            });

            _voiceService.OnError += (error) => _dispatcher.Invoke(() =>
            {
                AddSystemMessage($"Voice error: {error}");
                ViewModel.IsListening = false;
            });

            // Update ViewModel with voice availability
            ViewModel.VoiceAvailable = _voiceService.IsAvailable;
        }

        private async Task AutoSendAfterDelay(string text)
        {
            await Task.Delay(800); // Brief pause to let user see what was recognized
            if (!string.IsNullOrWhiteSpace(text) && ViewModel.InputText == text)
            {
                SendMessage(text);
                ViewModel.InputText = "";
            }
        }

        public void ToggleVoice()
        {
            if (_voiceService?.IsAvailable == true)
            {
                _voiceService.ToggleListening();
            }
            else
            {
                AddSystemMessage("Voice input not available. Please install Windows Speech Recognition.");
            }
        }

        public void SendMessage(string text)
        {
            if (string.IsNullOrWhiteSpace(text)) return;

            // Add user message
            AddUserMessage(text);

            // Clear stream builder for new response
            _streamBuilder.Clear();

            // Send to AI
            _ = _client.SendMessageAsync(text);
        }

        public void AddUserMessage(string content)
        {
            Messages.Add(new ChatMessage
            {
                Role = "user",
                Content = content,
                Timestamp = DateTime.Now.ToString("HH:mm"),
                HorizontalAlignment = HorizontalAlignment.Right,
                BackgroundColor = "#0078D4"
            });
            ScrollToBottom();
        }

        public void AddAiMessage(string content)
        {
            Messages.Add(new ChatMessage
            {
                Role = "assistant",
                Content = content,
                Timestamp = DateTime.Now.ToString("HH:mm"),
                HorizontalAlignment = HorizontalAlignment.Left,
                BackgroundColor = "#3C3C3C"
            });
            ScrollToBottom();
        }

        public void UpdateLastMessage(string content)
        {
            if (Messages.Count > 0)
            {
                var last = Messages[Messages.Count - 1];
                if (last.Role == "assistant")
                {
                    last.Content = content;
                    RaisePropertyChanged(nameof(Messages));
                }
            }
            ScrollToBottom();
        }

        public void AddSystemMessage(string content)
        {
            Messages.Add(new ChatMessage
            {
                Role = "system",
                Content = content,
                Timestamp = DateTime.Now.ToString("HH:mm"),
                HorizontalAlignment = HorizontalAlignment.Center,
                BackgroundColor = "#2D2D30"
            });
            ScrollToBottom();
        }

        public void AddToolMessage(string tool, string status)
        {
            Messages.Add(new ChatMessage
            {
                Role = "tool",
                Content = $"{tool}",
                ToolName = tool,
                ToolStatus = status,
                Timestamp = DateTime.Now.ToString("HH:mm"),
                HorizontalAlignment = HorizontalAlignment.Left,
                BackgroundColor = "#2D4A5E",
                ToolCallVisibility = Visibility.Visible
            });
            ScrollToBottom();
        }

        public void ClearChat()
        {
            Messages.Clear();
            AddSystemMessage("Chat cleared");
        }

        public void Disconnect()
        {
            _ = _client.DisconnectAsync();
        }

        public void UpdateSelectionContext(ICollection<Autodesk.Revit.DB.ElementId> selectedIds)
        {
            // Update context with current selection
            // AI can use this to understand what user is working on
            ViewModel.SelectionCount = selectedIds.Count;
        }

        private void ScrollToBottom()
        {
            _dispatcher.Invoke(() =>
            {
                MessagesScroller.ScrollToEnd();
            }, DispatcherPriority.Background);
        }

        private void OnInputKeyDown(object sender, KeyEventArgs e)
        {
            if (e.Key == Key.Enter && !Keyboard.Modifiers.HasFlag(ModifierKeys.Shift))
            {
                ViewModel.SendMessageCommand.Execute(null);
                e.Handled = true;
            }
        }

        public static void Register(UIControlledApplication application, DockablePaneId paneId)
        {
            var data = new DockablePaneProviderData(
                new Guid("A1B2C3D4-E5F6-7890-ABCD-EF1234567890"),
                "AriA Chat",
                typeof(ChatPanelDockable),
                DockablePaneState.DockRight,
                DockablePreset.Bottom);

            application.RegisterDockablePane(paneId, "AriA Chat", data);
        }

        public event PropertyChangedEventHandler PropertyChanged;

        protected virtual void RaisePropertyChanged([CallerMemberName] string propertyName = null)
        {
            PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(propertyName));
        }
    }

    /// <summary>
    /// ViewModel for binding
    /// </summary>
    public class ChatViewModel : INotifyPropertyChanged
    {
        private ChatPanelDockable _panel;
        private string _inputText;
        private string _connectionStatus = "Disconnected";
        private Brush _connectionStatusColor = Brushes.Red;
        private Brush _micIconColor = Brushes.White;
        private int _selectionCount;
        private bool _isListening;
        private bool _voiceAvailable;
        private string _voiceStatus;
        private Visibility _voiceStatusVisibility = Visibility.Collapsed;

        public string InputText
        {
            get => _inputText;
            set { _inputText = value; RaisePropertyChanged(); }
        }

        public string ConnectionStatus
        {
            get => _connectionStatus;
            set { _connectionStatus = value; RaisePropertyChanged(); }
        }

        public Brush ConnectionStatusColor
        {
            get => _connectionStatusColor;
            set { _connectionStatusColor = value; RaisePropertyChanged(); }
        }

        public Brush MicIconColor
        {
            get => _micIconColor;
            set { _micIconColor = value; RaisePropertyChanged(); }
        }

        public int SelectionCount
        {
            get => _selectionCount;
            set { _selectionCount = value; RaisePropertyChanged(); }
        }

        public bool IsListening
        {
            get => _isListening;
            set { _isListening = value; RaisePropertyChanged(); }
        }

        public bool VoiceAvailable
        {
            get => _voiceAvailable;
            set { _voiceAvailable = value; RaisePropertyChanged(); }
        }

        public string VoiceStatus
        {
            get => _voiceStatus;
            set { _voiceStatus = value; RaisePropertyChanged(); }
        }

        public Visibility VoiceStatusVisibility
        {
            get => _voiceStatusVisibility;
            set { _voiceStatusVisibility = value; RaisePropertyChanged(); }
        }

        public ICommand SendMessageCommand { get; }
        public ICommand ClearChatCommand { get; }
        public ICommand OpenSettingsCommand { get; }
        public ICommand ToggleVoiceCommand { get; }

        public ChatViewModel(ChatPanelDockable panel)
        {
            _panel = panel;

            SendMessageCommand = new RelayCommand(_ =>
            {
                if (!string.IsNullOrWhiteSpace(InputText))
                {
                    _panel.SendMessage(InputText);
                    InputText = "";
                }
            });

            ClearChatCommand = new RelayCommand(_ => _panel.ClearChat());

            OpenSettingsCommand = new RelayCommand(_ =>
            {
                var window = new SettingsWindow();
                window.ShowDialog();
            });

            ToggleVoiceCommand = new RelayCommand(_ =>
            {
                _panel.ToggleVoice();
            }, _ => VoiceAvailable);
        }

        public event PropertyChangedEventHandler PropertyChanged;

        protected virtual void RaisePropertyChanged([CallerMemberName] string propertyName = null)
        {
            PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(propertyName));
        }
    }

    /// <summary>
    /// Message model
    /// </summary>
    public class ChatMessage : INotifyPropertyChanged
    {
        private string _content;
        public string Role { get; set; }
        public string RoleDisplay => Role switch
        {
            "user" => "You",
            "assistant" => "AriA",
            "system" => "System",
            "tool" => "Tool",
            _ => Role
        };

        public string Content
        {
            get => _content;
            set { _content = value; RaisePropertyChanged(); }
        }

        public string Timestamp { get; set; }
        public string BackgroundColor { get; set; }
        public HorizontalAlignment HorizontalAlignment { get; set; }
        public string ToolName { get; set; }
        public string ToolStatus { get; set; }
        public Visibility ToolCallVisibility { get; set; } = Visibility.Collapsed;

        public event PropertyChangedEventHandler PropertyChanged;
        protected virtual void RaisePropertyChanged([CallerMemberName] string propertyName = null)
        {
            PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(propertyName));
        }
    }

    /// <summary>
    /// Simple relay command
    /// </summary>
    public class RelayCommand : ICommand
    {
        private readonly Action<object> _execute;
        private readonly Func<object, bool> _canExecute;

        public RelayCommand(Action<object> execute, Func<object, bool> canExecute = null)
        {
            _execute = execute;
            _canExecute = canExecute;
        }

        public bool CanExecute(object parameter) => _canExecute?.Invoke(parameter) ?? true;
        public void Execute(object parameter) => _execute(parameter);
        public event EventHandler CanExecuteChanged;
    }
}
