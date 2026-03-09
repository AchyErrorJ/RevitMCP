using System;
using System.Collections.ObjectModel;
using System.ComponentModel;
using System.Runtime.CompilerServices;
using System.Text;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Threading;
using AriA.WebSocket;

namespace AriA.Panels
{
    /// <summary>
    /// Chat panel UserControl for AriA
    /// </summary>
    public partial class ChatPanel : UserControl, INotifyPropertyChanged
    {
        private GatewayClient _client;
        private Dispatcher _dispatcher;
        private StringBuilder _streamBuilder;

        public ObservableCollection<ChatMessage> Messages { get; set; }
        public ChatViewModel ViewModel { get; set; }

        public ChatPanel()
        {
            InitializeComponent();
            _dispatcher = Dispatcher.CurrentDispatcher;
            _streamBuilder = new StringBuilder();

            Messages = new ObservableCollection<ChatMessage>();
            ViewModel = new ChatViewModel(this);
            DataContext = ViewModel;

            InitializeClient();
        }

        private void InitializeClient()
        {
            var settings = Settings.Load();
            _client = new GatewayClient(settings.GatewayUrl, settings.SessionId, settings.GatewayToken);

            _client.OnConnected += () => _dispatcher.Invoke(new Action(() =>
            {
                ViewModel.ConnectionStatus = "Connected";
                ViewModel.ConnectionStatusColor = new SolidColorBrush(Colors.Green);
            }));

            _client.OnDisconnected += (reason) => _dispatcher.Invoke(new Action(() =>
            {
                ViewModel.ConnectionStatus = "Disconnected";
                ViewModel.ConnectionStatusColor = new SolidColorBrush(Colors.Red);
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

        private void OnInputKeyDown(object sender, KeyEventArgs e)
        {
            if (e.Key == Key.Enter && !Keyboard.Modifiers.HasFlag(ModifierKeys.Shift))
            {
                e.Handled = true;
                SendMessage();
            }
        }

        public void SendMessage(string message = null)
        {
            if (message == null)
                message = ViewModel.InputText;

            if (string.IsNullOrWhiteSpace(message))
                return;

            Messages.Add(new ChatMessage
            {
                Role = "user",
                Content = message,
                Timestamp = DateTime.Now.ToString("HH:mm:ss")
            });

            ViewModel.InputText = "";
            ScrollToBottom();

            if (_client != null && _client.IsConnected)
            {
                _client.SendMessageAsync(message);
            }
            else
            {
                Messages.Add(new ChatMessage
                {
                    Role = "system",
                    Content = "Not connected to gateway",
                    Timestamp = DateTime.Now.ToString("HH:mm:ss")
                });
            }
        }

        public void ClearChat()
        {
            Messages.Clear();
        }

        private void ScrollToBottom()
        {
            ScrollViewer scroller = FindName("MessagesScroller") as ScrollViewer;
            if (scroller != null)
            {
                scroller.ScrollToEnd();
            }
        }

        public event PropertyChangedEventHandler PropertyChanged;

        protected virtual void RaisePropertyChanged([CallerMemberName] string propertyName = null)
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

        public string BackgroundColor
        {
            get
            {
                switch (_role)
                {
                    case "user": return "#007ACC";
                    case "assistant": return "#3C3C3C";
                    case "system": return "#8B0000";
                    default: return "#3C3C3C";
                }
            }
        }

        public HorizontalAlignment HorizontalAlignment
        {
            get { return _role == "user" ? HorizontalAlignment.Right : HorizontalAlignment.Left; }
        }

        public Visibility ToolCallVisibility
        {
            get { return Visibility.Collapsed; }
        }

        public string ToolName
        {
            get { return ""; }
        }

        public string ToolStatus
        {
            get { return ""; }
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
    /// ViewModel for binding
    /// </summary>
    public class ChatViewModel : INotifyPropertyChanged
    {
        private ChatPanel _panel;
        private string _inputText;
        private string _connectionStatus = "Disconnected";
        private Brush _connectionStatusColor;

        public ChatViewModel(ChatPanel panel)
        {
            _panel = panel;
            _connectionStatusColor = new SolidColorBrush(Colors.Red);

            SendMessageCommand = new RelayCommand(delegate(object obj)
            {
                if (!string.IsNullOrWhiteSpace(InputText))
                {
                    _panel.SendMessage(InputText);
                    InputText = "";
                }
            });

            ClearChatCommand = new RelayCommand(delegate(object obj)
            {
                _panel.ClearChat();
            });

            OpenSettingsCommand = new RelayCommand(delegate(object obj)
            {
                SettingsWindow window = new SettingsWindow();
                window.ShowDialog();
            });

            ToggleVoiceCommand = new RelayCommand(delegate(object obj)
            {
                // Voice not available in this version
            });
        }

        public string InputText
        {
            get { return _inputText; }
            set { _inputText = value; RaisePropertyChanged(); }
        }

        public string ConnectionStatus
        {
            get { return _connectionStatus; }
            set { _connectionStatus = value; RaisePropertyChanged(); }
        }

        public Brush ConnectionStatusColor
        {
            get { return _connectionStatusColor; }
            set { _connectionStatusColor = value; RaisePropertyChanged(); }
        }

        public int SelectionCount { get; set; }
        public bool IsListening { get; set; }
        public bool VoiceAvailable
        {
            get { return false; }
        }
        public string VoiceStatus
        {
            get { return ""; }
        }
        public Visibility VoiceStatusVisibility
        {
            get { return Visibility.Collapsed; }
        }

        public ICommand SendMessageCommand { get; set; }
        public ICommand ClearChatCommand { get; set; }
        public ICommand OpenSettingsCommand { get; set; }
        public ICommand ToggleVoiceCommand { get; set; }

        public event PropertyChangedEventHandler PropertyChanged;

        protected void RaisePropertyChanged([CallerMemberName] string propertyName = null)
        {
            PropertyChangedEventHandler handler = PropertyChanged;
            if (handler != null)
                handler(this, new PropertyChangedEventArgs(propertyName));
        }
    }

    /// <summary>
    /// Simple ICommand implementation
    /// </summary>
    public class RelayCommand : ICommand
    {
        private readonly Action<object> _execute;
        private readonly Func<object, bool> _canExecute;

        public RelayCommand(Action<object> execute)
            : this(execute, null)
        {
        }

        public RelayCommand(Action<object> execute, Func<object, bool> canExecute)
        {
            _execute = execute;
            _canExecute = canExecute;
        }

        public bool CanExecute(object parameter)
        {
            if (_canExecute != null)
                return _canExecute(parameter);
            return true;
        }

        public void Execute(object parameter)
        {
            if (_execute != null)
                _execute(parameter);
        }

        public event EventHandler CanExecuteChanged;

        public void RaiseCanExecuteChanged()
        {
            EventHandler handler = CanExecuteChanged;
            if (handler != null)
                handler(this, EventArgs.Empty);
        }
    }
}
