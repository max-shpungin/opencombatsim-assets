# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
# Assemble local contact sheets from the signed editor frames. No color edits.
param([switch]$Flaps)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Drawing
$task = Split-Path -Parent $PSScriptRoot
$work = Join-Path $task '_renders/pass3'
$out = Join-Path $work 'review'
[void][IO.Directory]::CreateDirectory($out)
$data = Get-Content -Raw -LiteralPath (Join-Path $work 'decoded-results.json') | ConvertFrom-Json
if ((Get-FileHash -LiteralPath (Join-Path $work 'decoded-frames.json')).Hash -ne $data.frames_sha256) {throw 'Frame journal changed'}
$raw = Join-Path $task $data.folder
$frames = Get-Content -Raw -LiteralPath (Join-Path $work 'decoded-frames.json') | ConvertFrom-Json
$levels = (Get-Content -Raw -LiteralPath (Join-Path $work 'installed-validate.json') | ConvertFrom-Json).levels
$white='#F4F6F4'
$mint='#8DD4CF'
$dim='#AAB9C4'
$orange='#F0C084'
$line='#35505C'
$bg='#111C24'
function New-Sheet([int]$width, [int]$height) {
    $script:sheet = [Drawing.Bitmap]::new($width,$height,[Drawing.Imaging.PixelFormat]::Format24bppRgb)
    $script:g = [Drawing.Graphics]::FromImage($sheet)
    $g.Clear([Drawing.ColorTranslator]::FromHtml($bg))
    $g.TextRenderingHint = [Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $g.PixelOffsetMode = [Drawing.Drawing2D.PixelOffsetMode]::Half
}
function Add-Rule($x,$y,$w,$h,$color) {
    $b = [Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml($color))
    $g.FillRectangle($b,[int]$x,[int]$y,[int]$w,[int]$h)
    $b.Dispose()
}
function Add-Caption($label,$x,$y,$pt,$color,$style='plain',$align='left') {
    $fontName = switch ($style){'mono' {'Consolas'} 'bold' {'Segoe UI Semibold'} default {'Segoe UI'}}
    $font = [Drawing.Font]::new($fontName,$pt,[Drawing.FontStyle]::Regular,[Drawing.GraphicsUnit]::Pixel)
    $b = [Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml($color))
    if($align -eq 'right'){$x -= $g.MeasureString([string]$label,$font).Width}
    if($align -eq 'center'){$x -= $g.MeasureString([string]$label,$font).Width/2}
    $g.DrawString([string]$label,$font,$b,[float]$x,[float]$y)
    $font.Dispose()
    $b.Dispose()
}
function Add-View($name,$x,$y,$w,$h,$sx=0,$sy=0,$sw=1920,$sh=1080) {
    $file = Join-Path $raw ($name+'.png')
    if ((Get-FileHash -LiteralPath $file).Hash -ne $frames.$name.sha256) { throw "Changed UE view $name" }
    $im = [Drawing.Image]::FromFile($file)
    if($w -eq $sw -and $h -eq $sh -or $sw -lt $w){
        $g.InterpolationMode = [Drawing.Drawing2D.InterpolationMode]::NearestNeighbor
    } else {
        $g.InterpolationMode = [Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    }
    $rect = [Drawing.Rectangle]::new($x,$y,$w,$h)
    $g.DrawImage($im,$rect,[int]$sx,[int]$sy,[int]$sw,[int]$sh,[Drawing.GraphicsUnit]::Pixel)
    $im.Dispose()
}
function Add-Header($title,$note) {
    Add-Rule 40 33 32 4 $mint
    Add-Caption 'OPENCOMBATSIM   /   P-12e     F-5E TIGER II    1986   IHQ' 85 24 18 $mint 'mono'
    $label = if ($Flaps) {'UE 5.9   /   NATIVE IMPORT    /    MAPS UNBOUND'} else {'UE 5.9   /   INTERCHANGE     +     DECODED MAPS'}
    Add-Caption $label ($sheet.Width-40) 24 18 $dim 'mono' 'right'
    Add-Caption $title 36 53 37 $white 'bold'
    Add-Caption $note ($sheet.Width-40) 72 19 $dim 'plain' 'right'
    Add-Rule 40 117 ($sheet.Width-80) 1 $line
}
function Save-Sheet($name,$note) {
    Add-Rule 40 ($sheet.Height-62) ($sheet.Width-80) 1 $line
    Add-Caption $note 38 ($sheet.Height-49) 19 $dim
    $sheet.Save((Join-Path $out ($name+'.png')),[Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose()
    $sheet.Dispose()
}
if ($Flaps) {
    $probe = Get-Content -Raw -LiteralPath (Join-Path $work 'native_flaps.json') | ConvertFrom-Json
    $raw = Join-Path $task $probe.run
    $proof = Get-Content -Raw -LiteralPath (Join-Path $work 'flaps.json') | ConvertFrom-Json
    if ((Get-FileHash -LiteralPath (Join-Path $raw 'run.json')).Hash -ne $proof.native_run_sha256) { throw 'Flap run changed' }
    $frames = $proof.frames
    $keys = @('le_L','le_R','te_L','te_R')
    $titles = @('Left leading edge','Right leading edge','Left trailing edge','Right trailing edge')
    $names = @('LeadingEdgeFlap_L','LeadingEdgeFlap_R','TrailingEdgeFlap_L','TrailingEdgeFlap_R')
    for ($i=0; $i -lt 4; $i++) {
        New-Sheet 1784 1434
        Add-Header "LOD$i   /   Flap travel" 'Fixed camera per row    /    Gear stowed    /    42 deg horizontal field of view'
        for ($r=0; $r -lt 4; $r++) {
            $y = 133+308*$r
            $part = $names[$r]
            $row = $proof.levels[$i].joints.$part
            Add-Caption $titles[$r] 38 $y 22 $white 'bold'
            Add-Caption ("{0} triangles   /   {1:N1} mm" -f $row.triangles,$row.max_travel_mm) 596 ($y+3) 17 $dim 'mono' 'right'
            for ($c=0; $c -lt 3; $c++) {
                $x = 40+572*$c
                $id = '{0}_{1}_{2}' -f $keys[$r],$i,@('rest','down','reset')[$c]
                $deg = $frames.$id.measured_degrees.$part
                $caption = '{0}   /   {1:0} deg' -f @('Neutral','Deflected','Reset')[$c],$deg
                if ($c -gt 0) {
                    $color = if ($c -eq 1) {$mint} else {$dim}
                    Add-Caption $caption ($x-2) ($y+2) 19 $color 'mono'
                }
                Add-View $id $x ($y+37) 560 252 0 108 1920 864
            }
        }
        Save-Sheet ("Flaps-LOD"+$i) 'Neutral at left. Angles come from UE bone transforms. Travel is the maximum indexed vertex displacement. Only the four flaps move.'
    }
    return
}
function Write-Aspect($name,$title,$tag,$note) {
    New-Sheet 1632 1194
    Add-Header $title $note
    for ($i=0; $i -lt 4; $i++){
        $x=40+784*($i%2)
        $y=141+492*[Math]::Floor($i/2)
        $c=if($i -eq 0){$mint} else {$white}
        $n=$levels[$i]
        Add-Caption "LOD$i" ($x-2) ($y-3) 23 $c 'bold'
        Add-Caption ('{0:N0} tris   /   {1} sections' -f $n.triangles,$n.primitives) ($x+768) ($y+2) 19 $dim 'mono' 'right'
        Add-View ($tag+$i) $x ($y+34) 768 432
    }
    Save-Sheet $name 'Same lens, pose and lighting. All four levels are held close for inspection. LOD0 is the approved master.'
}
Write-Aspect 'Airframes' 'Matched airframes' 'quarter' 'Parked    /    16.5 m    /    54 deg horizontal field of view'
Write-Aspect 'Station-fit' 'Station fit' 'loaded' 'Amber volumes are the seven clearance gauges'
Write-Aspect 'Underside' 'Underside and hinge lines' 'flight' 'Gear stowed    /    No gauges    /    54 deg horizontal field of view'

function Write-Pairs($name,$title,$tag,$extra) {
    $cw=648
    $ch=288
    New-Sheet 1400 1280
    Add-Header $title '1920 x 1080     /     60 deg horizontal     /     daylight'
    for ($k=1; $k -le 3; $k++) {
        $pair=$data.matched | Where-Object {$_.pair -eq $k -and $_.view -eq $tag}
        $y=140+356*($k-1)
        $mag=if ($extra) {@(1,3,8)[$k-1]} else {1}
        $scale=if ($mag -gt 1) {"$($mag)x pixel enlargement"} else {'1:1 pixel crop'}
        $s=$pair.size_px[0][0]
        $switch=("{0:N2} m    /    screen {1:N3}    /    {2:N0} px wide    /    {3}" -f $pair.meters,$pair.screen,$s,$scale)
        Add-Caption $switch 700 ($y+3) 18 $dim 'mono' 'center'
        $sw=$cw/$mag
        $sh=$ch/$mag
        for ($j=0; $j -lt 2; $j++){
            $x=40+672*$j
            $id=$pair.frames[$j]
            $level=$frames.$id.lod
            $sx=[Math]::Round(($pair.rect[0]+$pair.rect[2]-$sw)/2)
            $sy=[Math]::Round(($pair.rect[1]+$pair.rect[3]-$sh)/2)
            if($tag -eq 'fit'){$sx=[Math]::Round(960-$sw/2);$sy=[Math]::Round(540-$sh/2)}
            Add-View $id $x ($y+36) $cw $ch $sx $sy $sw $sh
            if ($j -eq 0) {Add-Caption "LOD$level" 38 ($y-4) 22 $mint 'bold'}
            else {Add-Caption "LOD$level" 1360 ($y-4) 22 $mint 'bold' 'right'}
        }
    }
    Save-Sheet $name 'Each pair shares one camera and one control pose at the switch distance. Pixel widths describe the aircraft alone.'
}
Write-Pairs 'Switches' 'At the three switches' 'side' $true
Write-Pairs 'Switches-1to1' 'At display size' 'rake' $false
Write-Pairs 'Forward' 'Nose, intake and stance' 'slot' $true

# Six unforced range samples, each a central crop on the original 1:1 grid.
New-Sheet 1544 1104
Add-Header 'Range and station fit' 'Display at 100%    /    1920 × 1080    /    60 deg horizontal'
for ($r=0; $r -lt 3; $r++) {
    $distance = @(50,300,2000)[$r]
    $y = 134 + 300*$r
    for ($c=0; $c -lt 2; $c++) {
        $x = 40 + 744*$c
        $id = 'sample_{0}_{1}' -f @('side','approach')[$c],$distance
        $row = $data.samples.$id
        if ($row.lod -ne $row.selector -or $row.force -ne $null) {throw 'Unexpected forced level'}
        $view = @('Clean','Seven gauges')[$c]
        $width = [math]::Round($row.span_px[0])
        Add-Caption ("{0:N0} m    /    LOD{1}" -f $distance,$row.lod) ($x-2) $y 21 $white 'bold'
        Add-Caption ("$view    /    $width px") ($x+722) ($y+2) 18 $mint 'mono' 'right'
        Add-View $id $x ($y+35) 720 246 600 417 720 246
    }
}
Save-Sheet 'Ranges' 'Each crop is 720 × 246 original pixels. Width excludes gauges. The editor chose each level from the common parked bounds.'

function Write-Diagnostics($name,$title,$note,$labels,$keys,$footer) {
    New-Sheet 1544 1582
    Add-Header $title $note
    for ($i=0; $i -lt 6; $i++){
        $x=40+744*($i%2)
        $y=135+460*[Math]::Floor($i/2)
        Add-Caption $labels[$i] ($x-2) $y 20 $white 'bold'
        Add-View $keys[$i] $x ($y+35) 720 405
    }
    Save-Sheet $name $footer
}
Write-Diagnostics 'Orbit' 'Five metres from the surface' 'Approved LOD0    /    56 deg horizontal' @('Radome and gun troughs','Canopy and cockpit bay','Port intake and splitter','Main gear with clearance gauges','Wheel wells in transit','Rear receivers and nozzles') @('walk_radome','walk_canopy','walk_lip','walk_gear','walk_wells','walk_aft') 'Five metres to each feature target. The amber fixtures check station clearance. Original frames retain the full field of view.'
Write-Diagnostics 'Controls' 'Travel checks' 'LOD1 held close    /    Seven gauges in amber' @('Retraction with gauges','Wells open during extension','Loaded brake limit    /    30 deg','Clean brake limit    /    45 deg','Left stabilator -17 deg    /    Right +5 deg','Left stabilator +5 deg    /    Right -17 deg') @('mains1','doors1','brake301','brake451','splitL1','splitR1') 'The tailplane parent stays fixed. The stabilators receive opposite commands and the ailerons move independently.'
