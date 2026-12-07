using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

class VoiceStudioLauncher
{
    [STAThread]
    static void Main()
    {
        try
        {
            string baseDir = AppDomain.CurrentDomain.BaseDirectory;
            string pythonw = Path.Combine(baseDir, ".venv", "Scripts", "pythonw.exe");
            string script = Path.Combine(baseDir, "desktop_app.py");

            if (!File.Exists(pythonw))
            {
                MessageBox.Show(
                    "Environment .venv belum ditemukan di folder Voice Studio.\nSilakan jalankan setup_and_run.bat terlebih dahulu.",
                    "Voice Studio",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Warning
                );
                return;
            }

            if (!File.Exists(script))
            {
                MessageBox.Show(
                    "File desktop_app.py tidak ditemukan di:\n" + baseDir,
                    "Voice Studio",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Error
                );
                return;
            }

            ProcessStartInfo psi = new ProcessStartInfo
            {
                FileName = pythonw,
                Arguments = "\"" + script + "\"",
                WorkingDirectory = baseDir,
                UseShellExecute = false,
                CreateNoWindow = true
            };
            Process.Start(psi);
        }
        catch (Exception ex)
        {
            MessageBox.Show(
                "Gagal menjalankan Voice Studio:\n" + ex.Message,
                "Voice Studio",
                MessageBoxButtons.OK,
                MessageBoxIcon.Error
            );
        }
    }
}
