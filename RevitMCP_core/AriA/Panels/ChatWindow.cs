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
    /// Chat window for AriA - created entirely in code
    /// </summary>
    public class ChatWindow : Window, INotifyPropertyChanged
    {
        private GatewayClient _client;
        private Dispatcher _dispatcher;
        private StringBuilder _streamBuilder;
        private TextBox _inputTextBox;
        private ItemsControl _messagesControl;
        private ScrollViewer _scrollViewer;

        public ObservableCollection<ChatMessage> Messages { get; set; }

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

            // Header
            Border headerBorder = new Border
            {
                Background = new SolidColorBrush(Color.FromRgb(45, 45, 48)),
                Padding = new Thickness(10, 5, 0, 0)
            };
            TextBlock headerText = new TextBlock
            {
                Text = "AriA - AI Assistant for Revit",
                Foreground = Brushes.White,
                FontWeight = FontWeights.SemiBold,
                FontSize = 16
            };
            headerBorder.Child = headerText;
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
            var settings = Settings.Load();
            _client = new GatewayClient(settings.GatewayUrl, settings.SessionId);

            _client.OnConnected += () => _dispatcher.Invoke(new Action(() =>
            {
                this.Title = "AriA - Connected";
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
}
