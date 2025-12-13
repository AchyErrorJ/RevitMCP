using Microsoft.Win32;
using System.Windows;
using System.Windows.Media;
using Color = System.Windows.Media.Color;


namespace RevitMCP
{
    public static class ThemeHelper
    {
        public static bool IsDarkModeEnabled()
        {
            try
            {
                using (var key = Registry.CurrentUser.OpenSubKey(
                    @"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"))
                {
                    if (key != null)
                    {
                        var value = key.GetValue("AppsUseLightTheme");
                        if (value != null)
                        {
                            return (int)value == 0;
                        }
                    }
                }
            }
            catch { }
            return false;
        }

        public static void ApplyTheme(Window window)
        {
            if (IsDarkModeEnabled())
            {
                ApplyDarkTheme(window);
            }
        }

        private static void ApplyDarkTheme(Window window)
        {
            var darkBg = new SolidColorBrush(Color.FromRgb(32, 32, 32));
            var darkFg = new SolidColorBrush(Color.FromRgb(240, 240, 240));
            var darkControlBg = new SolidColorBrush(Color.FromRgb(45, 45, 45));
            var darkBorder = new SolidColorBrush(Color.FromRgb(60, 60, 60));

            window.Background = darkBg;
            ApplyToChildren(window, darkBg, darkFg, darkControlBg, darkBorder);
        }

        private static void ApplyToChildren(DependencyObject parent,
            SolidColorBrush darkBg, SolidColorBrush darkFg,
            SolidColorBrush darkControlBg, SolidColorBrush darkBorder)
        {
            int childCount = VisualTreeHelper.GetChildrenCount(parent);

            for (int i = 0; i < childCount; i++)
            {
                var child = VisualTreeHelper.GetChild(parent, i);

                switch (child)
                {
                    case System.Windows.Controls.TextBlock tb:
                        tb.Foreground = darkFg;
                        break;
                    case System.Windows.Controls.Label lbl:
                        lbl.Foreground = darkFg;
                        break;
                    case System.Windows.Controls.TextBox txt:
                        txt.Background = darkControlBg;
                        txt.Foreground = darkFg;
                        txt.BorderBrush = darkBorder;
                        break;
                    case System.Windows.Controls.PasswordBox pwd:
                        pwd.Background = darkControlBg;
                        pwd.Foreground = darkFg;
                        pwd.BorderBrush = darkBorder;
                        break;
                    case System.Windows.Controls.ComboBox cmb:
                        cmb.Background = darkControlBg;
                        cmb.Foreground = darkFg;
                        cmb.BorderBrush = darkBorder;
                        break;
                    case System.Windows.Controls.Button btn:
                        btn.Background = darkControlBg;
                        btn.Foreground = darkFg;
                        btn.BorderBrush = darkBorder;
                        break;
                    case System.Windows.Controls.Panel panel:
                        panel.Background = darkBg;
                        break;
                }

                ApplyToChildren(child, darkBg, darkFg, darkControlBg, darkBorder);
            }
        }
    }
}