# Claude Code status line: model + usage bar graphs. No jq needed.
$ErrorActionPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$raw = [Console]::In.ReadToEnd()
try { $j = $raw | ConvertFrom-Json } catch { $j = $null }

$esc = [char]27
$rst = "${esc}[0m"
$dim = "${esc}[2m"
$full = [string][char]0x2588
$empty = [string][char]0x2591

function Get-Color($p) {
  if ($p -gt 80) { return "${esc}[31m" }
  if ($p -ge 50) { return "${esc}[33m" }
  return "${esc}[32m"
}

function Get-Bar($label, $pct, $text) {
  # Bar drawn with background colours; $text (reset time) is written inside it.
  $w = 10
  if ($text) { $w = [math]::Max(10, $text.Length + 2) }
  $l = [int][math]::Floor(($w - $text.Length) / 2)
  $cells = ((' ' * $l) + $text).PadRight($w)
  if ($null -eq $pct) { return "$label ${esc}[100;97m${cells}${rst} ${dim}--${rst}" }
  $p = [math]::Max(0, [math]::Min(100, [double]$pct))
  $n = [int][math]::Round($p * $w / 100)
  $bg = if ($p -gt 80) { 41 } elseif ($p -ge 50) { 43 } else { 42 }
  $c = Get-Color $p
  $bar = "${esc}[${bg};30m" + $cells.Substring(0, $n) + "${esc}[100;97m" + $cells.Substring($n) + $rst
  return "$label $bar ${c}$([math]::Round($p))%${rst}"
}

function Get-Reset($w) {
  if ($null -eq $w -or $null -eq $w.resets_at) { return '' }
  $t = [DateTimeOffset]::FromUnixTimeSeconds([int64]$w.resets_at).LocalDateTime
  $fmt = if ($t.Date -eq (Get-Date).Date) { 'HH:mm' } else { 'ddd HH:mm' }
  return $t.ToString($fmt, [System.Globalization.CultureInfo]::InvariantCulture)
}

# Model
$model = 'Claude'
if ($j -and $j.model -and $j.model.display_name) { $model = [string]$j.model.display_name }

# Context window
$ctx = $null
if ($j -and $j.context_window) {
  $cw = $j.context_window
  if ($null -ne $cw.used_percentage) { $ctx = [double]$cw.used_percentage }
  elseif ($cw.current_usage -and $cw.context_window_size) {
    $u = $cw.current_usage
    $tok = [double]($u.input_tokens + $u.cache_creation_input_tokens + $u.cache_read_input_tokens)
    $ctx = $tok * 100 / [double]$cw.context_window_size
  }
}

$line1 = "${esc}[36m$model${rst}  " + (Get-Bar 'ctx' $ctx '')

# Rate limits (only when provided)
$parts = @()
if ($j -and $j.rate_limits) {
  $rl = $j.rate_limits
  if ($rl.five_hour -and $null -ne $rl.five_hour.used_percentage) {
    $parts += Get-Bar '5h' $rl.five_hour.used_percentage (Get-Reset $rl.five_hour)
  }
  if ($rl.seven_day -and $null -ne $rl.seven_day.used_percentage) {
    $parts += Get-Bar '7d' $rl.seven_day.used_percentage (Get-Reset $rl.seven_day)
  }
  if ($rl.spend_limit -and $null -ne $rl.spend_limit.used_percentage) {
    $parts += Get-Bar 'spend' $rl.spend_limit.used_percentage (Get-Reset $rl.spend_limit)
  }
}

$out = $line1
if ($parts.Count -gt 0) { $out += '  ' + ($parts -join '  ') }
[Console]::Out.Write($out + "`n")
