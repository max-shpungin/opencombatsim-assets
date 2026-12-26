# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
# Use unaltered UE frame pairs. Show the supplied photo separately for context.
param([string] $Folder='gallery')
$Revision='bcccc792e9e4'
$Control='c53466429bb8'
$Right='ue68c2763f1b'
$Left='ue390554fde4'
$Neutral='ue3981d5bb2d'
$NeutralControl='uec9352eb3a9'
$First='../metal59/ue705b3df767'
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$project=Split-Path -Parent $PSScriptRoot
$gallery=Join-Path $project $Folder
if(!(Test-Path -LiteralPath $gallery)){New-Item -Path $gallery -ItemType Directory | Out-Null}
function New-Ink([string]$colour){
    return [System.Drawing.SolidBrush]::new([System.Drawing.ColorTranslator]::FromHtml($colour))
}
function New-Typeface([single]$height,[string]$family='Segoe UI Semibold') {
    return [System.Drawing.Font]::new($family,$height,[System.Drawing.FontStyle]::Regular,[System.Drawing.GraphicsUnit]::Pixel)
}
$white=New-Ink '#F2F6FA'
$steel=New-Ink '#BAC7D2'
$green=New-Ink '#76DFCC'
$silver=New-Ink '#8293A3'
$heading=New-Typeface 38
$label=New-Typeface 25
$tech=New-Typeface 21 'Consolas'
$cap=New-Typeface 21 'Segoe UI Semibold'
function New-Page($width,$height) {
    $script:page=[System.Drawing.Bitmap]::new([int]$width,[int]$height,[System.Drawing.Imaging.PixelFormat]::Format24bppRgb)
    $script:g=[System.Drawing.Graphics]::FromImage($page)
    $g.Clear([System.Drawing.ColorTranslator]::FromHtml('#111A22'))
    $g.InterpolationMode=[System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $g.PixelOffsetMode=[System.Drawing.Drawing2D.PixelOffsetMode]::Half
    $g.TextRenderingHint=[System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
}
function Write-Line([string]$value,$face,$ink,$x,$y){
    $g.DrawString($value,$face,$ink,[float]$x,[float]$y)
}
function Add-Frame([string]$take,[string]$key,$leftPx,$topPx,$width,$height,$crop=$null){
    $file=if($take -eq 'references'){Join-Path $project "references/$key.png"}else{Join-Path $project "$take/detail/$key.png"}
    $image=[System.Drawing.Image]::FromFile($file)
    try{
        if(!$crop){$crop=@(0,0,$image.Width,$image.Height)}
        if($crop[0]+$crop[2] -gt $image.Width -or $crop[1]+$crop[3] -gt $image.Height){throw $key}
        if([math]::Abs($crop[2]*$height/($crop[3]*$width)-1.0) -gt .002){throw "Aspect ratio on $key"}
        $dest=[System.Drawing.Rectangle]::new($leftPx,$topPx,$width,$height)
        $srcRect=[System.Drawing.Rectangle]::new($crop[0],$crop[1],$crop[2],$crop[3])
        $g.DrawImage($image,$dest,$srcRect,[System.Drawing.GraphicsUnit]::Pixel)
    }finally{$image.Dispose()}
}
function Save-Page([string]$file){
    $page.Save((Join-Path $gallery ($file+'.png')),[System.Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose()
    $page.Dispose()
}
function Write-Title([string]$title){
    Write-Line $title $heading $white 24 14
    Write-Line 'F-5E   /   1986    LOD0    UE 5.9' $tech $steel ($page.Width-415) 31
}
function Write-Caption([string]$title,[string]$identity,$x,$y,$ink) {
    Write-Line $title $label $ink $x $y
    Write-Line $identity $tech $steel ($x+153) ($y+5)
}

function New-Pair([string]$name,[string]$title,[array]$rows,[string]$old=$Left,[string]$new=$Right,[string]$oldLabel=$Control){
    New-Page 1858 (143+553*$rows.Count)
    Write-Title $title
    $comparisonLabel=if($oldLabel -eq 'ed0a8a648e65'){'Original'}else{'Previous'}
    Write-Caption $comparisonLabel $oldLabel 24 75 $steel
    Write-Caption 'Revised' $Revision 934 75 $green
    for($row=0;$row -lt $rows.Count;$row++){
        $y=122+553*$row
        $frame=$rows[$row]
        Write-Line $frame.Label $cap $steel 24 $y
        for($col=0;$col -lt 2;$col++){
            Add-Frame @($old,$new)[$col] $frame.Key (24+$col*910) ($y+34) 900 506 $frame.Crop
        }
    }
    Save-Page $name
}
New-Pair 'seams' 'Under the intake' @(
    @{Label='Lower intake skin    /    port';Key='cover_L'},
    @{Label='Intake lip to landing light    /    port';Key='form_L'}
)
New-Pair 'ends' 'Where the seams meet' @(
    @{Label='Front corner of the previous outline    /    starboard';Key='corner_R';Crop=@(260,42,1088,612)},
    @{Label='Inboard joint    /    starboard';Key='reach_R'},
    @{Label='Wing root and lamp    /    starboard';Key='contact_R'}
)
New-Pair 'wrap' 'Checking the turn around the housing' @(
    @{Label='Looking aft along the curved skin';Key='frame_R'},
    @{Label='Oblique view across the belly';Key='inside_L'},
    @{Label='Looking straight at the lower skin';Key='form_R'}
)
New-Pair 'aircraft' 'Full airframe' @(
    @{Label='Underside';Key='general'},
    @{Label='Overhead';Key='whole'}
)
New-Pair 'original' 'Original and current airframe' @(
    @{Label='Overhead';Key='whole'},
    @{Label='Intakes and lower fuselage';Key='intake_panels'}
) $First $Right 'ed0a8a648e65'
New-Pair 'unpainted' 'Neutral material check' @(
    @{Label='Lower skin and inner edge';Key='cover_L'},
    @{Label='Outer roll and wing root';Key='contact_R'}
) $NeutralControl $Neutral
New-Page 1216 1982
Write-Title 'Lower skin layout'
Write-Line 'Reference photo    /    oblique view from below' $label $white 24 81
Add-Frame 'references' 'oblique' 24 123 1168 548 @(592,248,584,274)
Write-Line 'The nose points right in all three views. The photo angle and the lamp fittings differ.' $cap $steel 24 687
Write-Caption 'Previous' $Control 24 753 $steel
Add-Frame $Left 'pair' 24 798 1168 548 @(168,258,3504,1644)
Write-Caption 'Revised' $Revision 24 1370 $green
Add-Frame $Right 'pair' 24 1413 1168 548 @(168,258,3504,1644)
Save-Page 'reference'
foreach($o in @($white,$steel,$green,$silver,$heading,$label,$tech,$cap)){$o.Dispose()}
