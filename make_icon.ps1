Add-Type -AssemblyName System.Drawing

$size = 256
$bmp = New-Object System.Drawing.Bitmap $size, $size
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
$g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic

# Background - Rounded Rectangle / Dark Industrial Metallic
$bgBrush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255, 17, 24, 39)) # #111827
$g.FillRectangle($bgBrush, 0, 0, $size, $size)

# Outer Border / Accent (Cyan / Speedio Blue #0ea5e9)
$borderPen = New-Object System.Drawing.Pen ([System.Drawing.Color]::FromArgb(255, 14, 165, 233)), 8
$g.DrawRectangle($borderPen, 6, 6, $size - 13, $size - 13)

# Inner Subtle Grid / Tech Accent
$gridPen = New-Object System.Drawing.Pen ([System.Drawing.Color]::FromArgb(40, 56, 189, 248)), 1
for ($i = 20; $i -lt $size; $i += 20) {
    $g.DrawLine($gridPen, $i, 10, $i, $size - 10)
    $g.DrawLine($gridPen, 10, $i, $size - 10, $i)
}

# --- Signal Light Tower on Top ---
# Pole
$poleBrush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255, 148, 163, 184))
$g.FillRectangle($poleBrush, 124, 16, 8, 18)

# Red, Amber, Green lenses
$redBrush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255, 239, 68, 68))
$amberBrush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255, 245, 158, 11))
$greenBrush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255, 34, 197, 94))

$g.FillEllipse($redBrush, 122, 14, 12, 10)
$g.FillEllipse($amberBrush, 122, 23, 12, 10)
$g.FillEllipse($greenBrush, 122, 32, 12, 10)

# --- CNC Machine Enclosure ---
# Machine Body (Main cabinet)
$bodyBrush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255, 226, 232, 240)) # Light machine silver/gray
$g.FillRectangle($bodyBrush, 48, 46, 160, 130)

# Machine Shadow/Trim at edges
$trimBrush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255, 100, 116, 139))
$g.FillRectangle($trimBrush, 48, 46, 160, 8)
$g.FillRectangle($trimBrush, 48, 168, 160, 8)

# Machine Window (Viewing door)
$winBrush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255, 15, 23, 42)) # Deep tinted glass
$g.FillRectangle($winBrush, 64, 58, 128, 106)
$winBorderPen = New-Object System.Drawing.Pen ([System.Drawing.Color]::FromArgb(255, 56, 189, 248)), 3
$g.DrawRectangle($winBorderPen, 64, 58, 128, 106)

# Inside Window: Spindle Head / Casting
$spindleBrush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255, 148, 163, 184))
$g.FillRectangle($spindleBrush, 116, 58, 24, 30)

# Tool Holder (Taper / BT30)
$holderBrush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255, 203, 213, 225))
$holderPts = @(
    (New-Object System.Drawing.Point 118, 88),
    (New-Object System.Drawing.Point 138, 88),
    (New-Object System.Drawing.Point 132, 108),
    (New-Object System.Drawing.Point 124, 108)
)
$g.FillPolygon($holderBrush, $holderPts)

# Endmill Tool (Fluted bit glowing cyan)
$toolBrush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255, 56, 189, 248))
$g.FillRectangle($toolBrush, 126, 108, 4, 22)

# Machine Table / Vise
$tableBrush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255, 71, 85, 105))
$g.FillRectangle($tableBrush, 76, 146, 104, 14)
$viseBrush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255, 148, 163, 184))
$g.FillRectangle($viseBrush, 106, 136, 44, 10)

# --- Lower Banner: "SPEEDIO" text ---
$bannerBrush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255, 14, 165, 233)) # Electric cyan banner
$g.FillRectangle($bannerBrush, 24, 186, 208, 48)

$font = [System.Drawing.Font]::new("Arial Black", [float]20, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
$textBrush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::White)
$sf = New-Object System.Drawing.StringFormat
$sf.Alignment = [System.Drawing.StringAlignment]::Center
$sf.LineAlignment = [System.Drawing.StringAlignment]::Center
$rect = New-Object System.Drawing.RectangleF 24, 186, 208, 48
$g.DrawString("SPEEDIO", $font, $textBrush, $rect, $sf)

# Subtitle / Accent: "C00 MONITOR"
$subFont = [System.Drawing.Font]::new("Segoe UI", [float]11, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
$subBrush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255, 148, 163, 184))
$subRect = New-Object System.Drawing.RectangleF 0, 236, 256, 16
$g.DrawString("C00 CNC MONITOR", $subFont, $subBrush, $subRect, $sf)

$g.Dispose()

# Save as ICO
$hIcon = $bmp.GetHicon()
$icon = [System.Drawing.Icon]::FromHandle($hIcon)
$icoPath = Join-Path (Get-Location) "speedio.ico"
$fs = [System.IO.File]::Create($icoPath)
$icon.Save($fs)
$fs.Close()
$bmp.Dispose()

Write-Output "ICO saved: $icoPath"
