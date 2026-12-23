# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

param([Parameter(Mandatory=$true)][string]$folder)
Add-Type -AssemblyName System.Drawing
$ErrorActionPreference = "Stop"
$paper="#f3f5f6"
$ink="#11253a"
$muted="#53697a"
$line="#c4ced8"
$teal="#006b68"

function New-ReviewBoard([int]$wide,[int]$tall) {
 $script:dib = [System.Drawing.Bitmap]::new($wide,$tall)
 $script:ctx = [System.Drawing.Graphics]::FromImage($dib)
 $ctx.Clear([System.Drawing.ColorTranslator]::FromHtml($paper))
 $ctx.SmoothingMode=[System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
 $ctx.InterpolationMode=[System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
 $ctx.TextRenderingHint=[System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
}
function Write-ReviewLabel($str,$x,$y,$size,$color=$ink,$style="Regular"){
 $f=[System.Drawing.Font]::new("Segoe UI",$size,[System.Drawing.FontStyle]::$style,[System.Drawing.GraphicsUnit]::Pixel)
 $brush=[System.Drawing.SolidBrush]::new([System.Drawing.ColorTranslator]::FromHtml($color))
 $ctx.DrawString([string]$str,$f,$brush,[float]$x,[float]$y)
 $f.Dispose()
 $brush.Dispose()
}
function Add-ReviewLine($x,$y,$u,$v,$col=$line,$weight=2){
 $pen=[System.Drawing.Pen]::new([System.Drawing.ColorTranslator]::FromHtml($col),$weight)
 $pen.StartCap=$pen.EndCap=[System.Drawing.Drawing2D.LineCap]::Round
 $ctx.DrawLine($pen,[float]$x,[float]$y,[float]$u,[float]$v)
 $pen.Dispose()
}
function Save-ReviewBoard($name){
 $dst=[System.IO.Path]::Combine((Resolve-Path $folder).Path,$name)
 $dib.Save($dst,[System.Drawing.Imaging.ImageFormat]::Png)
 $ctx.Dispose()
 $dib.Dispose()
}

function Add-Capture([string]$key,[int]$x,[int]$y,[int]$width=800,[int]$height=450){
 $original=[System.Drawing.Image]::FromFile((Resolve-Path "$folder/$key.png").Path)
 $ctx.DrawImage($original,[System.Drawing.Rectangle]::new($x,$y,$width,$height))
 $original.Dispose()
}

function New-ReviewPage($title,$caption,$prefix,$keys,$labels,$number){
 $n=[int]($keys.Count/2)
 New-ReviewBoard 1512 (158+474*$n)
 Write-ReviewLabel "OPENCOMBATSIM      /      F-5E TIGER II      /      49" 26 15 19 $teal Bold
 Write-ReviewLabel $number 1424 15 20 $teal Bold
 Write-ReviewLabel $title 25 43 39 $ink Bold
 Write-ReviewLabel $caption 27 96 21 $muted
 foreach($i in 0..($keys.Count-1)){
  $x=28+736*($i%2)
  $y=144+474*[math]::Floor($i/2)
  Add-Capture "$prefix/$($keys[$i])" $x $y 720 405
  Write-ReviewLabel $labels[$i] $x ($y+413) 22 $ink Bold
 }
 Add-ReviewLine 28 (140+474*$n) 1484 (140+474*$n)
}
New-ReviewPage "First impression" "1986 single-seat exterior    /    UE 5.9 editor    /    Full frames, matched aircraft" "UE" @('stance','rear','side','front') @('01    Flight line','02    Gear up','03    Port profile','04    Head on') '01'
Save-ReviewBoard 'First-look.png'
New-ReviewPage "Surface and fit" "UE 5.9 editor    /    Inspect the linked full-resolution captures at 100% before scoring" "UE" @('glance','deflected','gear','deck_raised','liner','cases') @('Canopy and cockpit','Wing and paint','Main gear and doors','Nose and gas deflectors','Intake and splitter','Exhaust and chute housing') '02'
Save-ReviewBoard 'Detail.png'
New-ReviewPage "Exterior motion" "Blender 5.3    /    Frames from the exported 46-second GLB    /    Times in seconds" "Motion" @('open','starter','nose','swing','controls','brakes','hinge','hook') @('02.6    Canopy raised','06.0    Starter door','12.5    Nose gear extended for hike','17.5    Main legs folding','26.9    Control surfaces','32.0    Speed brakes','42.0    Hook pivot','42.0    Hook on the tyre plane') '03'
Save-ReviewBoard 'Motion.png'
