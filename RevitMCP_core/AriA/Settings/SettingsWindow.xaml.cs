using System.Windows;

namespace AriA
{
    public partial class SettingsWindow : Window
    {
        private Settings _settings;

        public SettingsWindow()
        {
            InitializeComponent();
            _settings = Settings.Load();
            DataContext = _settings;
        }

        private void OnSaveClick(object sender, RoutedEventArgs e)
        {
            _settings.Save();
            DialogResult = true;
            Close();
        }

        private void OnCancelClick(object sender, RoutedEventArgs e)
        {
            DialogResult = false;
            Close();
        }
    }
}
