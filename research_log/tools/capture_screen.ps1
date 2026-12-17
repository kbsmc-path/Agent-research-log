# Saves a PNG of the Herdr window (Windows Terminal) to Research_Log\screens\<date>\<time>_<tag>.png.
# Local only. The full screen is taken only with -FullScreen. Without a usable window nothing is saved:
# other windows may show private data.
param([string]$Tag = 'manual', [switch]$FullScreen, [string]$ProcessName = 'WindowsTerminal')
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type @'
using System; using System.Runtime.InteropServices;
public class Win {
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint flags);
  [DllImport("dwmapi.dll")] public static extern int DwmGetWindowAttribute(IntPtr h, int attr, out RECT r, int size);
}
'@
[Win]::SetProcessDPIAware() | Out-Null
$root = Split-Path -Parent $PSScriptRoot
$h = [IntPtr]::Zero
if (-not $FullScreen) {
  $p = Get-Process $ProcessName -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
  if (-not $p) { Write-Output "SKIPPED: no window of $ProcessName"; exit 0 }
  $h = $p.MainWindowHandle
}
$dir = Join-Path $root ("screens\" + (Get-Date -Format 'yyyy-MM-dd'))
New-Item -ItemType Directory -Force $dir | Out-Null
$path = Join-Path $dir ((Get-Date -Format 'HHmmss') + "_$Tag.png")

if ($h -ne [IntPtr]::Zero) {
  if ([Win]::IsIconic($h)) { Write-Output 'SKIPPED: window is minimized'; exit 0 }
  $r = New-Object Win+RECT
  [Win]::DwmGetWindowAttribute($h, 9, [ref]$r, 16) | Out-Null   # DWMWA_EXTENDED_FRAME_BOUNDS
  $w = $r.R - $r.L; $ht = $r.B - $r.T
  $bmp = New-Object System.Drawing.Bitmap $w, $ht
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $hdc = $g.GetHdc()
  $ok = [Win]::PrintWindow($h, $hdc, 2)                          # PW_RENDERFULLCONTENT: works when covered
  $g.ReleaseHdc($hdc)
  if (-not $ok) { $g.Dispose(); $bmp.Dispose(); Write-Output 'SKIPPED: the window did not draw itself'; exit 0 }
} else {
  $b = [System.Windows.Forms.SystemInformation]::VirtualScreen
  $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.CopyFromScreen($b.Left, $b.Top, 0, 0, $bmp.Size)
}
$bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
Write-Output $path
