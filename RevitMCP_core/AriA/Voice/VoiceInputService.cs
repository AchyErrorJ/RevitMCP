using System;
using System.Speech.Recognition;
using System.Threading.Tasks;
using System.Globalization;

namespace AriA.Voice
{
    /// <summary>
    /// Voice input service using Windows Speech Recognition
    /// </summary>
    public class VoiceInputService : IDisposable
    {
        private SpeechRecognitionEngine _recognizer;
        private bool _isListening;
        private DictationGrammar _dictationGrammar;

        public event Action<string> OnSpeechRecognized;
        public event Action<string> OnSpeechHypothesized;
        public event Action OnListeningStarted;
        public event Action OnListeningStopped;
        public event Action<string> OnError;

        public bool IsListening => _isListening;
        public bool IsAvailable { get; private set; }

        public VoiceInputService()
        {
            InitializeRecognizer();
        }

        private void InitializeRecognizer()
        {
            try
            {
                // Try to get the default speech recognizer
                var recognizerInfo = GetRecognizerInfo();
                if (recognizerInfo == null)
                {
                    IsAvailable = false;
                    OnError?.Invoke("No speech recognizer found. Please install Windows Speech Recognition.");
                    return;
                }

                _recognizer = new SpeechRecognitionEngine(recognizerInfo);
                _recognizer.SetInputToDefaultAudioDevice();

                // Create dictation grammar for free-form input
                _dictationGrammar = new DictationGrammar();
                _dictationGrammar.Name = "Default Dictation";
                _recognizer.LoadGrammar(_dictationGrammar);

                // Wire up events
                _recognizer.SpeechRecognized += OnSpeechRecognizedHandler;
                _recognizer.SpeechHypothesized += OnSpeechHypothesizedHandler;
                _recognizer.RecognizeCompleted += OnRecognizeCompletedHandler;

                IsAvailable = true;
            }
            catch (Exception ex)
            {
                IsAvailable = false;
                OnError?.Invoke($"Failed to initialize speech recognition: {ex.Message}");
            }
        }

        private RecognizerInfo GetRecognizerInfo()
        {
            // Try to find a recognizer for the current UI language
            string culture = CultureInfo.CurrentUICulture.Name;

            foreach (RecognizerInfo info in SpeechRecognitionEngine.InstalledRecognizers())
            {
                // Prefer recognizer matching current culture
                if (info.Culture.Name.Equals(culture, StringComparison.OrdinalIgnoreCase))
                {
                    return info;
                }
            }

            // Fall back to first available recognizer
            return SpeechRecognitionEngine.InstalledRecognizers().Count > 0
                ? SpeechRecognitionEngine.InstalledRecognizers()[0]
                : null;
        }

        public void StartListening()
        {
            if (!IsAvailable || _isListening) return;

            try
            {
                _isListening = true;
                _recognizer.RecognizeAsync(RecognizeMode.Multiple);
                OnListeningStarted?.Invoke();
            }
            catch (Exception ex)
            {
                _isListening = false;
                OnError?.Invoke($"Failed to start listening: {ex.Message}");
            }
        }

        public void StopListening()
        {
            if (!IsAvailable || !_isListening) return;

            try
            {
                _isListening = false;
                _recognizer.RecognizeAsyncStop();
                OnListeningStopped?.Invoke();
            }
            catch (Exception ex)
            {
                OnError?.Invoke($"Failed to stop listening: {ex.Message}");
            }
        }

        public void ToggleListening()
        {
            if (_isListening)
                StopListening();
            else
                StartListening();
        }

        private void OnSpeechRecognizedHandler(object sender, SpeechRecognizedEventArgs e)
        {
            if (e.Result != null && !string.IsNullOrWhiteSpace(e.Result.Text))
            {
                string text = e.Result.Text;
                float confidence = e.Result.Confidence;

                // Only accept if confidence is reasonable
                if (confidence > 0.5f)
                {
                    OnSpeechRecognized?.Invoke(text);
                }
            }
        }

        private void OnSpeechHypothesizedHandler(object sender, SpeechHypothesizedEventArgs e)
        {
            if (e.Result != null && !string.IsNullOrWhiteSpace(e.Result.Text))
            {
                OnSpeechHypothesized?.Invoke(e.Result.Text);
            }
        }

        private void OnRecognizeCompletedHandler(object sender, RecognizeCompletedEventArgs e)
        {
            // Auto-restart if we're supposed to keep listening
            if (_isListening && !e.Cancelled && e.Error == null)
            {
                try
                {
                    _recognizer.RecognizeAsync(RecognizeMode.Multiple);
                }
                catch { }
            }
        }

        public void Dispose()
        {
            StopListening();
            _recognizer?.Dispose();
        }
    }

    /// <summary>
    /// Grammar-based voice commands for Revit actions
    /// </summary>
    public class RevitCommandGrammar
    {
        private SpeechRecognitionEngine _commandRecognizer;
        private VoiceInputService _parent;

        public RevitCommandGrammar(VoiceInputService parent)
        {
            _parent = parent;
            InitializeCommandGrammar();
        }

        private void InitializeCommandGrammar()
        {
            try
            {
                _commandRecognizer = new SpeechRecognitionEngine();
                _commandRecognizer.SetInputToDefaultAudioDevice();

                // Build grammar for common Revit commands
                var builder = new GrammarBuilder();

                // Commands: "Create a wall", "Place door", etc.
                Choices actionChoices = new Choices(
                    "create", "add", "place", "insert", "delete", "remove",
                    "list", "show", "select", "dimension", "tag"
                );

                Choices objectChoices = new Choices(
                    "wall", "walls", "door", "doors", "window", "windows",
                    "room", "rooms", "level", "levels", "grid", "grids",
                    "column", "columns", "beam", "beams", "floor", "floors",
                    "roof", "roofs", "sheet", "sheets", "view", "views"
                );

                Choices modifierChoices = new Choices(
                    "exterior", "interior", "partition", "on", "in",
                    "first floor", "second floor", "level one", "level two"
                );

                builder.Append(actionChoices);
                builder.Append(Optional(modifierChoices));
                builder.Append(objectChoices);
                builder.Append(Optional(modifierChoices));

                Grammar grammar = new Grammar(builder);
                grammar.Name = "RevitCommands";

                _commandRecognizer.LoadGrammar(grammar);
                _commandRecognizer.SpeechRecognized += (s, e) =>
                {
                    if (e.Result.Confidence > 0.7f)
                    {
                        _parent.OnSpeechRecognized?.Invoke(e.Result.Text);
                    }
                };
            }
            catch { }
        }

        private GrammarBuilder Optional(Choices choices)
        {
            var builder = new GrammarBuilder();
            builder.Append(choices, 0, 1);
            return builder;
        }
    }
}
